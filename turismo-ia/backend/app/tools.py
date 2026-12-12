"""Herramientas que los agentes pueden usar.

1. buscar_lugares      -> datos propios (data/lugares.csv)
2. buscar_documentos   -> RAG sobre guias y documentos cargados
3. geocodificar        -> servicio externo real (Nominatim / OpenStreetMap)
4. calcular_distancia  -> distancia en linea recta (Haversine)
5. buscar_cerca        -> lugares reales de internet (OpenStreetMap / Overpass), gratis
6. buscar_en_internet  -> busqueda web con Gemini (Google Search); depende del plan
La accion de guardar itinerario esta en main.py porque requiere confirmacion.
"""
import csv
import math
import threading
import time

import httpx

from . import config, llm, rag

_cache_geo: dict[str, dict] = {}
_cache_cerca: dict[str, dict] = {}
_ultima_peticion = 0.0
_candado_geo = threading.Lock()      # las herramientas de un turno corren en paralelo
_web_disponible = True               # se apaga si el plan de Gemini no permite buscar en la web
CENTRO_BOGOTA = {"lat": 4.6097, "lon": -74.0817}
SERVIDORES_OVERPASS = ["https://overpass-api.de/api/interpreter",
                       "https://overpass.kumi.systems/api/interpreter",
                       "https://overpass.private.coffee/api/interpreter"]

# Tipo de lugar -> (filtros de OpenStreetMap, radio por defecto en km)
TIPOS_OSM = {
    "restaurante comida comer almorzar cenar": ([("amenity", "restaurant")], 2),
    "cafe cafeteria": ([("amenity", "cafe")], 2),
    "museo": ([("tourism", "museum")], 4),
    "galeria arte": ([("tourism", "gallery")], 4),
    "parque diversion diversiones atraccion mecanica": ([("tourism", "theme_park")], 20),
    "parque": ([("leisure", "park")], 3),
    "mirador": ([("tourism", "viewpoint")], 8),
    "bar discoteca rumba": ([("amenity", "bar"), ("amenity", "pub")], 3),
    "centro comercial": ([("shop", "mall")], 5),
    "teatro": ([("amenity", "theatre")], 5),
    "mercado plaza": ([("amenity", "marketplace")], 5),
    "zoologico": ([("tourism", "zoo")], 20),
    "turistico atraccion lugar": ([("tourism", "attraction")], 4),
}


def cargar_lugares() -> list[dict]:
    with open(config.DATA_DIR / "lugares.csv", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))
    for f in filas:
        f["costo_cop"] = int(f["costo_cop"])
        f["duracion_h"] = float(f["duracion_h"])
        f["lat"], f["lon"] = float(f["lat"]), float(f["lon"])
    return filas


def coincidencias(interes: str, lugares: list[dict]) -> list[dict]:
    """Lugares que mas palabras del interes comparten (nombre o categorias). Vacio si ninguno."""
    palabras = set(rag.tokenizar(interes))
    puntajes = [(len(palabras & set(rag.tokenizar(f"{l['nombre']} {l['categorias']}"))), l) for l in lugares]
    mejor = max((p for p, _ in puntajes), default=0)
    return [l for p, l in puntajes if p == mejor] if mejor else []


def buscar_lugares(interes: str = "", presupuesto_max: int | None = None) -> dict:
    lugares = cargar_lugares()
    if presupuesto_max is not None:
        lugares = [l for l in lugares if l["costo_cop"] <= int(presupuesto_max)]
    if interes.strip():
        lugares = coincidencias(interes, lugares)
        if not lugares:
            return {"fuente": "lugares.csv", "lugares": [],
                    "mensaje": f"No hay lugares de '{interes}' en los datos (con ese presupuesto)."}
    return {"fuente": "lugares.csv", "lugares": lugares}


def buscar_documentos(consulta: str) -> dict:
    return {"fragmentos": rag.buscar(consulta)}


