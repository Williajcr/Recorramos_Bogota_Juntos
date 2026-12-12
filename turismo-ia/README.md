# Recorramos Bogotá juntos

Actividad entregable, Unidad III · UNIMINUTO
**Caso 2:** Turismo y planificación de experiencias.
**Integrantes:** William Castañeda, Ingrit Rodriguez,Alejandro Uribe

## Descripción
Aplicación web que recibe una descripción (y opcionalmente una imagen), analiza intereses,
presupuesto, tiempo y ubicación, y propone un itinerario en Bogotá. Es informativa: no hay
pagos ni reservas.

**Usuarios:** turistas y residentes que quieren planear una salida.
**Funciones:** análisis multimodal, aclaraciones, itinerario, mapa, chat, carga de documentos,
guardado con confirmación, historial y trazabilidad.

## Arquitectura

```mermaid
flowchart LR
  UI[React] --> API[FastAPI]
  API --> ORQ[Orquestador]
  ORQ --> A[Agente Analista]
  ORQ --> P[Agente Planificador]
  API --> S[Agente Asistente]
  A --> LLM[Gemini]
  P --> LLM
  S --> LLM
  P --> H[Herramientas]
  S --> H
  H --> CSV[(lugares.csv)]
  H --> RAG[(Guía y documentos)]
  H --> OSM[Nominatim]
  API --> DB[(SQLite)]
```

## Tecnologías y modelo
React + Vite, Python + FastAPI, SQLite, Gemini (`google-genai`).
El modelo se configura en `GEMINI_MODEL` (lista separada por comas: si el primero está saturado o sin cupo, la app reintenta y pasa al siguiente).

**Justificación:** analiza texto e imagen en la misma petición, responde en JSON, es un modelo
"Flash" (orientado a baja latencia y bajo costo) y tiene nivel gratuito. Los límites del nivel
gratuito cambian: revisarlos en Google AI Studio. No enviar datos personales.

**Rapidez:** cada consulta usa pocas llamadas al modelo. Los agentes piden varias herramientas en un
mismo turno, las distancias las calcula la aplicación y se pide a Gemini un nivel de razonamiento
bajo (`GEMINI_THINKING_LEVEL`). Si un modelo está saturado, se pasa de inmediato al siguiente.

## Agentes
| Agente | Objetivo | Entradas | Herramientas | Decide | Resultado |
|---|---|---|---|---|---|
| Analista | Entender la solicitud | Texto, imagen, datos previos | Modelo multimodal | Si está completo, falta información, es contradictorio o ajeno | JSON de análisis |
| Planificador | Armar el itinerario | Análisis y fragmentos RAG | Las cuatro | Qué herramienta usar y cuándo terminar | JSON de itinerario |
| Asistente | Responder preguntas | Historial, caso, pregunta | Las cuatro | Si consulta algo o propone guardar | Respuesta con fuentes |

**Orquestación** (`orchestrator.py`): el Planificador solo participa si el Analista devuelve
`completo`; si no, se piden aclaraciones. El Asistente participa en el chat.
Los agentes con herramientas tienen un máximo de 6 pasos.

## Herramientas y acción
- `buscar_lugares`: datos propios (`lugares.csv`).
- `buscar_documentos`: RAG sobre la guía y los PDF, TXT o CSV cargados.
- `geocodificar`: servicio externo Nominatim (OpenStreetMap).
- `calcular_distancia`: Haversine (línea recta).
- **Acción:** guardar itinerario, solo con confirmación del usuario.

## RAG
Los textos se parten en fragmentos de unos 600 caracteres, se puntúan con TF-IDF y los 4
mejores se agregan al contexto antes de generar. Las fuentes se muestran en pantalla y se
descartan las que el modelo mencione sin haberlas recuperado.

## Fuentes
- `backend/data/lugares.csv` (23 lugares: museos, parques, parques de diversiones, restaurantes y zonas gastronómicas) y `guia_bogota.txt`: datos propios elaborados para el proyecto. La columna `nota` guarda datos de cada sitio (tarifas, horarios, aclaraciones).
  Costos, duraciones y coordenadas son **aproximados y de referencia**.
