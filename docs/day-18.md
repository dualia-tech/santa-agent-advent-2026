# 📅 Día 18 — Google Sheets como fuente de datos

> **Objetivo del día:** crear la hoja de cálculo con las cotizaciones de Santa y leer sus registros desde Python.

Hasta ahora el agente solo existía en papel. Hoy le damos su fuente de información: una hoja de Google Sheets que funciona como el cuaderno de Santa, y un script en Python que la lee de forma segura.

**Al terminar el día tendrás:**

- [x] Una hoja de Google Sheets con 13 cotizaciones de prueba
- [x] Un proyecto de Google Cloud con las APIs necesarias habilitadas
- [x] Credenciales OAuth para que Python acceda a la hoja
- [x] Un script que lee la hoja y devuelve cada cotización como un diccionario de Python

> El agente **solo lee** la hoja. No escribe en ella, no envía correos y no modifica nada. Es una decisión de diseño de la v1 (ver *Decisiones de diseño*, al final de este día).

---

### Requisitos previos

- Python 3.10 o superior
- Una cuenta de Google

## `requirements.txt` — dependencias
 
```
gspread
google-auth-oauthlib
python-dotenv
```
 
| Paquete | Para qué se usa | Se usa desde |
|---|---|---|
| `gspread` | Leer la hoja de Google Sheets | Día 18 |
| `google-auth-oauthlib` | Autenticación OAuth con Google | Día 18 |
| `python-dotenv` | Cargar las variables de entorno desde `.env` | Día 18 |

 
---
 
### `.env.example` — variables de entorno
 
Es la plantilla que sí se sube al repositorio, sin valores. Cada persona la copia a `.env` y completa los suyos.
 
```
# ID de la hoja de Google Sheets: el fragmento de la URL entre /d/ y /edit. Se usa desde el día 18.
SPREADSHEET_ID=
```
 
| Variable | Qué contiene | Se usa desde |
|---|---|---|
| `SPREADSHEET_ID` | Identificador de la hoja de cotizaciones | Día 18 |
 
 
---
 
### `.gitignore` — proteger los secretos
 
```
.env
credentials.json
token.json
.venv/
__pycache__/
```
 
`.env`, `credentials.json` y `token.json` contienen claves y permisos de acceso: **nunca deben subirse al repositorio**.
 
---
 
### Preparar el entorno
 
```bash
python -m venv .venv
source .venv/bin/activate      # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # en Windows: copy .env.example .env
```
 


---

### Paso 1. La hoja de cálculo

#### Estructura

Cada fila es una cotización y cada columna es un dato:

| Columna | Descripción |
|---|---|
| `id_cotizacion` | Identificador único (`COT-001`) |
| `cliente` | Quién recibió la cotización (por ejemplo, Reyes Magos) |
| `contacto` | Persona con quien se habla |
| `email` | Correo del contacto |
| `regalo_cotizado` | Qué se cotizó |
| `monto` | Importe de la cotización |
| `fecha_envio` | Cuándo se envió la cotización |
| `estado` | Estado actual (ver abajo) |
| `fecha_ultimo_contacto` | Último contacto con el cliente |
| `num_seguimientos` | Cuántos seguimientos se han hecho |
| `notas` | Resumen de la conversación |

La columna **`notas`** es la más importante: de ahí sale el contexto que el modelo usará para personalizar cada correo.

#### Estados permitidos

`Respondió` · `Interesado` · `Sin respuesta` · `Ganada` · `Perdida`

Deben escribirse exactamente igual (mayúsculas y acentos) en la hoja y en `config.py`.

#### Importar los datos de prueba

El archivo [`cotizaciones_polo_norte.csv`](./cotizaciones_polo_norte.csv) trae 13 cotizaciones.

1. En Google Sheets: **Archivo → Importar → Subir** y elige el CSV.
2. En *Ubicación de la importación*, elige **Crear una nueva hoja de cálculo**.
3. **Desmarca** la opción *Convertir texto en números, fechas y fórmulas*.
4. Copia el **ID de la hoja**: es el fragmento de la URL entre `/d/` y `/edit`.

