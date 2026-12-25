"""Día 19: criterios para seleccionar las oportunidades que necesitan seguimiento.

Python decide, con reglas deterministas, qué cotizaciones merecen seguimiento.
El modelo solo redacta sobre lo que esta función le entrega.
"""
import sys
from dataclasses import dataclass, field
from datetime import date, datetime

from utils import config


@dataclass
class Selection:
    """Resultado de aplicar las reglas a todas las cotizaciones de la hoja."""

    opportunities: list[dict] = field(default_factory=list)   # irán al modelo, en orden
    over_limit: list[dict] = field(default_factory=list)      # califican, pero no caben en el tope
    suggest_close: list[dict] = field(default_factory=list)   # alcanzaron el máximo de seguimientos
    missing_data: list[dict] = field(default_factory=list)    # falta información para actuar


def _parse_date(text: str) -> date:
    """Convierte 'AAAA-MM-DD' en fecha. Lanza ValueError si no es válida."""
    return datetime.strptime(str(text).strip(), "%Y-%m-%d").date()


def days_since_contact(row: dict, today: date) -> int:
    return (today - _parse_date(row["fecha_ultimo_contacto"])).days


def _parse_follow_ups(row: dict) -> int | None:
    """Convierte num_seguimientos en entero. Vacío cuenta como 0; inválido devuelve None."""
    raw = row.get("num_seguimientos")
    if raw is None or str(raw).strip() == "":
        return 0
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


def _parse_amount(row: dict) -> float | None:
    try:
        return float(row["monto"])
    except (KeyError, TypeError, ValueError):
        return None


def needs_follow_up(status: str, days: int) -> bool:
    """Reglas 2, 3 y 4: ¿ya es momento de dar seguimiento?"""
    if status == config.STATUS_REPLIED:
        return True                      # el pendiente es de Santa, sin esperar días
    minimum = config.MIN_DAYS_BY_STATUS.get(status)
    return minimum is not None and days >= minimum


def _with_reason(row: dict, reason: str) -> dict:
    return {**row, "reason": reason}


def _selection_reason(status: str, days: int) -> str:
    if status == config.STATUS_REPLIED:
        return f"El cliente respondió hace {days} días y está esperando respuesta de Santa"
    if status == config.STATUS_INTERESTED:
        return f"Mostró interés y lleva {days} días sin contacto"
    return f"No ha respondido y lleva {days} días sin contacto"


def _priority(row: dict) -> tuple:
    """Orden: primero 'Respondió'; luego más días sin contacto; luego mayor monto."""
    return (
        row["estado"].strip() != config.STATUS_REPLIED,   # False va antes que True
        -row["days_since_contact"],
        -float(row["monto"]),
        row["id_cotizacion"],                             # desempate estable
    )


def select_opportunities(quotes: list[dict], today: date | None = None) -> Selection:
    """Aplica las reglas de negocio y devuelve las oportunidades en orden de prioridad.

    `today` se puede fijar para que las pruebas sean reproducibles.
    """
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

        # Regla 5: demasiados seguimientos, se sugiere cerrar en lugar de insistir.
        # Respondió queda exento: el cliente ya contestó y merece una respuesta.
        follow_ups = _parse_follow_ups(row)
        if follow_ups is None:
            result.missing_data.append(
                _with_reason(row, "El número de seguimientos no es válido")
            )
            continue
        if status != config.STATUS_REPLIED and follow_ups >= config.MAX_FOLLOW_UPS:
            result.suggest_close.append(
                _with_reason(row, f"Ya tiene {follow_ups} seguimientos sin éxito")
            )
            continue

        # Regla 6: sin correo no hay a quién escribir, y no se inventa
        if not str(row["email"]).strip():
            result.missing_data.append(_with_reason(row, "Falta el correo del contacto"))
            continue

        # Un monto no numérico rompería la priorización: se reporta, no se adivina
        if _parse_amount(row) is None:
            result.missing_data.append(_with_reason(row, "El monto no es válido"))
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


def print_summary(selection: Selection) -> None:
    """Imprime un resumen legible de la selección."""

    def describe(row: dict) -> str:
        return f"{row['id_cotizacion']} · {row['cliente']} ({row['contacto']}) · {row['estado']}"

    print(f"\nOportunidades para seguimiento ({len(selection.opportunities)}):")
    for i, row in enumerate(selection.opportunities, start=1):
        print(f"  {i}. {describe(row)} · {row['days_since_contact']} días · {float(row['monto']):,.0f}")

    sections = [
        ("Califican, pero no caben en el tope", selection.over_limit),
        ("Se sugiere cerrar", selection.suggest_close),
        ("No se puede actuar (falta información)", selection.missing_data),
    ]
    for title, rows in sections:
        if rows:
            print(f"\n{title} ({len(rows)}):")
            for row in rows:
                detail = row.get("reason") or f"{row['days_since_contact']} días sin contacto"
                print(f"  - {describe(row)} → {detail}")


if __name__ == "__main__":
    # Uso: python -m utils.selection            (usa la fecha de hoy)
    #      python -m utils.selection 2026-12-17 (fija la fecha, útil con los datos de prueba)
    from utils.sheets import read_quotes

    reference_date = _parse_date(sys.argv[1]) if len(sys.argv) > 1 else None
    print_summary(select_opportunities(read_quotes(), today=reference_date))