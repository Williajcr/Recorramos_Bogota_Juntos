"""RAG sencillo: parte los textos en fragmentos y los puntua con TF-IDF.

No se usa base vectorial (el enunciado no la exige). Es facil de explicar:
una palabra pesa mas si aparece en el fragmento y es rara en el resto.
"""
import io
import math
import re
import unicodedata
from collections import Counter

from pypdf import PdfReader

from . import config, database

VACIAS = {"de", "la", "el", "en", "y", "a", "los", "las", "un", "una", "por", "con",
          "para", "que", "del", "al", "se", "es", "lo", "su", "o", "me", "mi", "quiero"}


def tokenizar(texto: str) -> list[str]:
    sin_tildes = unicodedata.normalize("NFKD", texto.lower()).encode("ascii", "ignore").decode()
    palabras = [p for p in re.findall(r"[a-z0-9]+", sin_tildes) if p not in VACIAS]
    return [p[:-1] if len(p) > 3 and p.endswith("s") else p for p in palabras]   # museos -> museo


def fragmentar(texto: str, tamano: int = 600) -> list[str]:
    """Agrupa lineas hasta completar un tamano maximo aproximado."""
    fragmentos, actual = [], ""
    for linea in texto.splitlines():
        linea = linea.strip()
        while len(linea) > tamano:                # lineas muy largas se cortan
            fragmentos.append(linea[:tamano])
            linea = linea[tamano:]
        if actual and len(actual) + len(linea) > tamano:
            fragmentos.append(actual)
            actual = ""
        actual = f"{actual}\n{linea}".strip()
    if actual:
        fragmentos.append(actual)
    return fragmentos


def extraer_texto(nombre: str, contenido: bytes) -> str:
    extension = nombre.lower().rsplit(".", 1)[-1]
    if extension == "pdf":
        texto = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(contenido)).pages)
    elif extension in ("txt", "csv"):
        texto = contenido.decode("utf-8-sig", errors="replace")
    else:
        raise ValueError("Solo se aceptan archivos PDF, TXT o CSV")
    if not texto.strip():
        raise ValueError("El documento no tiene texto legible")
    return texto


def _fuentes() -> list[tuple[str, str]]:
    propias = [(p.name, p.read_text(encoding="utf-8")) for p in sorted(config.DATA_DIR.glob("*.txt"))]
    subidas = [(d["nombre"], d["texto"]) for d in database.consultar("SELECT nombre, texto FROM documentos")]
    return propias + subidas


def buscar(consulta: str, k: int = 4) -> list[dict]:
    """Devuelve los k fragmentos mas relevantes con el nombre de su fuente."""
    fragmentos = [(nombre, f) for nombre, texto in _fuentes() for f in fragmentar(texto)]
    conteos = [Counter(tokenizar(f)) for _, f in fragmentos]
    palabras = set(tokenizar(consulta))
    total = len(fragmentos)

    resultados = []
    for (nombre, texto), conteo in zip(fragmentos, conteos):
        puntaje = 0.0
        for palabra in palabras:
            if conteo[palabra]:
                en_cuantos = sum(1 for c in conteos if c[palabra])
                puntaje += (1 + math.log(conteo[palabra])) * math.log(1 + total / en_cuantos)
        if puntaje > 0:
            resultados.append({"fuente": nombre, "texto": texto, "puntaje": round(puntaje, 2)})
    return sorted(resultados, key=lambda r: r["puntaje"], reverse=True)[:k]
