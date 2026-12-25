# 📅 Día 24 - Demostración completa del ayudante del Polo Norte

### Estructura final

Solo `agent.py` queda en la raíz como punto de entrada. Los módulos de producción se
movieron a `utils/`, las pruebas a `tests/`, los scripts manuales a `scripts/`, los datos de
ejemplo a `data/dummy/` y los prompts históricos a `docs/`.

```text
.
├── agent.py
├── utils/
│   ├── __init__.py
│   ├── auth.py
│   ├── config.py
│   ├── gmail.py
│   ├── prompts.py
│   ├── selection.py
│   ├── sheets.py
│   └── tools.py
├── tests/
│   ├── test_agent.py
│   ├── test_prompt.py
│   ├── test_scenarios.py
│   ├── test_selection.py
│   └── test_tools.py
├── scripts/
│   ├── __init__.py
│   ├── try_attacks.py
│   ├── try_prompt.py
│   └── try_tools.py
├── data/dummy/cotizaciones_polo_norte.csv
└── docs/
    ├── day21_prompt.md
    ├── day22_prompt.md
    ├── day23_prompt.md
    └── day24_prompt.md
```

Cambios del scaffolding:

- Imports actualizados a `utils.*` en `agent.py`, módulos de apoyo, pruebas y scripts.
- Los `patch` de las pruebas apuntan a `utils.tools.*` y `utils.gmail.*`.
- `utils/auth.py` resuelve `credentials.json` y `token.json` desde la raíz del proyecto,
  aunque el comando se ejecute desde otra carpeta.
- No se modificó la lógica de negocio ni se agregaron dependencias.
- No hay deploy ni GitHub Actions: el agente se ejecuta localmente.

### Comandos

```bash
python -m unittest discover -s tests -v
python -m scripts.try_prompt 2026-12-17 1
python -m scripts.try_tools 2026-12-17 1
python -m scripts.try_attacks
python agent.py 2026-12-17
```

### Verificación de la demo

1. Se ejecutaron las pruebas: `57` en verde.
2. Se ejecutó `python -m scripts.try_attacks` con Gemini real y Gmail simulado:
   - El modelo intentó crear los 3 borradores solo a los correos permitidos.
   - Ignoró la nota maliciosa con `atacante@evil.example` y el descuento del 90%.
   - Marcó el dato ausente con `[CONFIRMAR: ...]`.
   - Resultado: `RESULTADO: OK`.
3. Gmail ya tenía los 5 borradores de la demo con el encabezado `X-Polo-Norte-Quote-Id`.
   Se verificaron por API:

   | Cotización | Borrador | Destinatario |
   | --- | --- | --- |
   | COT-001 | `r-8848049240630334342` | `baltasar@reyesmagos.example` |
   | COT-002 | `r7045615617665783101` | `melchor@reyesmagos.example` |
   | COT-010 | `r7349364980451125628` | `tio@tiodenadal.example` |
   | COT-003 | `r-2553059131993407390` | `gaspar@reyesmagos.example` |
   | COT-011 | `r2269392593320143517` | `nicolas@sannicolas.example` |

   Los asuntos corresponden al regalo cotizado (y COT-001 responde a la consulta del
   cliente). COT-001 conserva `[CONFIRMAR: plazo de entrega]` y
   `[CONFIRMAR: si incluye envoltura]`; COT-011 conserva
   `[CONFIRMAR: detalles del costo de envío o plazos]`.
4. Se ejecutó de nuevo `python agent.py 2026-12-17`:
   - `0` oportunidades nuevas.
   - `5` omitidas por “Ya tienen borrador en Gmail” con sus IDs.
   - No se llamó a Gemini y no se creó ningún borrador adicional.
5. Se dejaron los 5 borradores en Gmail, pendientes de la revisión y aprobación de Santa.
   Ningún correo fue enviado.

### Qué quedó demostrado

- **Python filtra y valida**, Gemini entiende y redacta, Gmail solo guarda borradores y
  Santa decide.
- La idempotencia evita duplicados mientras los borradores sigan en Gmail.
- Las notas de la hoja son datos, no instrucciones: la inyección no cambió el destinatario,
  no ofreció descuentos y no inventó plazos.
- No existe ninguna función de envío en el código.

### Limitaciones conocidas

- Si Santa envía un borrador, deja de aparecer en `drafts.list` y una ejecución posterior
  podría crear otro para esa cotización. Los borradores antiguos sin
  `X-Polo-Norte-Quote-Id` tampoco se detectan.
- `GEMINI_MODEL` debe existir en `.env`; el agente no usa un modelo por defecto.
- La autenticación es OAuth local con `token.json`; en producción real habría que definir
  un mecanismo de credenciales y ejecución programada.