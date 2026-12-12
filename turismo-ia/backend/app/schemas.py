"""Estructuras que validan las respuestas del modelo y las peticiones."""
from typing import Literal

from pydantic import BaseModel, Field


class Analisis(BaseModel):
    estado: Literal["completo", "falta_informacion", "contradictorio", "fuera_de_caso"]
    intereses: list[str] = []
    presupuesto_cop: int | None = None
    horas_disponibles: float | None = None
    ubicacion: str | None = None
    observaciones_imagen: str | None = None
    preguntas: list[str] = []


class Parada(BaseModel):
    lugar: str
    motivo: str = ""
    interes: str = ""                         # interes del usuario que cubre esta parada
    costo_estimado_cop: int | None = None     # solo para lugares que no estan en los datos propios
    duracion_estimada_h: float | None = None
    direccion: str = ""


class Recomendacion(BaseModel):
    titulo: str
    resumen: str
    paradas: list[Parada] = []
    fuentes: list[str] = []
    advertencias: list[str] = []


class RespuestaChat(BaseModel):
    respuesta: str
    fuentes: list[str] = []
    proponer_guardado: bool = False


class Mensaje(BaseModel):
    texto: str = Field(min_length=1, max_length=1000)


class GuardarItinerario(BaseModel):
    caso_id: int
    confirmado: bool = False
