"""Pruebas sin internet: el modelo y el servicio de mapas se simulan."""
import httpx
import pytest
from fastapi.testclient import TestClient

from app import config, llm, tools
from app.main import app

COMPLETO = {"estado": "completo", "intereses": ["museo"], "presupuesto_cop": 50000,
            "horas_disponibles": 5, "ubicacion": "La Candelaria"}
BUSCAR = {"accion": "herramienta", "nombre": "buscar_lugares", "args": {"interes": "museo"}}
PLAN = {"accion": "final", "resultado": {
    "titulo": "Ruta de museos", "resumen": "Dos museos",
    "paradas": [{"lugar": "Museo del Oro"}, {"lugar": "Museo Inventado"}],
    "fuentes": ["lugares.csv", "fuente_falsa.pdf"]}}


@pytest.fixture
def cliente(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", str(tmp_path / "prueba.db"))
    with TestClient(app) as c:
        yield c


def simular(monkeypatch, *respuestas):
    cola = list(respuestas)

    def siguiente(*a, **k):
        if not cola:                      # p. ej. una segunda pasada sin respuestas simuladas
            raise llm.ErrorIA("sin mas respuestas simuladas")
        return cola.pop(0)
    monkeypatch.setattr(llm, "generar_json", siguiente)


def analizar(cliente):
    return cliente.post("/api/analizar", data={"descripcion": "Quiero ver museos 5 horas"})


def test_entrada_valida_ejecuta_agentes_y_verifica(cliente, monkeypatch):
    simular(monkeypatch, COMPLETO, BUSCAR, PLAN)
    caso = analizar(cliente).json()
    rec = caso["recomendacion"]
    assert rec["costo_total_cop"] == 5000
    assert [p["verificado"] for p in rec["paradas"]] == [True, False]
    assert "fuente_falsa.pdf" not in rec["fuentes"]
    assert {"Analista", "Orquestador", "Planificador"} <= {t["agente"] for t in caso["trazas"]}


@pytest.mark.parametrize("estado", ["falta_informacion", "contradictorio", "fuera_de_caso"])
def test_informacion_no_valida_detiene_el_flujo(cliente, monkeypatch, estado):
    simular(monkeypatch, {"estado": estado, "preguntas": ["Aclara"]})
    caso = analizar(cliente).json()
    assert caso["recomendacion"] is None
    assert "Planificador" not in {t["agente"] for t in caso["trazas"]}


def test_fallo_del_modelo(cliente, monkeypatch):
    def falla(*a, **k):
        raise llm.ErrorIA("sin cuota")
    monkeypatch.setattr(llm, "generar_json", falla)
    assert analizar(cliente).status_code == 503


def test_estructura_invalida(cliente, monkeypatch):
    simular(monkeypatch, {"estado": "otro"})
    assert analizar(cliente).status_code == 503


def test_fallo_del_servicio_de_mapas(monkeypatch):
    def falla(*a, **k):
        raise httpx.ConnectError("sin red")
    monkeypatch.setattr(httpx, "get", falla)
    assert "error" in tools.geocodificar("lugar sin cache")


def test_guardar_requiere_confirmacion_y_persiste(cliente, monkeypatch):
    simular(monkeypatch, COMPLETO, BUSCAR, PLAN)
    caso_id = analizar(cliente).json()["id"]
    sin = cliente.post("/api/itinerarios", json={"caso_id": caso_id, "confirmado": False})
    assert sin.status_code == 400
    con = cliente.post("/api/itinerarios", json={"caso_id": caso_id, "confirmado": True})
    assert con.status_code == 201
    with TestClient(app) as reiniciado:      # "reinicio": nuevo cliente, misma base
        assert len(reiniciado.get(f"/api/casos/{caso_id}").json()["itinerarios"]) == 1


def test_chat_guarda_historial(cliente, monkeypatch):
    simular(monkeypatch, dict(COMPLETO, presupuesto_cop=6000), BUSCAR, PLAN, {"accion": "final", "resultado": {
        "respuesta": "Lleva chaqueta", "fuentes": [], "proponer_guardado": False}})
    caso_id = analizar(cliente).json()["id"]
    assert cliente.post(f"/api/casos/{caso_id}/chat", json={"texto": "¿Que ropa llevo?"}).status_code == 200
    mensajes = cliente.get(f"/api/casos/{caso_id}").json()["mensajes"]
    assert mensajes[-1] == {"rol": "asistente", "texto": "Lleva chaqueta"}


def test_documento_cargado_se_recupera(cliente):
    archivo = ("nota.txt", b"El festival de ajiaco es en la plaza", "text/plain")
    assert cliente.post("/api/documentos", files={"archivo": archivo}).status_code == 201
    assert tools.buscar_documentos("ajiaco")["fragmentos"][0]["fuente"] == "nota.txt"
    malo = ("x.exe", b"abc", "application/octet-stream")
    assert cliente.post("/api/documentos", files={"archivo": malo}).status_code == 400


def test_distancia():
    km = tools.calcular_distancia(4.6019, -74.072, 4.6058, -74.0565)["km_linea_recta"]
    assert 1.5 < km < 2.0


def test_modelo_saturado_pasa_al_siguiente(monkeypatch):
    from google.genai import errors
    monkeypatch.setattr(config, "GEMINI_API_KEY", "falsa")
    monkeypatch.setattr(config, "GEMINI_MODEL", "modelo-a,modelo-b")
    monkeypatch.setattr(llm, "ESPERA_SEGUNDOS", 0)
    usados = []

    def falso(modelo, partes, instrucciones, nivel=""):
        usados.append(modelo)
        if modelo == "modelo-a":
            raise errors.ServerError(503, {"error": {"status": "UNAVAILABLE", "message": "demanda"}})
        return {"ok": True}
    monkeypatch.setattr(llm, "_llamar", falso)
    assert llm.generar_json("x", "y") == {"ok": True}
    assert usados == ["modelo-a", "modelo-b"]   # no reintenta el saturado


def test_todos_los_modelos_saturados(monkeypatch):
    from google.genai import errors
    monkeypatch.setattr(config, "GEMINI_API_KEY", "falsa")
    monkeypatch.setattr(llm, "ESPERA_SEGUNDOS", 0)

    def falso(*a, **k):
        raise errors.ServerError(503, {"error": {"status": "UNAVAILABLE", "message": "demanda"}})
    monkeypatch.setattr(llm, "_llamar", falso)
    with pytest.raises(llm.ErrorIA, match="Ningún modelo respondió"):
        llm.generar_json("x", "y")


def test_advertencia_indica_origen_del_mapa(cliente, monkeypatch):
    geo = {"accion": "herramienta", "nombre": "geocodificar", "args": {"lugar": "La Candelaria, Bogota"}}
    falso = lambda lugar: {"fuente": "OpenStreetMap/Nominatim", "nombre": "La Candelaria, Avenida Carrera 13, Bogota",
                           "lat": 4.6, "lon": -74.07}
    monkeypatch.setitem(tools.HERRAMIENTAS, "geocodificar", (falso, "prueba"))
    simular(monkeypatch, COMPLETO, geo, PLAN)
    advertencias = analizar(cliente).json()["recomendacion"]["advertencias"]
    assert any("Avenida Carrera 13" in a for a in advertencias)


def test_clave_invalida_da_mensaje_claro(monkeypatch):
    from google.genai import errors
    monkeypatch.setattr(config, "GEMINI_API_KEY", "mala")

    def falso(*a, **k):
        raise errors.ClientError(400, {"error": {"status": "INVALID_ARGUMENT", "message": "API key not valid"}})
    monkeypatch.setattr(llm, "_llamar", falso)
    with pytest.raises(llm.ErrorIA, match="clave de Gemini"):
        llm.generar_json("x", "y")


def test_modelo_sin_razonamiento_reintenta_sin_ese_ajuste(monkeypatch):
    from google.genai import errors
    monkeypatch.setattr(config, "GEMINI_API_KEY", "falsa")
    monkeypatch.setattr(config, "GEMINI_MODEL", "modelo-a")
    monkeypatch.setattr(config, "GEMINI_THINKING_LEVEL", "low")
    niveles = []

    def falso(modelo, partes, instrucciones, nivel=""):
        niveles.append(nivel)
        if nivel:
            raise errors.ClientError(400, {"error": {"status": "INVALID_ARGUMENT", "message": "thinking level not supported"}})
        return {"ok": True}
    monkeypatch.setattr(llm, "_llamar", falso)
    assert llm.generar_json("x", "y") == {"ok": True}
    assert niveles == ["low", ""]


def test_varias_herramientas_en_un_turno_y_distancias(cliente, monkeypatch):
    geo = {"nombre": "geocodificar", "args": {"lugar": "La Candelaria, Bogota"}}
    falso = lambda lugar: {"fuente": "OpenStreetMap/Nominatim", "nombre": "La Candelaria, Bogota",
                           "lat": 4.5981, "lon": -74.0760}
    monkeypatch.setitem(tools.HERRAMIENTAS, "geocodificar", (falso, "prueba"))
    juntas = {"accion": "herramientas", "llamadas": [
        {"nombre": "buscar_lugares", "args": {"interes": "museo"}}, geo]}
    llamadas = []
    cola = [COMPLETO, juntas, PLAN]
    def contar(*a, **k):
        llamadas.append(1)
        if not cola:
            raise llm.ErrorIA("sin mas respuestas simuladas")
        return cola.pop(0)
    monkeypatch.setattr(llm, "generar_json", contar)
    caso = analizar(cliente).json()
    assert len(llamadas) >= 3                      # analista + herramientas juntas + final
    paradas = caso["recomendacion"]["paradas"]
    assert paradas[0]["distancia_km"] > 0          # la aplicacion calculo la distancia
    assert "distancia_km" not in paradas[1]        # parada sin verificar


def test_interes_sin_lugares_avisa_y_no_inventa(cliente, monkeypatch):
    analisis = dict(COMPLETO, intereses=["museo", "diamantes"])
    simular(monkeypatch, analisis, BUSCAR, PLAN)
    advertencias = analizar(cliente).json()["recomendacion"]["advertencias"]
    assert any("diamantes" in a and "No incluí" in a for a in advertencias)
    assert not any("'museo'" in a for a in advertencias)      # los museos si estaban


def test_interes_con_lugares_que_no_se_eligieron_avisa(cliente, monkeypatch):
    analisis = dict(COMPLETO, intereses=["museo", "restaurante"])
    simular(monkeypatch, analisis, BUSCAR, PLAN)
    advertencias = analizar(cliente).json()["recomendacion"]["advertencias"]
    assert any("restaurante" in a and "No incluí" in a for a in advertencias)


def test_busqueda_por_plurales_y_sin_relleno():
    assert tools.buscar_lugares("restaurantes")["lugares"]
    nombres = [l["nombre"] for l in tools.buscar_lugares("parque de diversiones")["lugares"]]
    assert nombres == ["Mundo Aventura", "Salitre Mágico"]
    assert tools.buscar_lugares("diamantes")["lugares"] == []


def test_la_parada_incluye_la_nota(cliente, monkeypatch):
    plan = {"accion": "final", "resultado": {"titulo": "t", "resumen": "r",
            "paradas": [{"lugar": "Mundo Aventura"}], "fuentes": ["lugares.csv"]}}
    simular(monkeypatch, COMPLETO, BUSCAR, plan)
    parada = analizar(cliente).json()["recomendacion"]["paradas"][0]
    assert "Pasaporte" in parada["nota"]


def test_ajustar_un_caso_existente_reutiliza_el_caso(cliente, monkeypatch):
    simular(monkeypatch, COMPLETO, BUSCAR, PLAN)
    caso_id = analizar(cliente).json()["id"]
    simular(monkeypatch, dict(COMPLETO, intereses=["museo", "restaurante"]), BUSCAR, PLAN)
    nuevo = cliente.post("/api/analizar", data={"descripcion": "agrega un restaurante", "caso_id": caso_id}).json()
    assert nuevo["id"] == caso_id and "restaurante" in nuevo["analisis"]["intereses"]


OSM = {"fuente": "OpenStreetMap/Overpass", "tipo": "restaurante", "cerca_de": "x",
       "lugares": [{"nombre": "Restaurante Real", "lat": 4.60, "lon": -74.07, "distancia_km": 0.5,
                    "cocina": "", "horario": "Mo-Su 12:00-20:00", "direccion": "Calle 10", "web": ""}]}


def test_lugar_de_internet_se_verifica_y_el_precio_es_estimado(cliente, monkeypatch):
    monkeypatch.setitem(tools.HERRAMIENTAS, "buscar_cerca", (lambda **a: OSM, "prueba"))
    monkeypatch.setitem(tools.HERRAMIENTAS, "buscar_en_internet",
                        (lambda **a: {"error": "La búsqueda web no está disponible"}, "prueba"))
    juntas = {"accion": "herramientas", "llamadas": [
        {"nombre": "buscar_lugares", "args": {"interes": "museo"}},
        {"nombre": "buscar_cerca", "args": {"tipo": "restaurante"}},
        {"nombre": "buscar_en_internet", "args": {"consulta": "precios"}}]}
    plan = {"accion": "final", "resultado": {"titulo": "t", "resumen": "r", "fuentes": [],
            "paradas": [{"lugar": "Museo del Oro", "interes": "museo"},
                        {"lugar": "Restaurante Real", "interes": "restaurante",
                         "costo_estimado_cop": 30000, "duracion_estimada_h": 1.5},
                        {"lugar": "Restaurante Fantasma", "interes": "restaurante"}]}}
    simular(monkeypatch, dict(COMPLETO, intereses=["museo", "restaurante"]), juntas, plan)
    rec = analizar(cliente).json()["recomendacion"]
    museo, real, fantasma = rec["paradas"]
    assert real["origen"] == "OpenStreetMap" and real["costo_es_estimado"] and real["lat"] == 4.60
    assert museo["origen"] == "Datos propios"
    assert fantasma["verificado"] is False
    assert rec["costo_total_cop"] == 5000 + 30000
    assert "OpenStreetMap/Overpass" in rec["fuentes"]
    assert not any("búsqueda web" in a for a in rec["advertencias"])   # el aviso solo va a trazas


def test_buscar_cerca_consulta_overpass(monkeypatch):
    class Resp:
        def raise_for_status(self): pass
        def json(self):
            return {"elements": [{"lat": 4.6, "lon": -74.07, "tags": {"name": "Parque X"}},
                                 {"lat": 4.7, "lon": -74.0, "tags": {}}]}
    monkeypatch.setattr(tools.httpx, "post", lambda *a, **k: Resp())
    tools._cache_cerca.clear()
    r = tools.buscar_cerca("parque de diversiones")
    assert [l["nombre"] for l in r["lugares"]] == ["Parque X"]
    assert tools._tipo_osm("parque de diversiones")[0] == [("tourism", "theme_park")]
    assert tools._tipo_osm("parque")[0] == [("leisure", "park")]


def test_buscar_cerca_falla_y_tipo_desconocido(monkeypatch):
    def falla(*a, **k):
        raise httpx.ConnectError("sin red")
    monkeypatch.setattr(tools.httpx, "post", falla)      # Overpass caido
    monkeypatch.setattr(tools.httpx, "get", falla)       # y Nominatim (plan B) tambien
    monkeypatch.setattr(tools.time, "sleep", lambda s: None)
    tools._cache_cerca.clear()
    assert "error" in tools.buscar_cerca("restaurante", "Zona T")
    assert "error" in tools.buscar_cerca("dinosaurios")


def test_busqueda_web_no_disponible_se_apaga(monkeypatch):
    def no_plan(consulta):
        raise llm.BusquedaNoDisponible("403")
    monkeypatch.setattr(llm, "buscar_web", no_plan)
    monkeypatch.setattr(tools, "_web_disponible", True)
    assert "error" in tools.buscar_en_internet("x")
    assert tools._web_disponible is False
    monkeypatch.setattr(tools, "_web_disponible", True)


def test_buscar_cerca_usa_nominatim_si_overpass_falla(monkeypatch):
    class Resp:
        def __init__(self, datos): self.datos = datos
        def raise_for_status(self): pass
        def json(self): return self.datos
    def post(*a, **k):
        raise httpx.ConnectError("overpass caido")
    monkeypatch.setattr(tools.httpx, "post", post)
    monkeypatch.setattr(tools.httpx, "get", lambda *a, **k: Resp(
        [{"lat": "4.60", "lon": "-74.07", "name": "Restaurante Plan B", "display_name": "Restaurante Plan B, Bogotá"}]))
    monkeypatch.setattr(tools.time, "sleep", lambda s: None)
    tools._cache_cerca.clear()
    r = tools.buscar_cerca("restaurante")
    assert r["fuente"] == "OpenStreetMap/Nominatim" and r["lugares"][0]["nombre"] == "Restaurante Plan B"


def test_lee_json_con_datos_extra():
    assert llm._leer_json('{"a": 1}\n{"b": 2}') == {"a": 1}
    assert llm._leer_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert llm._leer_json('Claro: {"a": 1} listo') == {"a": 1}


def test_segunda_pasada_si_se_usa_poco_presupuesto(cliente, monkeypatch):
    barato = {"accion": "final", "resultado": {"titulo": "t", "resumen": "r", "fuentes": [],
              "paradas": [{"lugar": "Museo del Oro", "interes": "museo"}]}}
    completo = {"accion": "final", "resultado": {"titulo": "t2", "resumen": "r", "fuentes": [],
                "paradas": [{"lugar": "Museo del Oro", "interes": "museo"},
                            {"lugar": "Mundo Aventura", "interes": "museo"}]}}
    monkeypatch.setitem(tools.HERRAMIENTAS, "buscar_cerca", (lambda **a: OSM, "prueba"))
    simular(monkeypatch, dict(COMPLETO, presupuesto_cop=100000, horas_disponibles=9),
            barato, completo)
    rec = analizar(cliente).json()["recomendacion"]
    assert rec["titulo"] == "t2" and rec["costo_total_cop"] == 88000
