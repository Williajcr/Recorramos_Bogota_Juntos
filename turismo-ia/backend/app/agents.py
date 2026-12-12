"""Los tres agentes. Planificador y Asistente deciden que herramientas usar."""
import json
from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel, ValidationError

from . import database, llm, prompts, rag, tools
from .schemas import Analisis, Recomendacion, RespuestaChat

MAX_PASOS = 6
AJUSTE = ("El borrador anterior uso menos del 70% del presupuesto. Conserva sus paradas y AGREGA mas "
          "(restaurantes, cafes, museos u otras opciones reales de las herramientas) hasta usar entre 70% y 100% "
          "del presupuesto, sin pasarte del presupuesto ni del tiempo disponible.")
MAX_LLAMADAS_POR_TURNO = 8


def _norm(texto: str) -> str:
    """Texto sin tildes ni mayusculas, para comparar nombres de lugares."""
    return " ".join(rag.tokenizar(texto))


def registrar(caso_id: int, agente: str, herramienta: str, entrada, resultado):
    database.insertar("trazas", caso_id=caso_id, agente=agente, herramienta=herramienta,
                      entrada=json.dumps(entrada, ensure_ascii=False),
                      resultado=json.dumps(resultado, ensure_ascii=False)[:1500])


def validar(modelo: type[BaseModel], datos) -> BaseModel:
    try:
        return modelo.model_validate(datos)
    except ValidationError as error:
        raise llm.ErrorIA(f"La respuesta del modelo no tiene la estructura esperada: {error}") from error


def agente_analista(caso_id: int, texto: str, anterior: dict | None,
                    imagen: bytes | None = None, tipo: str | None = None) -> Analisis:
    contenido = json.dumps({"descripcion": texto, "datos_anteriores": anterior}, ensure_ascii=False)
    analisis = validar(Analisis, llm.generar_json(prompts.ANALISTA, contenido, imagen, tipo))
    registrar(caso_id, "Analista", "modelo_multimodal" if imagen else "modelo",
              {"descripcion": texto}, analisis.model_dump())
    return analisis


def ejecutar_herramienta(llamada: dict) -> dict:
    nombre, args = llamada.get("nombre"), llamada.get("args") or {}
    if nombre not in tools.HERRAMIENTAS:
        return {"error": f"La herramienta '{nombre}' no existe"}
    try:
        return tools.HERRAMIENTAS[nombre][0](**args)
    except (TypeError, ValueError) as error:
        return {"error": f"Argumentos invalidos: {error}"}


def ciclo_con_herramientas(caso_id: int, agente: str, objetivo: str,
                           contexto: dict) -> tuple[dict, list[dict]]:
    """El modelo elige: usar una herramienta o terminar. Devuelve (resultado, observaciones)."""
    lista = "\n".join(f"- {n}: {d}" for n, (_, d) in tools.HERRAMIENTAS.items())
    instrucciones = objetivo + "\n" + prompts.AGENTE_BASE.format(herramientas=lista)
    observaciones: list[dict] = []

    for paso in range(MAX_PASOS):
        contenido = {"contexto": contexto, "resultados_herramientas": observaciones,
                     "pasos_restantes": MAX_PASOS - paso}
        decision = llm.generar_json(instrucciones, json.dumps(contenido, ensure_ascii=False))

        if decision.get("accion") == "final":
            registrar(caso_id, agente, "respuesta_final", {}, decision.get("resultado"))
            return decision.get("resultado"), observaciones

        # El modelo puede pedir varias herramientas en el mismo turno (menos llamadas = mas rapido)
        llamadas = decision.get("llamadas") or [{"nombre": decision.get("nombre"),
                                                 "args": decision.get("args")}]
        llamadas = llamadas[:MAX_LLAMADAS_POR_TURNO]
        with ThreadPoolExecutor(max_workers=4) as pool:      # las herramientas corren en paralelo
            salidas = list(pool.map(ejecutar_herramienta, llamadas))
        for llamada, salida in zip(llamadas, salidas):       # trazas en el hilo principal
            args = llamada.get("args") or {}
            registrar(caso_id, agente, str(llamada.get("nombre")), args, salida)
            observaciones.append({"herramienta": llamada.get("nombre"), "args": args, "salida": salida})

    raise llm.ErrorIA("El agente no terminó dentro del máximo de pasos")


def fuentes_reales(observaciones: list[dict]) -> set[str]:
    """Fuentes que de verdad aparecieron en las herramientas."""
    fuentes = set()
    for obs in observaciones:
        salida = obs["salida"]
        if "fuente" in salida:
            fuentes.add(salida["fuente"])
        fuentes.update(f["fuente"] for f in salida.get("fragmentos", []))
    return fuentes


