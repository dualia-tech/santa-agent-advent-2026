# 🎅 Ayudante comercial del Polo Norte

Un agente de IA que ayuda a Santa a dar seguimiento a sus cotizaciones. Se construye paso a paso, un día a la vez, durante el **Calendario de Adviento de IA de [Dualia](https://github.com/)** (días 17 a 24).


> ℹ️ Revisa el [**TikTok de Dualia** ](https://www.tiktok.com/@dualia.tech) para ver como llegamos hasta aquí al día 17 de nuestro calendario de adviento para crear un agente con IA.



## El problema

> Santa quiere vacaciones después de Navidad. Para lograrlo, necesita ayuda.

El taller de Santa recibió muchas solicitudes de regalos de otros seres mágicos, como los Reyes Magos, y les envió cotizaciones. Algunos respondieron, otros están interesados y otros dejaron de contestar. Los elfos están al límite y Santa no puede recordar todas las conversaciones.

## La solución

Un ayudante que **revisa la hoja de cotizaciones, identifica cuáles necesitan seguimiento, analiza el contexto de cada cliente y crea en Gmail un borrador personalizado** para que Santa lo apruebe.

**Qué hace**

- Consulta las cotizaciones registradas en Google Sheets.
- Identifica cuáles necesitan seguimiento.
- Analiza las notas y el contexto de cada cliente.
- Crea un borrador personalizado en Gmail por cada oportunidad.
- Explica qué oportunidades encontró y por qué, y entrega a Santa un resumen.

**Qué no hace**

- No envía correos: solo crea borradores. **Santa conserva el control.**
- No modifica la hoja de cálculo (solo lectura en la v1).
- No cambia precios ni ofrece descuentos.
- No escribe a cotizaciones cerradas.
- No inventa datos que no estén en la hoja.

## Reglas de negocio

1. Las cotizaciones `Ganada` y `Perdida` nunca reciben seguimiento.
2. `Sin respuesta`: seguimiento si pasaron 5 días o más desde el último contacto.
3. `Interesado`: seguimiento si pasaron 3 días o más.
4. `Respondió`: prioridad alta, porque el pendiente es de Santa.
5. Máximo 3 seguimientos por cotización; después, se sugiere cerrarla.
6. Si falta el correo o el contexto, no se inventa nada: se reporta.
7. Máximo 5 borradores por ejecución, priorizados por monto y antigüedad.
8. Nada sale sin la aprobación de Santa.

Los valores numéricos viven en `config.py` y son ajustables.

## Cómo está diseñado

| Quién | Qué hace |
|---|---|
| **Python** | Filtra las oportunidades con reglas deterministas y verificables |
| **El modelo** | Entiende el contexto de cada cliente y redacta el borrador |
| **Santa** | Revisa y envía desde Gmail |

El modelo **propone** y el sistema **valida y ejecuta**.

## Stack

- **Python**
- **Google Gemini API** (modelo y Function Calling)
- **Google Sheets** (fuente de datos)
- **Gmail API** (creación de borradores)

## Estructura y comandos

`agent.py` es el único punto de entrada ejecutable. Los módulos de apoyo viven en `utils/`,
las pruebas en `tests/`, los scripts manuales en `scripts/` y los datos de ejemplo en
`data/dummy/`.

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
├── scripts/
│   ├── __init__.py
│   ├── try_prompt.py
│   ├── try_tools.py
│   └── try_attacks.py
├── data/dummy/cotizaciones_polo_norte.csv
└── docs/
```

Los archivos `utils/__init__.py` y `scripts/__init__.py` están vacíos y se conservan
intencionalmente para marcar ambas carpetas como paquetes Python. Así funcionan imports como
`from utils import config` y ejecuciones como `python -m scripts.try_attacks`. En Python 3.12
no son estrictamente obligatorios (los namespace packages también funcionan), pero se
mantienen por claridad, consistencia y para evitar ambigüedad con otros paquetes llamados
`utils`.

```bash
# Agente
python agent.py 2026-12-17

# Pruebas
python -m unittest discover -s tests -v

# Scripts manuales
python -m scripts.try_prompt 2026-12-17 1
python -m scripts.try_tools 2026-12-17 1
python -m scripts.try_attacks
```

## Progreso

| Día | Entregable | Estado |
|---|---|---|
| 17 | Objetivo, alcance y reglas de negocio | ✅ |
| 18 | Crear Google Sheets y consultar sus registros desde Python | ✅ |
| 19 | Implementar los criterios para seleccionar oportunidades | ✅ |
| 20 | Crear el prompt y definir el comportamiento del modelo | ✅ |
| 21 | Implementar Function Calling y conectar Gmail | ✅ |
| 22 | Integrar el ciclo completo y ejecutar el agente | ✅ |
| 23 | Probar escenarios, errores y decisiones | ✅ |
| 24 | Demostración completa del ayudante del Polo Norte | ✅ |

## Bitácora día a día

Abre cada día para ver los pasos, el código y las decisiones.

<details>
<summary><strong>📅 Día 17 — Objetivo, alcance y esqueleto del proyecto</strong> ✅</summary>
 
> **Objetivo del día:** definir qué hará el agente, qué no hará y bajo qué reglas, y dejar listo el esqueleto del proyecto.
 
Hoy no se llama a ningún servicio. El trabajo es de diseño: el objetivo, el alcance y las reglas de negocio (están arriba, en este mismo README) se convierten en un proyecto Python listo para empezar a construir.
</details>
 

<details>
<summary><strong>📅 Día 18 — Google Sheets como fuente de datos</strong> ✅</summary>

👉 [Ver Día 18](docs/day-18.md)

</details>

<details>
<summary><strong>📅 Día 19 — Criterios para seleccionar oportunidades</strong> ✅</summary>
 
👉 [Ver Día 19](docs/day-19.md)
 
</details>

<details>
<summary><strong>📅 Día 20 — El prompt y el comportamiento del modelo</strong> ✅</summary>

 👉 [Ver Día 20](docs/day-20.md)
 
</details>

<details>
<summary><strong>📅 Día 21 -  Implementar Function Calling y conectar Gmail </strong> ✅</summary>

 👉 [Ver Día 21](docs/day-21.md)
 
</details>

<details>
<summary><strong>📅 Día 22 - Integrar el ciclo completo y ejecutar el agente  </strong> ✅</summary>

 👉 [Ver Día 22](docs/day-22.md)
 
</details>

<details>
<summary><strong>📅 Día 23 - Probar escenarios, errores y decisiones </strong> ✅</summary>

 👉 [Ver Día 23](docs/day-23.md)
 
</details>

<details>
<summary><strong>📅 Día 24 - Demostración completa del ayudante del Polo Norte </strong> ✅</summary>

 👉 [Ver Día 24](docs/day-24.md)
 
</details>

<!--
PLANTILLA PARA LOS SIGUIENTES DÍAS (copia, pega debajo del toggle anterior y completa):

<details>
<summary><strong>📅 Día 19 — Título del día</strong> ✅</summary>

Contenido del día en Markdown. Deja una línea en blanco justo después de </summary>
y otra justo antes de </details>, o GitHub no renderizará el Markdown de adentro.

</details>
-->

## Seguridad

- `.env`, `credentials.json` y `token.json` **nunca** se suben al repositorio.
- El agente no tiene ninguna función de envío de correos: solo crea borradores.
- El contenido de la hoja se trata como **datos, no como instrucciones**.

<!-- ## Contexto para agentes de código

Si trabajas en este repositorio con un agente de código, consulta [`AGENTS.md`](./AGENTS.md): contiene el contexto completo del proyecto, las reglas y las convenciones. -->