# 📅 Día 19 — Criterios para seleccionar oportunidades

> **Objetivo del día:** convertir las reglas de negocio en código que decida, sin intervención del modelo, qué cotizaciones necesitan seguimiento y en qué orden.
 
Este es el filtro del agente. Antes de gastar una sola llamada al modelo, Python revisa toda la hoja y separa las cotizaciones en cuatro grupos. El modelo solo recibirá las que realmente merecen un correo.
 
**Al terminar el día tendrás:**
 
- [x] `selection.py` con las reglas de negocio implementadas
- [x] `config.py` ampliado con los estados y los días mínimos
- [x] 14 pruebas automáticas que verifican cada regla con los datos de prueba
- [x] Un resumen legible de las oportunidades, ejecutable contra tu hoja real
 
> **Por qué lo decide Python y no el modelo.** Las reglas son exactas (5 días, 3 seguimientos, tope de 5 borradores) y se pueden verificar. Un modelo podría equivocarse o interpretarlas distinto en cada ejecución. El modelo propone; el sistema valida y ejecuta.
 
---
 
### Paso 1. De las reglas al código
 
| Regla | Dónde se implementa |
|---|---|
| 1. `Ganada` y `Perdida` nunca reciben seguimiento | `select_opportunities()`, con `config.CLOSED_STATUSES` |
| 2. `Sin respuesta`: 5 días o más | `needs_follow_up()`, con `config.MIN_DAYS_BY_STATUS` |
| 3. `Interesado`: 3 días o más | `needs_follow_up()`, con `config.MIN_DAYS_BY_STATUS` |
| 4. `Respondió`: prioridad alta, sin esperar días | `needs_follow_up()` y `_priority()` |
| 5. Máximo 3 seguimientos | `select_opportunities()`, grupo `suggest_close` |
| 6. Sin correo, no se inventa nada | `select_opportunities()`, grupo `missing_data` |
| 7. Máximo 5 borradores, priorizados | `_priority()` y el corte por `MAX_DRAFTS_PER_RUN` |
 
#### El orden de prioridad
 
La regla 7 decía "priorizados por monto y antigüedad" sin precisar cuál pesa más. La decisión del proyecto:
 
1. Primero las cotizaciones en estado `Respondió`.
2. Después, **más días sin contacto primero**.
3. En caso de empate, **mayor monto primero**.
 
---
 
### Paso 2. Ampliar `config.py`
 
Se agregan los nombres de los estados y una tabla con los días mínimos por estado. Así, cambiar una regla es cambiar un número en un solo archivo.
 
```python
# Reglas de negocio del agente (valores de ejemplo, ajustables)
 
# Estados que maneja el agente. Los valores deben coincidir exactamente con los de
# la hoja (mayúsculas y acentos incluidos).
STATUS_REPLIED = "Respondió"
STATUS_INTERESTED = "Interesado"
STATUS_NO_REPLY = "Sin respuesta"
CLOSED_STATUSES = {"Ganada", "Perdida"}   # nunca reciben seguimiento
 
# Días mínimos sin contacto para hacer seguimiento, según el estado.
# "Respondió" no aparece aquí: siempre es prioridad, sin importar los días.
NO_REPLY_DAYS = 5
INTERESTED_DAYS = 3
MIN_DAYS_BY_STATUS = {
    STATUS_NO_REPLY: NO_REPLY_DAYS,
    STATUS_INTERESTED: INTERESTED_DAYS,
}
 
MAX_FOLLOW_UPS = 3                        # después, se sugiere cerrar
MAX_DRAFTS_PER_RUN = 5
```
 
---
 
### Paso 3. `selection.py`
 
El archivo completo está en [`selection.py`](./selection.py). Estas son sus piezas principales.
 
#### El resultado: cuatro grupos, no uno
 
La función no devuelve solo "las que van". Devuelve también las que se descartaron y por qué, porque el resumen final para Santa tiene que poder explicar todo.
 
```python
@dataclass
class Selection:
    opportunities: list[dict]    # irán al modelo, en orden de prioridad
    over_limit: list[dict]       # califican, pero no caben en el tope
    suggest_close: list[dict]    # alcanzaron el máximo de seguimientos
    missing_data: list[dict]     # falta información para actuar
```
 
#### ¿Toca dar seguimiento? (reglas 2, 3 y 4)
 