> **¿Por qué desmarcar la conversión?** Si Google convierte las fechas, las muestra según tu configuración regional (por ejemplo `15/12/2026`) y `gspread` devolvería ese formato. Dejándolas como texto `AAAA-MM-DD`, el resultado es idéntico en cualquier configuración.

<!-- Captura sugerida: la hoja ya importada, con las 13 filas visibles -->

#### Qué prueba cada fila

Los datos están calculados con fecha de referencia **17 de diciembre de 2026** y cubren cada regla de negocio:

| ID | Situación | Qué debería pasar |
|---|---|---|
| COT-001 | `Respondió`, Santa no ha contestado | Califica, prioridad alta |
| COT-002 | `Sin respuesta`, 12 días, 1 seguimiento | Califica |
| COT-003 | `Interesado`, 7 días | Califica |
| COT-004 | `Interesado`, 2 días | No: contacto muy reciente |
| COT-005 | `Sin respuesta`, 3 días | No: aún no toca |
| COT-006 | `Ganada` | No: cotización cerrada |
| COT-007 | `Perdida` | No: cotización cerrada |
| COT-008 | `Sin respuesta`, 3 seguimientos ya hechos | No: se sugiere cerrarla |
| COT-009 | `Interesado`, 9 días, **sin correo** | No se puede redactar: se reporta |
| COT-010 | `Sin respuesta`, 8 días | Califica |
| COT-011 | `Interesado`, 5 días, 2 seguimientos | Califica |
| COT-012 | `Sin respuesta`, **exactamente 5 días** | Caso límite: califica |
| COT-013 | `Interesado`, **exactamente 3 días** | Caso límite: califica |

Siete cotizaciones califican, más que el tope de 5 borradores por ejecución. Así podremos probar ese límite el día 19.

---

### Paso 2. Configurar Google Cloud

Python necesita permiso para leer tu hoja. Ese permiso se gestiona desde Google Cloud.

#### 2.1 Crear el proyecto

