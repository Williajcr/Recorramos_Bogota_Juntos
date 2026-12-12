"""Configuracion central: variables de entorno y rutas."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE = Path(__file__).resolve().parents[1]      # carpeta backend/
load_dotenv(BASE.parent / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash,gemini-3.5-flash-lite")
# Nivel de razonamiento de Gemini 3: "low" responde mas rapido. Vacio = no enviarlo.
GEMINI_THINKING_LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "low")
NOMINATIM_USER_AGENT = os.getenv("NOMINATIM_USER_AGENT", "turismo-ia-estudiantil")
DB_PATH = os.getenv("DB_PATH", str(BASE / "turismo.db"))
DATA_DIR = BASE / "data"
MAX_ARCHIVO = 5 * 1024 * 1024                   # 5 MB
