"""Orquestador: decide que agentes participan y en que orden.

  Analista -> estado "completo"?  si -> Planificador
                                  no -> se piden aclaraciones y se detiene el flujo
"""
import json

from . import agents, database


def procesar(caso_id: int, texto: str, imagen: bytes | None = None, tipo: str | None = None) -> dict:
    anterior = database.obtener_caso(caso_id)["analisis"]
    analisis = agents.agente_analista(caso_id, texto, anterior, imagen, tipo)

    recomendacion = None
    if analisis.estado == "completo":
        agents.registrar(caso_id, "Orquestador", "decision", {}, "Pasa al Planificador")
        recomendacion = agents.agente_planificador(caso_id, analisis)
    else:
        agents.registrar(caso_id, "Orquestador", "decision", {},
                         f"Se detiene por estado '{analisis.estado}' y pide aclaracion")

    datos = analisis.model_dump()
    database.ejecutar("UPDATE casos SET analisis=?, recomendacion=? WHERE id=?",
                      (json.dumps(datos, ensure_ascii=False), json.dumps(recomendacion, ensure_ascii=False), caso_id))
    return database.obtener_caso(caso_id)


