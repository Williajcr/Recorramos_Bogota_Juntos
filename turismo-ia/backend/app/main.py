"""API REST con FastAPI."""
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from . import agents, config, database, llm, orchestrator, rag, tools
from .schemas import GuardarItinerario, Mensaje


@asynccontextmanager
async def inicio(app: FastAPI):
    database.crear_tablas()
    yield


app = FastAPI(title="Turismo IA Bogota", lifespan=inicio)


@app.exception_handler(llm.ErrorIA)
def fallo_ia(request, error):
    return JSONResponse(status_code=503, content={"detail": str(error)})


def buscar_caso(caso_id: int) -> dict:
    caso = database.obtener_caso(caso_id)
    if not caso:
        raise HTTPException(404, "El caso no existe")
    return caso


def leer(archivo: UploadFile) -> bytes:
    contenido = archivo.file.read(config.MAX_ARCHIVO + 1)
    if len(contenido) > config.MAX_ARCHIVO:
        raise HTTPException(413, "El archivo supera 5 MB")
    return contenido


@app.post("/api/analizar")
def analizar(descripcion: str = Form(..., min_length=3, max_length=2000),
             caso_id: int | None = Form(None),
             imagen: UploadFile | None = File(None)):
    datos, tipo = None, None
    if imagen and imagen.filename:
        tipo = imagen.content_type
        if tipo not in ("image/jpeg", "image/png", "image/webp"):
            raise HTTPException(400, "La imagen debe ser JPG, PNG o WEBP")
        datos = leer(imagen)

    if caso_id is None:
        caso_id = database.insertar("casos", descripcion=descripcion)
    else:
        buscar_caso(caso_id)                 # aclaracion de un caso que ya existe
    database.insertar("mensajes", caso_id=caso_id, rol="usuario", texto=descripcion)
    try:
        return orchestrator.procesar(caso_id, descripcion, datos, tipo)
    except llm.ErrorIA as error:
        agents.registrar(caso_id, "Orquestador", "error", {}, str(error))
        raise


@app.post("/api/casos/{caso_id}/chat")
def chat(caso_id: int, mensaje: Mensaje):
    caso = buscar_caso(caso_id)
    try:
        respuesta = agents.agente_asistente(caso, mensaje.texto)
    except llm.ErrorIA as error:
        agents.registrar(caso_id, "Asistente", "error", {}, str(error))
        raise
    database.insertar("mensajes", caso_id=caso_id, rol="usuario", texto=mensaje.texto)
    database.insertar("mensajes", caso_id=caso_id, rol="asistente", texto=respuesta.respuesta)
    return respuesta


@app.post("/api/itinerarios", status_code=201)
def guardar_itinerario(datos: GuardarItinerario):
    """Accion que modifica registros: solo se ejecuta con confirmacion del usuario."""
    caso = buscar_caso(datos.caso_id)
    if not datos.confirmado:
        raise HTTPException(400, "Se requiere la confirmación del usuario")
    if not caso["recomendacion"]:
        raise HTTPException(400, "El caso aún no tiene recomendación")
    nuevo = database.insertar("itinerarios", caso_id=datos.caso_id,
                              titulo=caso["recomendacion"]["titulo"],
                              contenido=caso["recomendacion"])
    agents.registrar(datos.caso_id, "Usuario", "guardar_itinerario", {"confirmado": True}, {"id": nuevo})
    return {"id": nuevo, "mensaje": f"Itinerario #{nuevo} guardado"}


@app.post("/api/documentos", status_code=201)
def subir_documento(archivo: UploadFile = File(...)):
    try:
        texto = rag.extraer_texto(archivo.filename, leer(archivo))
    except HTTPException:
        raise
    except Exception as error:               # PDF dañado, formato no admitido, etc.
        raise HTTPException(400, f"No se pudo leer el documento: {error}")
    database.insertar("documentos", nombre=archivo.filename, texto=texto)
    return {"mensaje": f"'{archivo.filename}' agregado a las fuentes"}


@app.get("/api/lugares")
def total_lugares():
    return {"total": len(tools.cargar_lugares())}


@app.get("/api/documentos")
def listar_documentos():
    return database.consultar("SELECT id, nombre FROM documentos ORDER BY id")


@app.get("/api/casos")
def listar_casos():
    return database.consultar("SELECT id, descripcion, fecha FROM casos ORDER BY id DESC")


@app.get("/api/casos/{caso_id}")
def ver_caso(caso_id: int):
    return buscar_caso(caso_id)
