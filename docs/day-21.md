# Día 21 -  Implementar Function Calling y conectar Gmail

### Qué hace

- Declara la herramienta `create_draft` para que Gemini pida crear borradores.
- Desactiva la ejecución automática: el modelo propone la llamada y Python valida y ejecuta.
- Valida cada llamada antes de tocar Gmail: `quote_id` seleccionado por Python, destinatario
  igual al de la hoja, máximo de 5 borradores por ejecución, un borrador por cotización y
  campos obligatorios completos.
- Crea el borrador en Gmail con `users.drafts.create` (alcance `gmail.compose`). No existe
  ninguna función para enviar correos.
- Devuelve el resultado de cada herramienta al modelo con `Part.from_function_response`.

### Cómo funciona el ciclo

1. Python lee la hoja y filtra las oportunidades (lo hecho el día 19).
2. Se envía a Gemini el prompt del sistema, la lista de oportunidades y la declaración de la
   herramienta `create_draft`.
3. Gemini no ejecuta nada: responde con una o más `function_call` que dicen qué borrador
   quiere crear y con qué parámetros.
4. Python valida cada llamada contra los datos de la hoja y, si pasa, crea el borrador en
   Gmail.
5. El resultado de cada llamada (`ok` con el id del borrador, o `rejected` con el motivo) se
   devuelve al modelo como respuesta de función.
6. Gemini termina escribiendo el resumen para Santa con los borradores preparados y las
   cotizaciones que no se redactaron.

### Configuración

1. Habilita la Gmail API en el proyecto de Google Cloud.
2. Reautoriza una vez; el token anterior solo tenía permiso de Sheets:

   ```bash
   python auth.py
   ```

   Se abrirá el navegador para aprobar `spreadsheets.readonly` y `gmail.compose`.

3. Verifica las variables de `.env`: `GEMINI_API_KEY`, `GEMINI_MODEL` y `SPREADSHEET_ID`.

### Archivos y código

#### `auth.py` — permisos para Sheets y Gmail

Se añade `gmail.compose` a los alcances y se comprueba que el token guardado los tenga
todos. Si falta alguno, se fuerza el flujo de autorización otra vez.

```python
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]
creds = Credentials.from_authorized_user_file(str(TOKEN))
if not creds.has_scopes(SCOPES):
    creds = None   # token antiguo (solo Sheets): hay que reautorizar
```

#### `gmail.py` — crear borradores, nunca enviar

`build_message()` arma un correo de texto plano con `EmailMessage` y lo codifica en
base64url, que es lo que espera la API de Gmail. `create_draft()` lo guarda como borrador en
la cuenta autenticada (`userId="me"`).

```python
def build_message(recipient: str, subject: str, body: str) -> dict:
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    return {"raw": raw}

def create_draft(recipient: str, subject: str, body: str) -> str:
    service = build("gmail", "v1", credentials=get_credentials())
    draft = (
        service.users()
        .drafts()
        .create(userId="me", body={"message": build_message(recipient, subject, body)})
        .execute()
    )
    return draft["id"]
```

#### `tools.py` — declaración, validaciones y respuesta al modelo

La declaración describe la herramienta y sus cinco parámetros (`quote_id`, `recipient`,
`subject`, `body`, `reason`). Los nombres coinciden con los que menciona `SYSTEM_PROMPT`.

```python
CREATE_DRAFT_DECLARATION = types.FunctionDeclaration(
    name="create_draft",
    description="Crea un borrador de correo en Gmail para una cotización...",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={"quote_id": ..., "recipient": ..., "subject": ...,
                    "body": ..., "reason": ...},
        required=["quote_id", "recipient", "subject", "body", "reason"],
    ),
)
```

`execute_create_draft()` valida antes de llamar a Gmail: la cotización debe estar entre las
oportunidades seleccionadas, no puede repetirse en la misma ejecución, no se supera
`MAX_DRAFTS_PER_RUN` y el destinatario debe ser exactamente el correo de la hoja.