1. Entra a [console.cloud.google.com](https://console.cloud.google.com).
2. Crea un proyecto nuevo, por ejemplo `agente-polo-norte`.
3. Asegúrate de tenerlo seleccionado en la barra superior.

#### 2.2 Habilitar las APIs

En **APIs y servicios → Biblioteca**, busca y habilita:

- **Google Sheets API** (la usamos hoy)
- **Gmail API** (la usaremos el día 21; la habilitamos ahora para no volver)

#### 2.3 Pantalla de consentimiento OAuth

En la consola nueva se llama **Google Auth Platform**.

1. Configura el tipo de usuario como **Externo**.
2. Completa los datos básicos (nombre de la app y tu correo de contacto).
3. En **Usuarios de prueba**, agrega **tu propio correo de Google**. Sin esto, Google bloquea el acceso.

#### 2.4 Crear las credenciales

1. Ve a **Credenciales → Crear credenciales → ID de cliente de OAuth**.
2. Elige el tipo **Aplicación de escritorio**.
3. Descarga el JSON y guárdalo como **`credentials.json`** en la raíz del proyecto.

<!-- Captura sugerida: la lista de APIs habilitadas y la pantalla de credenciales (sin mostrar secretos) -->

> ⚠️ **`credentials.json` y `token.json` son secretos.** Nunca los subas a GitHub ni los muestres en videos o capturas.

---

### Paso 3. Entorno de Python

```bash
python -m venv .venv
source .venv/bin/activate      # en Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Copia `.env.example` a `.env` y completa el ID de la hoja:

```
SPREADSHEET_ID=el_id_que_copiaste_en_el_paso_1
```

Verifica que tu `.gitignore` incluya:

```
.env
credentials.json
token.json
.venv/
```

---

### Paso 4. El código

#### `auth.py` — autenticación

Se encarga de que Python tenga permiso para leer la hoja. La primera vez abre el navegador para que autorices el acceso y guarda el resultado en `token.json`; las siguientes veces lo reutiliza.

```python
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Hoy solo necesitamos leer. El permiso de Gmail se agrega el día 21.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
TOKEN = Path("token.json")
CREDENCIALES = Path("credentials.json")


def obtener_credenciales() -> Credentials:
    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flujo = InstalledAppFlow.from_client_secrets_file(str(CREDENCIALES), SCOPES)
            creds = flujo.run_local_server(port=0)
        TOKEN.write_text(creds.to_json())
    return creds
```

El permiso solicitado es `spreadsheets.readonly`: **solo lectura**. Aunque hubiera un error en el código, el agente no podría modificar la hoja.

#### `main.py` — lectura de la hoja

```python
import os

import gspread
from dotenv import load_dotenv

from auth import obtener_credenciales

load_dotenv()


def read_quotes() -> list[dict]:
    """Devuelve cada fila de la hoja como un diccionario."""
    client = gspread.authorize(get_credentials())
    spreadSheet = client.open_by_key(os.environ["SPREADSHEET_ID"]).sheet1
    return spreadSheet.get_all_records()


# Por ahora mostrar las cotizaciones del SpreadSheet
if __name__ == "__main__":
    quotes = read_quotes()
    print(f"Se leyeron {len(quotes)} cotizaciones")
    print(quotes[0])

```

`get_all_records()` usa la primera fila como encabezados y devuelve una lista de diccionarios, uno por cotización. Es el formato que usaremos el día 19 para filtrar.

---

### Paso 5. Ejecutar

```bash
python main.py
```

La primera vez se abrirá el navegador. Inicia sesión con la cuenta que agregaste como usuario de prueba y acepta el permiso. Si ves el aviso *"Google no ha verificado esta aplicación"*, es normal: es tu propia app en modo de prueba. Entra en *Configuración avanzada* y continúa.

**Resultado esperado:**

```
Se leyeron 13 cotizaciones
{'id_cotizacion': 'COT-001', 'cliente': 'Reyes Magos', 'contacto': 'Baltasar', ...}
```

<!-- Captura sugerida: la terminal con el resultado -->

---

### Problemas frecuentes

| Síntoma | Causa probable | Solución |
|---|---|---|
| El navegador muestra *"Acceso bloqueado"* o error 403 `access_denied` | Tu correo no está como usuario de prueba | Agrégalo en la pantalla de consentimiento (paso 2.3) |
| Error 403 que menciona que la Sheets API no está habilitada | La API no está activa en el proyecto | Habilítala (paso 2.2) y espera un par de minutos |
| `KeyError: 'SPREADSHEET_ID'` | Falta el archivo `.env` o la variable | Revisa el paso 3 |
| `SpreadsheetNotFound` | ID incorrecto, o la hoja pertenece a otra cuenta | Verifica el ID y que autorizaste con la cuenta dueña de la hoja |
| `FileNotFoundError: credentials.json` | El archivo no está en la raíz del proyecto | Colócalo ahí o revisa el nombre |
| `RefreshError: invalid_grant` días después | En modo de prueba, el permiso guardado caduca | Borra `token.json` y vuelve a autorizar |
| Las fechas salen como `15/12/2026` | Se importó con la conversión activada | Reimporta desmarcándola (paso 1) |

---

### Decisiones de diseño

- **Solo lectura.** El agente lee la hoja y nunca la modifica. Es más simple de entender y más seguro. La consecuencia es que, si el agente se ejecuta dos veces, podría crear borradores duplicados. Lo probaremos como caso de prueba el día 23.
- **Permiso mínimo.** Se pide `spreadsheets.readonly`, no acceso completo a Drive.
- **Fechas como texto `AAAA-MM-DD`.** Evita depender de la configuración regional del usuario.
- **Solo cinco estados.** Corresponden a las situaciones de la historia: respondieron, están interesados, dejaron de contestar, ganadas y perdidas.
- **Una credencial para Sheets y Gmail.** Habilitamos ambas APIs desde hoy; el permiso de Gmail se agrega el día 21.

---

### Estructura del proyecto al final del día 18

```
agente-polo-norte/
├── README.md
├── auth.py                         # autenticación con Google
├── main.py                       # lectura de la hoja
├── dummy-data
    ├── cotizaciones_polo_norte.csv     # datos de prueba
├── requirements.txt
├── .env.example
└── .gitignore
```

### Siguiente: Día 19

Con los datos ya disponibles en Python, implementaremos los **criterios para seleccionar oportunidades**: qué cotizaciones necesitan seguimiento y en qué orden.