def _planificar(caso_id: int, analisis: Analisis, borrador: dict | None = None) -> dict:
    # RAG: se recuperan fragmentos ANTES de generar y se entregan en el contexto
    consulta = " ".join(analisis.intereses + [analisis.observaciones_imagen or ""])
    fragmentos = tools.buscar_documentos(consulta)
    registrar(caso_id, "Planificador", "rag_inicial", {"consulta": consulta}, fragmentos)

    datos, observaciones = ciclo_con_herramientas(
        caso_id, "Planificador", prompts.PLANIFICADOR,
        {"analisis": analisis.model_dump(), "fragmentos_recuperados": fragmentos["fragmentos"],
         **({"borrador_anterior": borrador, "ajuste": AJUSTE} if borrador else {})})
    recomendacion = validar(Recomendacion, datos)

    # Verificacion en Python: no confiamos en las cuentas ni en las fuentes del modelo
    catalogo = {_norm(l["nombre"]): l for l in tools.cargar_lugares()}
    de_osm = {}                                  # lugares reales devueltos por OpenStreetMap
    texto_web = ""
    for obs in observaciones:
        if obs["herramienta"] == "buscar_cerca":
            for l in obs["salida"].get("lugares", []):
                de_osm.setdefault(_norm(l["nombre"]), l)
        elif obs["herramienta"] == "buscar_en_internet":
            texto_web += " " + _norm(obs["salida"].get("texto", ""))

    resultado = recomendacion.model_dump()
    resultado["enlaces"] = [e for o in observaciones if o["herramienta"] == "buscar_en_internet"
                            for e in o["salida"].get("enlaces", [])]
    costo, horas, sin_precio = 0, 0.0, 0
    for parada in resultado["paradas"]:
        clave = _norm(parada["lugar"])
        if clave in catalogo:
            lugar = catalogo[clave]
            parada.update(origen="Datos propios", verificado=True, costo_cop=lugar["costo_cop"],
                          duracion_h=lugar["duracion_h"], lat=lugar["lat"], lon=lugar["lon"],
                          nota=lugar["nota"])
        elif clave in de_osm:
            lugar = de_osm[clave]
            parada.update(origen="OpenStreetMap", verificado=True, lat=lugar["lat"], lon=lugar["lon"],
                          nota=lugar["horario"] and f"Horario según OpenStreetMap: {lugar['horario']}" or "")
            parada["direccion"] = parada["direccion"] or lugar["direccion"]
        elif clave and clave in texto_web:
            parada.update(origen="Internet", verificado=True, nota="")
        else:
            parada.update(origen=None, verificado=False, nota="")
            resultado["advertencias"].append(
                f"'{parada['lugar']}' no apareció en ninguna fuente consultada; confírmalo antes de ir.")
        if parada["origen"] != "Datos propios" and parada["verificado"]:
            parada["costo_cop"] = parada["costo_estimado_cop"]       # None si no se encontró precio
            parada["costo_es_estimado"] = parada["costo_estimado_cop"] is not None
            parada["duracion_h"] = parada["duracion_estimada_h"] or 1.0
            parada["duracion_es_estimada"] = True
        if parada["verificado"]:
            if parada["costo_cop"] is None:
                sin_precio += 1
            else:
                costo += parada["costo_cop"]
            horas += parada["duracion_h"]
    if sin_precio:
        resultado["advertencias"].append(
            f"{sin_precio} parada(s) sin precio confirmado: no están sumadas en el costo. Confirma el precio en el lugar.")
    # Honestidad: avisar de los intereses que no quedaron cubiertos
    cubiertos = set()
    for p in resultado["paradas"]:
        cubiertos |= set(rag.tokenizar(p["interes"] + " " + p["lugar"]))
    for interes in analisis.intereses:
        if not set(rag.tokenizar(interes)) & cubiertos:
            resultado["advertencias"].append(
                f"No incluí '{interes}': no encontré lugares verificados o no cabían en tu presupuesto o tiempo. "
                "Puedes pedir un cambio con «Ajustar itinerario».")
    # Distancias: las calcula la aplicacion (Haversine) desde el punto que ubico el mapa
    origen = next((o["salida"] for o in observaciones
                   if o["herramienta"] == "geocodificar" and "lat" in o["salida"]), None)
    if origen:
        distancias = {}
        for parada in resultado["paradas"]:
            if parada["verificado"] and parada.get("lat") is not None:
                km = tools.calcular_distancia(origen["lat"], origen["lon"],
                                              parada["lat"], parada["lon"])["km_linea_recta"]
                parada["distancia_km"] = km
                distancias[parada["lugar"]] = km
        registrar(caso_id, "Planificador", "calcular_distancia",
                  {"origen": origen["nombre"][:60]}, distancias)
    # Otras opciones: lugares que las herramientas encontraron y no se eligieron
    elegidos = {_norm(p["lugar"]) for p in resultado["paradas"]}
    alternativas = []
    for obs in observaciones:
        if obs["herramienta"] == "buscar_cerca":
            otros = [{"nombre": l["nombre"], "distancia_km": l["distancia_km"], "origen": "OpenStreetMap"}
                     for l in obs["salida"].get("lugares", []) if _norm(l["nombre"]) not in elegidos]
            if otros:
                alternativas.append({"interes": obs["args"].get("tipo", ""), "lugares": otros[:5]})
        elif obs["herramienta"] == "buscar_lugares":
            otros = [{"nombre": l["nombre"], "costo_cop": l["costo_cop"], "origen": "Datos propios"}
                     for l in obs["salida"].get("lugares", []) if _norm(l["nombre"]) not in elegidos]
            if otros and obs["args"].get("interes"):
                alternativas.append({"interes": obs["args"]["interes"], "lugares": otros[:5]})
    resultado["alternativas"] = alternativas
    if analisis.presupuesto_cop and costo < 0.5 * analisis.presupuesto_cop:
        resultado["advertencias"].append(
            f"Solo se usó una parte de tu presupuesto. Pide más paradas con «Ajustar itinerario» "
            "o mira las otras opciones.")
    resultado["costo_total_cop"] = costo
    resultado["horas_totales"] = horas
    if analisis.presupuesto_cop is not None and costo > analisis.presupuesto_cop:
        resultado["advertencias"].append("El costo estimado supera tu presupuesto.")
    if analisis.horas_disponibles is not None and horas > analisis.horas_disponibles:
        resultado["advertencias"].append("Las visitas superan el tiempo disponible.")
    reales = fuentes_reales(observaciones + [{"salida": fragmentos}])
    resultado["fuentes"] = sorted(reales & set(resultado["fuentes"])) or sorted(reales)
    # El aviso de busqueda web no disponible queda solo en las trazas
    resultado["advertencias"] += [o["salida"]["error"] for o in observaciones
                                  if "error" in o["salida"] and o["herramienta"] != "buscar_en_internet"]
    for obs in observaciones:                  # transparencia: desde donde se midio
        if obs["herramienta"] == "geocodificar" and "nombre" in obs["salida"]:
            origen = ", ".join(obs["salida"]["nombre"].split(", ")[:3])
            resultado["advertencias"].append(
                f"Distancias en línea recta desde el punto que ubicó el mapa: {origen}.")
            break
    return resultado


