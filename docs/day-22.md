# Día 22 - Integrar el ciclo completo y ejecutar el agente

### Qué hace

`agent.py` une todo lo construido en los días anteriores: lee la hoja, selecciona las
oportunidades, pide los borradores a Gemini, valida cada llamada y crea los borradores en
Gmail. Al terminar muestra el resumen del modelo y un reporte determinista de lo que pasó.
Ningún correo se envía: todo queda pendiente de la aprobación de Santa.

### Cómo ejecutarlo

```bash
python agent.py 2026-12-17
```

La fecha es opcional y sirve para usar los datos de prueba; sin argumento se usa la fecha de
hoy. El modelo se lee de `GEMINI_MODEL` en `.env`. Si no hay oportunidades para redactar, el
agente termina sin llamar a Gemini.

### Flujo

1. `read_quotes()` y `select_opportunities()` filtran la hoja con las reglas del día 19.
2. `print_summary()` muestra qué oportunidades se van a atender y cuáles quedaron fuera.
3. Gemini recibe el prompt del sistema, las oportunidades y la herramienta `create_draft`.
4. El modelo pide una o más llamadas; Python las valida y crea los borradores en Gmail.
5. Los resultados se devuelven al modelo como respuestas de función.
6. El modelo escribe el resumen para Santa y `report_run()` imprime el reporte local.

### Archivos y código

#### `agent.py`

`build_config()` concentra la configuración del modelo, con la ejecución automática
desactivada para que el ciclo sea explícito:

```python
def build_config() -> types.GenerateContentConfig:
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[CREATE_DRAFT_TOOL],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )
```

`run_agent()` mantiene la conversación: envía el mensaje inicial, ejecuta las llamadas que
pide el modelo, añade la respuesta del modelo y las respuestas de función, y termina cuando
el modelo devuelve texto. El bucle está acotado a `MAX_TURNS = 5`:

```python
def run_agent(selection, client, model) -> tuple[str, dict[str, str]]:
    contents = [
        types.Content(role="user", parts=[types.Part(text=build_user_message(selection))])
    ]
    created: dict[str, str] = {}
    config = build_config()

    for turn in range(1, MAX_TURNS + 1):
        response = client.models.generate_content(
            model=model, contents=contents, config=config
        )
        function_calls = response.function_calls or []
        if not function_calls:
            return response.text or "", created

        executed = run_tool_calls(function_calls, selection, created)
        contents.append(response.candidates[0].content)
        contents.append(types.Content(role="user", parts=[part for _, part in executed]))

    return "El agente alcanzó el máximo de turnos sin un resumen final.", created
```

`report_run()` no depende del modelo: compara las oportunidades con los borradores creados
y muestra las que quedaron sin borrador, además del recordatorio de aprobación humana:

```python
pending = [row for row in selection.opportunities if row["id_cotizacion"] not in created]
```

#### `test_agent.py`

Prueba la orquestación sin red con un cliente Gemini falso (`FakeClient`, `FakeResponse`) y
`tools.create_draft` mockeado. Cubre el ciclo con una llamada válida, el rechazo de una
herramienta desconocida y el tope de turnos.

### Salida real de la ejecución

Las cinco oportunidades seleccionadas para el 17 de diciembre de 2026 se atendieron en un
solo turno:

```text
Oportunidades para seguimiento (5):
  1. COT-001 · Reyes Magos (Baltasar) · Respondió · 2 días · 14,400
  2. COT-002 · Reyes Magos (Melchor) · Sin respuesta · 12 días · 5,400
  ...

Turno 1: el modelo pidió 5 llamada(s) a herramientas
  - create_draft · {'status': 'ok', 'quote_id': 'COT-001', 'draft_id': 'r-2309700378885970506'}
  - create_draft · {'status': 'ok', 'quote_id': 'COT-002', 'draft_id': 'r-6394215702006927475'}
  - create_draft · {'status': 'ok', 'quote_id': 'COT-010', 'draft_id': 'r-3431978032263541376'}
  - create_draft · {'status': 'ok', 'quote_id': 'COT-003', 'draft_id': 'r-2641510724478671593'}
  - create_draft · {'status': 'ok', 'quote_id': 'COT-011', 'draft_id': 'r-5280318460958070902'}
```

Después del segundo turno, el modelo entrega el resumen para Santa con los cinco borradores,
los marcadores `[CONFIRMAR]` de COT-001 y COT-011, las cotizaciones de `<not_drafted>` y la
confirmación de que nada se envió. `report_run()` agrega al final:

```text
Borradores creados en esta ejecución (5):
  - COT-001 → borrador r-2309700378885970506
  ...

Ningún correo fue enviado: los borradores esperan la aprobación de Santa.
```

Se verificó en Gmail que los cinco borradores existen, que cada destinatario coincide con la
hoja y que los asuntos mencionan el regalo cotizado. Si Gemini responde `503 UNAVAILABLE`
por alta demanda, basta reintentar la ejecución.

### Decisiones y limitaciones

- No se agregaron reglas nuevas: el día 22 solo orquesta piezas que ya estaban probadas.
- `prompts.py`, `tools.py` y `gmail.py` no cambiaron; el agente reutiliza `run_tool_calls()`.
- El reporte local es determinista y complementa al resumen del modelo: si el modelo olvida
  mencionar una oportunidad, el reporte la muestra igual.
- Repetir `python agent.py` completo vuelve a crear los cinco borradores (limitación conocida
  de la v1 por ser solo lectura de la hoja); se revisa el día 23.