def geocodificar(lugar: str) -> dict:
    """Consulta Nominatim respetando sus reglas: 1 peticion/segundo, User-Agent y cache."""
    global _ultima_peticion
    clave = lugar.strip().lower()
    if clave in _cache_geo:
        return _cache_geo[clave]

    with _candado_geo:                       # una sola peticion a la vez (regla de Nominatim)
        if clave in _cache_geo:
            return _cache_geo[clave]
        time.sleep(max(0.0, 1.0 - (time.time() - _ultima_peticion)))
        _ultima_peticion = time.time()
        try:
            respuesta = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": lugar, "format": "json", "limit": 1, "countrycodes": "co"},
                headers={"User-Agent": config.NOMINATIM_USER_AGENT},
                timeout=10,
            )
            respuesta.raise_for_status()
            datos = respuesta.json()
        except (httpx.HTTPError, ValueError) as error:
            return {"error": f"El servicio de mapas no está disponible: {error}"}

    if not datos:
        return {"error": f"No se encontró la ubicación '{lugar}'"}
    resultado = {"fuente": "OpenStreetMap/Nominatim", "nombre": datos[0]["display_name"],
                 "lat": float(datos[0]["lat"]), "lon": float(datos[0]["lon"])}
    _cache_geo[clave] = resultado
    return resultado


def _tipo_osm(tipo: str):
    """Elige el tipo de OpenStreetMap cuyas palabras mas coinciden con lo pedido."""
    palabras = set(rag.tokenizar(tipo))
    mejor, puntaje = None, -1.0
    for claves, valor in TIPOS_OSM.items():
        clave = set(rag.tokenizar(claves))
        p = len(palabras & clave) - 0.01 * len(clave)      # a igual coincidencia, el tipo mas especifico
        if len(palabras & clave) and p > puntaje:
            mejor, puntaje = valor, p
    return mejor


def _consulta_overpass(filtros, lat, lon, radio_m) -> str:
    partes = "".join(f'nwr["{k}"="{v}"]["name"](around:{radio_m},{lat},{lon});' for k, v in filtros)
    return f"[out:json][timeout:20];({partes});out center tags 80;"


def _buscar_con_nominatim(filtros, punto, radio_km) -> dict | str:
    """Plan B de buscar_cerca. Devuelve el mismo formato que Overpass o un texto con el error."""
    global _ultima_peticion
    grados = radio_km / 111.0
    caja = f"{punto['lon'] - grados},{punto['lat'] + grados},{punto['lon'] + grados},{punto['lat'] - grados}"
    elementos = []
    with _candado_geo:
        for _, valor in filtros[:2]:
            time.sleep(max(0.0, 1.0 - (time.time() - _ultima_peticion)))
            _ultima_peticion = time.time()
            try:
                r = httpx.get("https://nominatim.openstreetmap.org/search", timeout=15,
                              params={"q": valor.replace("_", " "), "format": "json", "limit": 10,
                                      "viewbox": caja, "bounded": 1, "countrycodes": "co",
                                      "addressdetails": 1},
                              headers={"User-Agent": config.NOMINATIM_USER_AGENT})
                r.raise_for_status()
                for x in r.json():
                    elementos.append({"lat": float(x["lat"]), "lon": float(x["lon"]),
                                      "tags": {"name": x.get("name") or x["display_name"].split(",")[0],
                                               "addr:street": x.get("address", {}).get("road", "")}})
            except (httpx.HTTPError, ValueError, KeyError) as error:
                return f"Nominatim: {error}"
    return {"elements": elementos}


