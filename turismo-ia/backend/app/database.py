"""Persistencia con SQLite: casos, mensajes, itinerarios, documentos y trazas."""
import json
import sqlite3
from contextlib import contextmanager

from . import config

TABLAS = """
CREATE TABLE IF NOT EXISTS casos(
  id INTEGER PRIMARY KEY, descripcion TEXT, analisis TEXT, recomendacion TEXT,
  fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS mensajes(
  id INTEGER PRIMARY KEY, caso_id INTEGER, rol TEXT, texto TEXT,
  fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS itinerarios(
  id INTEGER PRIMARY KEY, caso_id INTEGER, titulo TEXT, contenido TEXT,
  fecha TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS documentos(
  id INTEGER PRIMARY KEY, nombre TEXT, texto TEXT);
CREATE TABLE IF NOT EXISTS trazas(
  id INTEGER PRIMARY KEY, caso_id INTEGER, agente TEXT, herramienta TEXT,
  entrada TEXT, resultado TEXT, fecha TEXT DEFAULT CURRENT_TIMESTAMP);
"""


@contextmanager
def conexion():
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def crear_tablas():
    with conexion() as con:
        con.executescript(TABLAS)


def insertar(tabla: str, **campos) -> int:
    """Inserta una fila y devuelve su id. Los dict/list se guardan como JSON."""
    valores = [json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
               for v in campos.values()]
    columnas = ",".join(campos)
    marcas = ",".join("?" for _ in campos)
    with conexion() as con:
        return con.execute(f"INSERT INTO {tabla}({columnas}) VALUES({marcas})", valores).lastrowid


def consultar(sql: str, parametros: tuple = ()) -> list[dict]:
    with conexion() as con:
        return [dict(f) for f in con.execute(sql, parametros).fetchall()]


def ejecutar(sql: str, parametros: tuple = ()):
    with conexion() as con:
        con.execute(sql, parametros)


def obtener_caso(caso_id: int) -> dict | None:
    """Devuelve el caso completo con su historial (sirve despues de reiniciar)."""
    filas = consultar("SELECT * FROM casos WHERE id=?", (caso_id,))
    if not filas:
        return None
    caso = filas[0]
    caso["analisis"] = json.loads(caso["analisis"] or "null")
    caso["recomendacion"] = json.loads(caso["recomendacion"] or "null")
    caso["mensajes"] = consultar("SELECT rol, texto FROM mensajes WHERE caso_id=? ORDER BY id", (caso_id,))
    caso["trazas"] = consultar("SELECT agente, herramienta, entrada, resultado, fecha FROM trazas "
                               "WHERE caso_id=? ORDER BY id", (caso_id,))
    caso["itinerarios"] = consultar("SELECT id, titulo, contenido, fecha FROM itinerarios "
                                    "WHERE caso_id=? ORDER BY id", (caso_id,))
    return caso