```python
def needs_follow_up(status: str, days: int) -> bool:
    if status == config.STATUS_REPLIED:
        return True                      # el pendiente es de Santa, sin esperar días
    minimum = config.MIN_DAYS_BY_STATUS.get(status)
    return minimum is not None and days >= minimum
```
 
#### El orden (regla 7)
 
```python
def _priority(row: dict) -> tuple:
    return (
        row["estado"].strip() != config.STATUS_REPLIED,   # False va antes que True
        -row["days_since_contact"],
        -float(row["monto"]),
        row["id_cotizacion"],                             # desempate estable
    )
```
 
Python ordena las tuplas elemento por elemento: primero `Respondió`, luego más días, luego mayor monto. El signo menos invierte el orden para que lo mayor vaya primero.
 
#### El filtro completo
 
```python
def select_opportunities(quotes: list[dict], today: date | None = None) -> Selection:
    today = today or date.today()
    result = Selection()
    candidates: list[dict] = []
 
    for row in quotes:
        status = str(row["estado"]).strip()
 
        # Regla 1: las cotizaciones cerradas nunca reciben seguimiento
        if status in config.CLOSED_STATUSES:
            continue
 
        # Un estado que no conocemos es un problema de datos: se reporta, no se adivina
        if status != config.STATUS_REPLIED and status not in config.MIN_DAYS_BY_STATUS:
            result.missing_data.append(_with_reason(row, f"Estado desconocido: '{status}'"))
            continue
 
        try:
            days = days_since_contact(row, today)
        except (ValueError, KeyError):
            result.missing_data.append(
                _with_reason(row, "La fecha del último contacto está vacía o no es válida")
            )
            continue
 
        # Reglas 2, 3 y 4: ¿ya toca dar seguimiento?
        if not needs_follow_up(status, days):
            continue
 
        # Regla 5: demasiados seguimientos, se sugiere cerrar en lugar de insistir
        if int(row["num_seguimientos"] or 0) >= config.MAX_FOLLOW_UPS:
            result.suggest_close.append(
                _with_reason(row, f"Ya tiene {row['num_seguimientos']} seguimientos sin éxito")
            )
            continue
 
        # Regla 6: sin correo no hay a quién escribir, y no se inventa
        if not str(row["email"]).strip():
            result.missing_data.append(_with_reason(row, "Falta el correo del contacto"))
            continue
 
        candidates.append(
            {**row, "days_since_contact": days, "reason": _selection_reason(status, days)}
        )
 
    # Regla 7: se ordena por prioridad y solo caben N borradores por ejecución
    candidates.sort(key=_priority)
    limit = config.MAX_DRAFTS_PER_RUN
    result.opportunities = candidates[:limit]
    result.over_limit = candidates[limit:]
    return result
```
 
Cada oportunidad sale con dos campos nuevos: `days_since_contact` y `reason`. El día 20 se los entregaremos al modelo para que explique por qué eligió a cada cliente. Los encabezados de la hoja se mantienen en español porque son datos; los campos que agrega el código van en inglés.
 
---
 
### Paso 4. Pruebas automáticas
 
Las pruebas viven en [`test_selection.py`](./test_selection.py) y usan `unittest`, que viene con Python: **no hay que instalar nada**.
 
```bash
python -m unittest -v
```
 
**Resultado esperado:**
 
```
Ran 14 tests in 0.009s
 
OK
```
 
| Qué verifican | Con qué datos |
|---|---|
| El orden exacto de las 5 oportunidades | El CSV completo |
| Que el tope de 5 se respete y el resto quede en `over_limit` | COT-012 y COT-013 |
| Que `Ganada` y `Perdida` nunca aparezcan | COT-006, COT-007 |
| Que los contactos recientes no se seleccionen | COT-004, COT-005 |
| Que 3 seguimientos sugieran cerrar | COT-008 |
| Que sin correo se reporte | COT-009 |
| Los casos límite: exactamente 5 y 3 días **sí** califican | COT-012, COT-013 |
| Un día antes del límite, esos mismos casos **no** califican | Fecha 16 de diciembre |
| `Respondió` va primero aunque el contacto sea de hoy | Casos construidos |
| Un empate de días se resuelve por monto | Casos construidos |
| Una fecha inválida o un estado desconocido se reportan | Casos construidos |
 
> Las pruebas fijan la fecha en el **17 de diciembre de 2026**, la misma para la que se calcularon los datos. Así dan el mismo resultado hoy, mañana y dentro de un año.
 