def buscar_cerca(tipo: str, lugar: str = "", radio_km: float | None = None) -> dict:
    """Lugares reales de internet (OpenStreetMap, via Overpass) cerca de un punto de Bogota."""
    elegido = _tipo_osm(tipo)
    if not elegido:
        return {"error": f"No conozco el tipo '{tipo}'. Tipos validos: restaurante, cafe, museo, "
                         "galeria, parque, parque de diversiones, mirador, bar, centro comercial, "
                         "teatro, mercado, zoologico, atraccion turistica."}
    filtros, radio_defecto = elegido
    radio = float(radio_km) if radio_km else radio_defecto

    if lugar.strip():
        punto = geocodificar(lugar if "bogot" in lugar.lower() else f"{lugar}, Bogota, Colombia")
        if "error" in punto:
            punto = {**CENTRO_BOGOTA, "nombre": "centro de Bogotá"}
    else:
        punto = {**CENTRO_BOGOTA, "nombre": "centro de Bogotá"}

    clave = f"{filtros}|{round(punto['lat'], 3)}|{round(punto['lon'], 3)}|{radio}"
    if clave in _cache_cerca:
        return _cache_cerca[clave]

    consulta = _consulta_overpass(filtros, punto["lat"], punto["lon"], int(radio * 1000))
    datos, ultimo_error = None, ""
    for servidor in SERVIDORES_OVERPASS:
        try:
            respuesta = httpx.post(servidor, data={"data": consulta}, timeout=25,
                                   headers={"User-Agent": config.NOMINATIM_USER_AGENT,
                                            "Accept": "application/json"})
            respuesta.raise_for_status()
            datos = respuesta.json()
            break
        except (httpx.HTTPError, ValueError) as error:
            ultimo_error = f"{servidor.split('/')[2]}: {error}"
    if datos is None:
        # Plan B: el buscador de OpenStreetMap (Nominatim), el mismo servicio que ubica el punto de partida
        datos = _buscar_con_nominatim(filtros, punto, radio)
        if isinstance(datos, str):
            return {"error": f"No se pudo consultar OpenStreetMap ({tipo}): {ultimo_error}; {datos}"}
        fuente = "OpenStreetMap/Nominatim"
    else:
        fuente = "OpenStreetMap/Overpass"

    lugares, vistos = [], set()
    for el in datos.get("elements", []):
        etiquetas = el.get("tags", {})
        nombre = etiquetas.get("name", "").strip()
        lat = el.get("lat") or el.get("center", {}).get("lat")
        lon = el.get("lon") or el.get("center", {}).get("lon")
        if not nombre or lat is None or nombre.lower() in vistos:
            continue
        vistos.add(nombre.lower())
        lugares.append({
            "nombre": nombre, "lat": lat, "lon": lon,
            "distancia_km": calcular_distancia(punto["lat"], punto["lon"], lat, lon)["km_linea_recta"],
            "cocina": etiquetas.get("cuisine", ""), "horario": etiquetas.get("opening_hours", ""),
            "direccion": " ".join(x for x in (etiquetas.get("addr:street", ""),
                                              etiquetas.get("addr:housenumber", "")) if x),
            "web": etiquetas.get("website", ""),
        })
    lugares.sort(key=lambda l: l["distancia_km"])
    resultado = {"fuente": fuente, "tipo": tipo,
                 "cerca_de": punto["nombre"][:60], "lugares": lugares[:8]}
    if not lugares:
        resultado["mensaje"] = f"OpenStreetMap no tiene '{tipo}' en {radio:g} km a la redonda."
    _cache_cerca[clave] = resultado
    return resultado


def buscar_en_internet(consulta: str) -> dict:
    """Busqueda web con Gemini + Google Search. Puede no estar disponible en el plan gratuito."""
    global _web_disponible
    if not _web_disponible:
        return {"error": "La búsqueda web no está disponible con el plan actual de Gemini."}
    try:
        texto, enlaces = llm.buscar_web(consulta)
    except llm.BusquedaNoDisponible as error:
        _web_disponible = False
        return {"error": f"La búsqueda web no está disponible: {error}"}
    except llm.ErrorIA as error:
        return {"error": f"Falló la búsqueda web: {error}"}
    return {"fuente": "Internet (Google Search)", "texto": texto, "enlaces": enlaces}


def calcular_distancia(lat1: float, lon1: float, lat2: float, lon2: float) -> dict:
    """Formula de Haversine. Es linea recta, NO la distancia por calles."""
    lat1, lon1, lat2, lon2 = map(math.radians, map(float, (lat1, lon1, lat2, lon2)))
    a = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return {"km_linea_recta": round(2 * 6371 * math.asin(math.sqrt(a)), 2)}


HERRAMIENTAS = {
    "buscar_lugares": (buscar_lugares, "args: interes (texto), presupuesto_max (entero COP, opcional)"),
    "buscar_documentos": (buscar_documentos, "args: consulta (texto)"),
    "geocodificar": (geocodificar, "args: lugar (texto, incluye la ciudad)"),
    "calcular_distancia": (calcular_distancia, "args: lat1, lon1, lat2, lon2"),
    "buscar_cerca": (buscar_cerca, "lugares REALES de internet (OpenStreetMap), no solo los datos propios. "
                                   "args: tipo (restaurante, cafe, museo, parque, parque de diversiones, "
                                   "mirador, bar, centro comercial, teatro, mercado, zoologico, atraccion turistica), "
                                   "lugar (barrio o sitio de Bogota, opcional), radio_km (opcional)"),
    "buscar_en_internet": (buscar_en_internet, "busqueda web: precios, horarios, eventos actuales. "
                                               "args: consulta (texto, incluye Bogota)"),
}