- Nominatim: © colaboradores de OpenStreetMap. Se respeta 1 petición por segundo, User-Agent
  propio y caché ([política](https://operations.osmfoundation.org/policies/nominatim/)).

## Instalación y ejecución (Visual Studio Code)
Requisitos: Python 3.11 o superior y Node.js 22.

1. Copiar `.env.example` como `.env` y poner la clave de https://aistudio.google.com/apikey
2. Terminal 1 (backend):
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```
3. Terminal 2 (frontend):
```bash
cd frontend
npm install
npm run dev
```
4. Abrir http://localhost:5173

## Pruebas
```bash
cd backend
python -m pytest -v
```
Resultado: **26 pruebas aprobadas**, con el modelo y la falla de mapas **simulados**.

| Escenario | Esperado | Automática |
|---|---|---|
| Entrada válida | Itinerario, lugares verificados | Aprobada |
| Falta información / contradictoria / ajena | No planifica y pide aclaración | Aprobada |
| Falla del modelo o JSON inválido | Error 503 | Aprobada |
| Falla del servicio de mapas | Devuelve error controlado | Aprobada |
| Guardar sin y con confirmación | Rechaza / guarda y persiste | Aprobada |
| Chat | Guarda el historial | Aprobada |
| Documento cargado | Se recupera por RAG | Aprobada |
| Distancia | Valor razonable | Aprobada |

### Pruebas con servicios reales (Gemini y OpenStreetMap)
Realizadas el 8 de diciembre de 2026 con la aplicación en ejecución.

| Prueba | Resultado obtenido |
|---|---|
| "Me gustan los museos y la historia. Tengo 50.000 pesos y 6 horas. Salgo desde La Candelaria, en Bogotá" | Itinerario con Plaza de Bolívar, Museo del Oro y Museo Nacional; costo y tiempo calculados por la aplicación; fuentes: `lugares.csv`, `guia_bogota.txt` y OpenStreetMap |
| Guardar el itinerario | Pidió confirmación y guardó el registro "Guardado #1" |
| Chat: "¿cómo puedo ir vestido?" | Respondió con la guía propia y citó `guia_bogota.txt` |
| "Quiero pasear" | Estado `falta_informacion`; preguntó actividades, horas, zona y presupuesto; no armó itinerario |
| "Tengo 0 pesos pero quiero un tour de lujo" | Estado `contradictorio`; pidió aclarar el presupuesto; no armó itinerario |
| "¿Cómo hago una torta?" | Estado `fuera_de_caso`; redirigió al turismo |
| Foto de Monserrate + texto sobre museos | El análisis identificó el Santuario de Monserrate; el itinerario combinó Museo Botero y Cerro de Monserrate, y explicó por qué se dejó fuera el Museo del Oro |
| Foto de una mascota + texto de turismo | Estado `fuera_de_caso`; preguntó si la foto estaba relacionada con la solicitud |
| Cargar un TXT y preguntar por su contenido | Respondió con los datos del archivo y citó `nota.txt` |
| Reiniciar la aplicación | El historial, el chat y el itinerario guardado se recuperaron |
| Fallo real del modelo (error 503, alta demanda) | La aplicación mostró el mensaje de error sin romperse; después se agregaron reintentos y modelos de respaldo |
| Clave errónea | Pendiente |

## Limitaciones
La aplicación solo recomienda los lugares de `lugares.csv`; no consulta restaurantes ni precios en tiempo real. Si el usuario pide un tipo de lugar que no está en los datos, la aplicación lo advierte en lugar de inventarlo. Para ampliar la cobertura bastan nuevas filas en el CSV. Las coordenadas de los lugares agregados son aproximadas (el enlace «Ver en el mapa» busca el lugar por nombre).
Solo Bogotá; sin cálculo de rutas por calles; sin usuarios ni inicio de sesión (uso local);
la imagen se analiza pero no se almacena.


## Fuentes de información (datos propios + internet)

| Herramienta | Fuente | Para qué sirve |
|---|---|---|
| `buscar_lugares` | `lugares.csv` (datos propios) | Lugares con precio y duración verificados |
| `buscar_documentos` | Guía y documentos cargados (RAG) | Consejos y contexto con fuente |
| `buscar_cerca` | OpenStreetMap / Overpass (gratis) | Restaurantes, parques de diversiones, museos, etc. reales de Bogotá |
| `buscar_en_internet` | Gemini + Google Search | Precios, horarios y eventos actuales |
| `geocodificar` | Nominatim | Ubicar el punto de partida |

Cada parada muestra su origen (Datos propios, OpenStreetMap o Internet). Los precios y duraciones que no son
de los datos propios se marcan como "estimado" o "no confirmado". Una parada que no aparece en ninguna
herramienta se marca como no confirmada.

Limitación: la búsqueda web de Gemini normalmente exige un plan de pago; si no está disponible, la app
sigue funcionando con OpenStreetMap y lo registra en la trazabilidad.