---
 
### Paso 5. Ejecutar contra la hoja real
 
```bash
python selection.py 2026-12-17
```
 
El argumento fija la fecha de referencia. Si no lo pasas, usa la fecha de hoy y el resultado cambia con los días, porque los datos de prueba envejecen.
 
**Resultado esperado:**
 
```
Oportunidades para seguimiento (5):
  1. COT-001 · Reyes Magos (Baltasar) · Respondió · 2 días · 14,400
  2. COT-002 · Reyes Magos (Melchor) · Sin respuesta · 12 días · 5,400
  3. COT-010 · Tió de Nadal (Tió) · Sin respuesta · 8 días · 7,800
  4. COT-003 · Reyes Magos (Gaspar) · Interesado · 7 días · 8,200
  5. COT-011 · San Nicolás (Nicolás) · Interesado · 5 días · 9,600
 
Califican, pero no caben en el tope (2):
  - COT-012 · Nisse (Nisse) · Sin respuesta → No ha respondido y lleva 5 días sin contacto
  - COT-013 · El Cascanueces (Cascanueces) · Interesado → Mostró interés y lleva 3 días sin contacto
 
Se sugiere cerrar (1):
  - COT-008 · Olentzero (Olentzero) · Sin respuesta → Ya tiene 3 seguimientos sin éxito
 
No se puede actuar (falta información) (1):
  - COT-009 · Sinterklaas (Sinter) · Interesado → Falta el correo del contacto
```
 
<!-- Captura sugerida: la terminal con este resumen -->
 
Las 13 cotizaciones quedan contabilizadas: 5 oportunidades, 2 sin cupo, 1 por cerrar, 1 sin datos y 4 que no requieren acción (2 cerradas y 2 con contacto reciente).
 
---
 
### Problemas frecuentes
 
| Síntoma | Causa probable | Solución |
|---|---|---|
| `ModuleNotFoundError: No module named 'sheets'` | Ejecutas desde otra carpeta | Corre el comando desde la raíz del proyecto |
| `FileNotFoundError` al correr las pruebas | Falta `cotizaciones_polo_norte.csv` | Debe estar en la misma carpeta que `test_selection.py` |
| El resultado cambia de un día a otro | Ejecutas sin fijar la fecha | Pasa la fecha: `python selection.py 2026-12-17` |
| Una cotización aparece en "falta información" | Estado con otro nombre, o fecha con otro formato | Revisa que el estado sea exacto y la fecha `AAAA-MM-DD` |
| Una prueba falla justo en un caso límite | Cambiaste un número de `config.py` | Es lo esperado: las pruebas dependen de las reglas; actualiza la prueba o revierte el valor |
 
---
 
### Decisiones de diseño
 
- **Python filtra, el modelo redacta.** Ninguna regla de negocio depende de lo que "opine" el modelo.
- **Cuatro grupos de salida.** Lo descartado también es información: Santa debe poder saber por qué una cotización no recibió borrador.
- **Lo desconocido se reporta, no se adivina.** Un estado con otro nombre o una fecha inválida terminan en `missing_data` con su motivo, en lugar de ignorarse en silencio.
- **La fecha es un parámetro.** Permite pruebas reproducibles y demostraciones con datos fijos.
- **Pruebas con la librería estándar.** `unittest` evita agregar dependencias a un proyecto que se está enseñando.
- **Caso límite pendiente de revisar.** La regla 5 se aplica de forma literal, también a `Respondió`: un cliente que respondió pero ya tiene 3 seguimientos previos se marca para cerrar. Si preferimos que quien respondió siempre reciba contestación, es un cambio de una línea y lo decidiremos en las pruebas del día 23.
 
---
 
### Estructura del proyecto al final del día 19
 
```
agente-polo-norte/
├── README.md
├── docs
    ├── day-18.md    # documentacion
├── config.py                       # reglas de negocio (nuevo)
├── auth.py                         # autenticación con Google
├── sheets.py                       # lectura de la hoja
├── selection.py                    # criterios de selección (nuevo)
├── test_selection.py               # pruebas (nuevo)
├── dummy-data              
    ├── cotizaciones_polo_norte.csv     # datos de prueba
├── requirements.txt
├── .env.example
└── .gitignore
```
 
### Siguiente: Día 20
 
Ya sabemos **a quién** escribir. Ahora definimos **cómo**: el prompt y el comportamiento del modelo que redactará cada borrador.