def agente_planificador(caso_id: int, analisis: Analisis) -> dict:
    resultado = _planificar(caso_id, analisis)
    presupuesto = analisis.presupuesto_cop
    if presupuesto and resultado["costo_total_cop"] < 0.7 * presupuesto:
        registrar(caso_id, "Planificador", "segunda_pasada",
                  {"costo": resultado["costo_total_cop"], "presupuesto": presupuesto}, {})
        try:                                   # una segunda pasada para completar el itinerario
            mejor = _planificar(caso_id, analisis, borrador={
                "paradas": [p["lugar"] for p in resultado["paradas"]],
                "costo_total_cop": resultado["costo_total_cop"]})
            cabe = (mejor["costo_total_cop"] <= presupuesto
                    and (analisis.horas_disponibles is None
                         or mejor["horas_totales"] <= analisis.horas_disponibles))
            if cabe and mejor["costo_total_cop"] > resultado["costo_total_cop"]:
                return mejor
        except llm.ErrorIA:
            pass                               # se conserva el primer itinerario
    return resultado


def agente_asistente(caso: dict, pregunta: str) -> RespuestaChat:
    fragmentos = tools.buscar_documentos(pregunta)
    registrar(caso["id"], "Asistente", "rag_inicial", {"consulta": pregunta}, fragmentos)
    datos, observaciones = ciclo_con_herramientas(
        caso["id"], "Asistente", prompts.ASISTENTE,
        {"analisis": caso["analisis"], "recomendacion": caso["recomendacion"],
         "historial": caso["mensajes"][-10:], "pregunta": pregunta,
         "fragmentos_recuperados": fragmentos["fragmentos"]})
    respuesta = validar(RespuestaChat, datos)
    reales = fuentes_reales(observaciones + [{"salida": fragmentos}])
    respuesta.fuentes = [f for f in respuesta.fuentes if f in reales]
    return respuesta
