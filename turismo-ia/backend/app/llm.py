"""Unico punto de contacto con Gemini. En las pruebas se reemplaza por un falso.

Rapidez y respaldo:
- Se pide un nivel de razonamiento bajo (GEMINI_THINKING_LEVEL).
- Si un modelo esta saturado (503) o sin cupo (429), se pasa de inmediato al siguiente
  modelo de la lista GEMINI_MODEL (separados por coma). Si todos fallan, se espera
  unos segundos y se hace una segunda ronda.
"""
import json
import time

import httpx2
from google import genai
from google.genai import errors, types

from . import config

RONDAS = 2
ESPERA_SEGUNDOS = 3
CODIGOS_TEMPORALES = {429, 500, 503, 504}   # vale la pena cambiar de modelo o reintentar


class ErrorIA(Exception):
    """Falla del modelo: sin clave, sin cuota, sin red o respuesta invalida."""


class BusquedaNoDisponible(ErrorIA):
    """La busqueda web (Google Search) no esta incluida en el plan o modelo de la clave."""


def _modelos() -> list[str]:
    return [m.strip() for m in config.GEMINI_MODEL.split(",") if m.strip()]


def _leer_json(texto: str) -> dict:
    """Lee el primer objeto JSON del texto; ignora cercas ``` o texto extra despues."""
    texto = (texto or "").strip()
    if texto.startswith("```"):
        texto = texto.strip("`").removeprefix("json").strip()
    inicio = texto.find("{")
    if inicio < 0:
        raise ValueError("la respuesta no contiene un objeto JSON")
    datos, _ = json.JSONDecoder().raw_decode(texto[inicio:])
    return datos


def _llamar(modelo: str, partes: list, instrucciones: str, nivel: str = "") -> dict:
    ipv4 = httpx2.HTTPTransport(local_address="0.0.0.0")      # fuerza IPv4
    cliente = genai.Client(api_key=config.GEMINI_API_KEY,
                           http_options=types.HttpOptions(
                               timeout=60000, client_args={"transport": ipv4}))
    ajustes = dict(system_instruction=instrucciones,
                   response_mime_type="application/json", temperature=0.2)
    if nivel:
        ajustes["thinking_config"] = types.ThinkingConfig(thinking_level=nivel)
    respuesta = cliente.models.generate_content(
        model=modelo, contents=partes, config=types.GenerateContentConfig(**ajustes))
    return _leer_json(respuesta.text)


def _intentar(modelo: str, partes: list, instrucciones: str) -> dict:
    """Llama al modelo. Si no acepta el nivel de razonamiento, repite sin ese ajuste."""
    nivel = config.GEMINI_THINKING_LEVEL
    try:
        return _llamar(modelo, partes, instrucciones, nivel)
    except errors.APIError as error:
        if nivel and error.code == 400 and "thinking" in str(error).lower():
            return _llamar(modelo, partes, instrucciones, "")
        raise


def generar_json(instrucciones: str, contenido: str,
                 imagen: bytes | None = None, tipo_imagen: str | None = None) -> dict:
    if not config.GEMINI_API_KEY:
        raise ErrorIA("Falta GEMINI_API_KEY en el archivo .env")

    partes = [contenido]
    if imagen:
        partes.append(types.Part.from_bytes(data=imagen, mime_type=tipo_imagen))

    ultimo_error = None
    for ronda in range(RONDAS):
        for modelo in _modelos():
            try:
                datos = _intentar(modelo, partes, instrucciones)
            except errors.APIError as error:
                if error.code in (401, 403) or "api key" in str(error).lower():
                    raise ErrorIA("La clave de Gemini no es valida. "
                                  "Revisa GEMINI_API_KEY en el archivo .env") from error
                ultimo_error = f"{modelo}: {error.code} {error.status}"
                continue                           # pasa al siguiente modelo
            except Exception as error:             # red, JSON invalido, etc.
                raise ErrorIA(f"No fue posible obtener respuesta del modelo: {error}") from error
            if not isinstance(datos, dict):
                raise ErrorIA("El modelo no devolvio un objeto JSON")
            return datos
        if ronda + 1 < RONDAS:
            time.sleep(ESPERA_SEGUNDOS)

    raise ErrorIA("Ningún modelo respondió. Último error -> " + str(ultimo_error)
                  + ". Intenta de nuevo en unos minutos.")


def buscar_web(consulta: str) -> tuple[str, list[dict]]:
    """Busqueda en internet con Gemini + Google Search. Devuelve (texto, [{titulo, url}]).

    Un solo intento y sin formato JSON (no se puede combinar con la busqueda).
    """
    if not config.GEMINI_API_KEY:
        raise ErrorIA("Falta GEMINI_API_KEY en el archivo .env")
    ipv4 = httpx2.HTTPTransport(local_address="0.0.0.0")
    cliente = genai.Client(api_key=config.GEMINI_API_KEY,
                           http_options=types.HttpOptions(
                               timeout=40000, client_args={"transport": ipv4}))
    ajustes = types.GenerateContentConfig(
        system_instruction=("Responde en español, en maximo 8 lineas, con datos concretos y actuales "
                            "de Bogota (nombres exactos, precios en COP, horarios). "
                            "Si no encuentras un dato, dilo."),
        tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0.2)
    try:
        respuesta = cliente.models.generate_content(
            model=_modelos()[0], contents=consulta, config=ajustes)
    except errors.APIError as error:
        if error.code in (400, 403, 404, 429):
            raise BusquedaNoDisponible(f"{error.code} {error.status}") from error
        raise ErrorIA(f"{error.code} {error.status}") from error
    except Exception as error:
        raise ErrorIA(str(error)) from error

    enlaces = []
    try:
        for trozo in respuesta.candidates[0].grounding_metadata.grounding_chunks or []:
            if trozo.web and trozo.web.uri:
                enlaces.append({"titulo": trozo.web.title or trozo.web.domain or "Fuente web",
                                "url": trozo.web.uri})
    except (AttributeError, IndexError, TypeError):
        pass
    return respuesta.text or "", enlaces[:5]
