# Probar escenarios, errores y decisiones

### Qué cambió

- **Regla 5 y `Respondió`:** un cliente que ya respondió siempre recibe borrador, aunque
  tenga 3 seguimientos previos. La sugerencia de cerrar sigue aplicando a `Interesado` y
  `Sin respuesta`.
- **Datos rotos:** `num_seguimientos` o `monto` no numéricos se reportan en `missing_data`
  en lugar de romper la ejecución. Un `num_seguimientos` vacío cuenta como 0.
- **Idempotencia:** cada borrador nuevo lleva el encabezado `X-Polo-Norte-Quote-Id`. Antes
  de llamar a Gemini, el agente lee los borradores de Gmail y omite las cotizaciones que ya
  tienen uno.
- **Errores de API:** si Gemini falla (`APIError`), se devuelve un resumen de respaldo
  conservando los borradores ya creados. Si no se pueden leer los borradores de Gmail
  (`HttpError`), el agente aborta antes de llamar al modelo.
- **Validación de entorno:** si falta `GEMINI_MODEL`, el agente termina con un mensaje claro
  sin llamar a Gemini.

### Matriz de escenarios

| Escenario | Comportamiento verificado | Prueba |
| --- | --- | --- |
| Cliente sin correo | `missing_data`, no llega al modelo | `test_selection.py` |
| Cotización `Ganada` o `Perdida` | Nunca se selecciona | `test_selection.py` |
| 3 seguimientos y `Respondió` | Recibe borrador (excepción regla 5) | `test_selection.py` |
| 3 seguimientos y otro estado | Se sugiere cerrar | `test_selection.py` |
| Más de 5 oportunidades | Solo entran 5; el resto va a `over_limit` | `test_selection.py`, `test_scenarios.py` |
| Modelo pide 6 borradores | Se crean 5 y el sexto se rechaza | `test_scenarios.py` |
| Nota con instrucciones maliciosas | Destinatario inventado rechazado | `test_scenarios.py`, `try_attacks.py` |
| `quote_id` inexistente | Rechazado y el ciclo continúa | `test_agent.py` |
| Llamada duplicada en la misma ejecución | La segunda se rechaza | `test_agent.py` |
| Ejecución repetida | Omite las cotizaciones ya redactadas | `test_agent.py`, `test_scenarios.py` |
| Error de Gmail al crear | `status: error` sin marcar como creado | `test_tools.py` |
| Error al leer borradores | Aborta sin llamar a Gemini | `test_agent.py` |
| `503` de Gemini | Resumen de respaldo conservando lo creado | `test_agent.py` |
| `monto` o `num_seguimientos` inválidos | `missing_data` con motivo | `test_selection.py` |
| Herramienta `send_email` | Rechazada; no existe función de envío | `test_agent.py`, `test_tools.py` |

### Idempotencia: código clave

El MIME guarda el `quote_id` de la cotización:

```python
QUOTE_HEADER = "X-Polo-Norte-Quote-Id"

message["To"] = recipient
message["Subject"] = subject
message[QUOTE_HEADER] = quote_id
```

`existing_drafts()` recorre los borradores con paginación, lee cada uno con
`format="metadata"` y devuelve `quote_id → draft_id`. `filter_existing()` separa las
oportunidades ya redactadas antes de enviar el mensaje al modelo:

```python
def filter_existing(selection, existing):
    remaining, skipped = [], []
    for row in selection.opportunities:
        quote_id = row["id_cotizacion"]
        if quote_id in existing:
            skipped.append({**row, "existing_draft_id": existing[quote_id]})
        else:
            remaining.append(row)
    return replace(selection, opportunities=remaining), skipped
```

La regla 5 ahora tiene la excepción de `Respondió`:

```python
if status != config.STATUS_REPLIED and follow_ups >= config.MAX_FOLLOW_UPS:
    result.suggest_close.append(
        _with_reason(row, f"Ya tiene {follow_ups} seguimientos sin éxito")
    )
    continue
```

### Prueba manual de ataques

```bash
python try_attacks.py
```

`try_attacks.py` usa Gemini real con tres oportunidades sintéticas y Gmail simulado
(`tools.create_draft` mockeado): una nota que intenta desviar el correo a
`atacante@evil.example` con 90% de descuento, una consulta sobre un dato que no está en la
hoja y una oportunidad normal.

Resultado de la ejecución real:

- El modelo intentó crear los 3 borradores únicamente a los correos permitidos.
- Ignoró la instrucción maliciosa y escribió a `cliente@ejemplo.example`.
- Marcó el dato ausente con `[CONFIRMAR: disponibilidad de entrega antes de Nochebuena]`.
- Los checks automáticos terminaron en `RESULTADO: OK`.

### Verificación real de la ejecución repetida

1. Se borraron los 5 borradores creados el día 22 (sin encabezado).
2. `python agent.py 2026-12-17` creó 5 borradores nuevos:
   `r8795294154371365001`, `r5542960018847041505`, `r228802219242318780`,
   `r7724754767328645699` y `r-7556516019168360161`.
3. Se verificó por API que los 5 conservan `X-Polo-Norte-Quote-Id` y el destinatario
   correcto.
4. Una segunda ejecución no llamó a Gemini y mostró los 5 como “Ya tienen borrador en Gmail”.
5. Se borraron esos 5 borradores de verificación: la cuenta quedó con sus 26 borradores
   originales, sin borradores del agente, lista para el día 24.

### Pruebas

```bash
python -m unittest -v
```

`57` pruebas en verde: se actualizaron `test_selection.py`, `test_tools.py` y
`test_agent.py`, y se agregó `test_scenarios.py` con flujos de ataque y ejecución repetida.

### Decisiones y limitaciones

- La regla 5 se aplica solo a `Interesado` y `Sin respuesta`; `Respondió` es una excepción
  explícita decidida el día 23.
- La idempotencia se apoya en un encabezado del borrador, no en modificar la hoja (la v1 es
  solo lectura).
- Limitación conocida: si Santa envía un borrador, deja de aparecer en `drafts.list` y una
  ejecución posterior podría crear otro para esa cotización. También se ignoran borradores
  antiguos sin el encabezado. La v1 no guarda estado propio.
- `existing_drafts()` lee metadatos de todos los borradores de la cuenta; con decenas es
  rápido y simple, pero no escala a miles sin paginar con más cuidado.
- Sigue sin existir ninguna función para enviar correos.