```python
if opportunity is None:
    return f"La cotización '{quote_id}' no está entre las oportunidades seleccionadas"
if quote_id in created:
    return "Ya se creó un borrador para esta cotización en esta ejecución"
if len(created) >= config.MAX_DRAFTS_PER_RUN:
    return f"Se alcanzó el máximo de {config.MAX_DRAFTS_PER_RUN} borradores"
if str(args["recipient"]).strip().lower() != expected:
    return "El destinatario no coincide con el correo registrado en la hoja"
```

Cuando la llamada es válida devuelve `{"status": "ok", "quote_id": ..., "draft_id": ...}`;
si no, `{"status": "rejected", "quote_id": ..., "error": ...}`. `run_tool_calls()` convierte
cada resultado en una respuesta de función con el mismo `id` de la llamada:

```python
part = types.Part.from_function_response(name=call.name, response=result, id=call.id)
```

#### `try_tools.py` — prueba manual del ciclo

Se desactiva la ejecución automática para que el ciclo sea visible: Gemini pide, Python
ejecuta y luego le devuelve el resultado.

```python
config = types.GenerateContentConfig(
    system_instruction=SYSTEM_PROMPT,
    tools=[CREATE_DRAFT_TOOL],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
)
```

El script envía solo las primeras oportunidades (por defecto, una) para probar barato, y
tiene un tope de 3 turnos para no quedarse en un ciclo si el modelo insiste.

#### `test_tools.py` — pruebas sin red

Con `unittest.mock.patch` se simula Gmail para comprobar la declaración de la herramienta,
la construcción del mensaje, los rechazos (cotización inexistente, correo distinto,
duplicado, tope alcanzado, campo vacío), el caso válido y que `gmail.py` no tenga ninguna
función de envío.

### Conceptos clave

- **El modelo propone, el código valida**: Gemini no tiene acceso directo a Gmail; solo pide
  una llamada y Python decide si se ejecuta.
- **El `id` de la llamada**: permite emparejar cada resultado con la petición que lo originó
  cuando el modelo hace varias llamadas.
- **Un borrador por cotización**: se rechaza la segunda llamada para la misma cotización en
  una ejecución, para no duplicar trabajo del modelo.
- **Nada se envía**: el alcance `gmail.compose` permite enviar, pero el módulo solo expone
  `drafts().create`; los borradores quedan en la carpeta de borradores de Gmail esperando a
  Santa.

### Prueba manual

```bash
python -m unittest -v
python try_tools.py 2026-12-17 1
```

Resultado esperado: el modelo pide una llamada a `create_draft`, Python valida la petición,
se crea un borrador en Gmail y el modelo termina con el resumen para Santa indicando el
borrador preparado. Si la llamada no pasa las validaciones, se rechaza y el motivo se le
informa al modelo para que lo reporte.

En la ejecución de ejemplo con los datos de prueba:

```text
Turno 1: el modelo pidió 1 llamada(s) a herramientas
  - create_draft · {'status': 'ok', 'quote_id': 'COT-001', 'draft_id': 'r785007443342563361'}
...
Borradores creados en esta ejecución (1):
  - COT-001 → borrador r785007443342563361
```

Al abrir Gmail se ve el borrador para Baltasar con el asunto de la cotización de los trineos
pequeños y los marcadores `[CONFIRMAR: ...]` que Santa debe completar antes de enviarlo.

### Decisiones de diseño

- La validación vive en código: el modelo nunca decide si una oportunidad califica ni a
  quién se escribe.
- Un solo `token.json` con ambos alcances para mantener la configuración simple.
- Se rechaza un segundo borrador para la misma cotización en una ejecución, aunque repetir
  el script completo sigue duplicando borradores (limitación conocida de la v1 al ser solo
  lectura; se revisa el día 23).
- Los errores de Gmail se devuelven al modelo como resultado de la herramienta para que los
  incluya en el resumen, sin detener el programa.
