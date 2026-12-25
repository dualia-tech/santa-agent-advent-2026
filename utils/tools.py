"""Día 21: la herramienta create_draft y sus validaciones.

El modelo propone; este código valida y ejecuta. Ninguna llamada del modelo
se ejecuta sin pasar por las reglas de negocio.
"""
from google.genai import types
from googleapiclient.errors import HttpError

from utils import config
from utils.gmail import create_draft
from utils.selection import Selection

CREATE_DRAFT_TOOL_NAME = "create_draft"
REQUIRED_FIELDS = ("quote_id", "recipient", "subject", "body", "reason")

CREATE_DRAFT_DECLARATION = types.FunctionDeclaration(
    name=CREATE_DRAFT_TOOL_NAME,
    description=(
        "Crea un borrador de correo en Gmail para una cotización de <opportunities>. "
        "Úsala una sola vez por cotización. No envía el correo: queda como borrador "
        "para que Santa lo revise y decida si lo envía."
    ),
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "quote_id": types.Schema(
                type=types.Type.STRING,
                description="El quote_id exacto de la oportunidad en <opportunities>.",
            ),
            "recipient": types.Schema(
                type=types.Type.STRING,
                description="El correo del contacto, exactamente el campo email de la oportunidad.",
            ),
            "subject": types.Schema(
                type=types.Type.STRING,
                description="El asunto del correo.",
            ),
            "body": types.Schema(
                type=types.Type.STRING,
                description="El cuerpo del correo, con la firma de Santa.",
            ),
            "reason": types.Schema(
                type=types.Type.STRING,
                description="Por qué se hace este seguimiento, según el campo reason.",
            ),
        },
        required=list(REQUIRED_FIELDS),
    ),
)

CREATE_DRAFT_TOOL = types.Tool(function_declarations=[CREATE_DRAFT_DECLARATION])


def _rejection_reason(args: dict, selection: Selection, created: dict[str, str]) -> str | None:
    """Devuelve el motivo del rechazo, o None si la llamada es válida."""
    for field in REQUIRED_FIELDS:
        if not str(args.get(field) or "").strip():
            return f"Falta el campo '{field}'"

    quote_id = str(args["quote_id"]).strip()
    opportunity = next(
        (row for row in selection.opportunities if row["id_cotizacion"] == quote_id),
        None,
    )
    if opportunity is None:
        return f"La cotización '{quote_id}' no está entre las oportunidades seleccionadas"
    if quote_id in created:
        return f"Ya se creó un borrador para la cotización '{quote_id}' en esta ejecución"
    if len(created) >= config.MAX_DRAFTS_PER_RUN:
        return f"Se alcanzó el máximo de {config.MAX_DRAFTS_PER_RUN} borradores por ejecución"

    expected = str(opportunity["email"]).strip().lower()
    if str(args["recipient"]).strip().lower() != expected:
        return "El destinatario no coincide con el correo registrado en la hoja"
    return None


def execute_create_draft(
    args: dict, selection: Selection, created: dict[str, str]
) -> dict:
    """Valida la llamada y, si es válida, crea el borrador en Gmail.

    `created` guarda quote_id → draft_id y se actualiza solo con éxitos.
    """
    quote_id = str(args.get("quote_id") or "").strip()
    rejection = _rejection_reason(args, selection, created)
    if rejection:
        return {"status": "rejected", "quote_id": quote_id, "error": rejection}

    try:
        draft_id = create_draft(
            recipient=str(args["recipient"]).strip(),
            subject=str(args["subject"]).strip(),
            body=str(args["body"]),
            quote_id=quote_id,
        )
    except HttpError as error:
        return {
            "status": "error",
            "quote_id": quote_id,
            "error": f"Gmail no pudo crear el borrador: {error}",
        }

    created[quote_id] = draft_id
    return {"status": "ok", "quote_id": quote_id, "draft_id": draft_id}


def run_tool_calls(
    function_calls: list[types.FunctionCall],
    selection: Selection,
    created: dict[str, str],
) -> list[tuple[dict, types.Part]]:
    """Ejecuta cada llamada del modelo y devuelve su resultado y su respuesta.

    El resultado se envía de vuelta al modelo como respuesta de función.
    """
    executed = []
    for call in function_calls:
        if call.name == CREATE_DRAFT_TOOL_NAME:
            result = execute_create_draft(dict(call.args or {}), selection, created)
        else:
            result = {
                "status": "rejected",
                "error": f"Herramienta desconocida: '{call.name}'",
            }
        part = types.Part.from_function_response(
            name=call.name, response=result, id=call.id
        )
        executed.append((result, part))
    return executed
