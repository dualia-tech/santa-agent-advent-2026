"""Día 21: conexión con Gmail para crear borradores.

Este módulo NO tiene ninguna función para enviar correos: la garantía de que
nada sale sin la aprobación de Santa está en el código.
"""
import base64
from email.message import EmailMessage

from googleapiclient.discovery import build

from utils.auth import get_credentials

QUOTE_HEADER = "X-Polo-Norte-Quote-Id"


def build_message(recipient: str, subject: str, body: str, quote_id: str) -> dict:
    """Construye el mensaje MIME y lo devuelve codificado en base64url."""
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message[QUOTE_HEADER] = quote_id
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    return {"raw": raw}


def create_draft(recipient: str, subject: str, body: str, quote_id: str) -> str:
    """Crea un borrador en la cuenta autenticada y devuelve su id."""
    service = build("gmail", "v1", credentials=get_credentials())
    draft = (
        service.users()
        .drafts()
        .create(
            userId="me",
            body={"message": build_message(recipient, subject, body, quote_id)},
        )
        .execute()
    )
    return draft["id"]


def existing_drafts() -> dict[str, str]:
    """Devuelve quote_id → draft_id de los borradores creados por el agente.

    Solo lee: recorre todos los borradores y mira el encabezado
    X-Polo-Norte-Quote-Id. Los borradores de otros asuntos se ignoran.
    """
    service = build("gmail", "v1", credentials=get_credentials())
    found: dict[str, str] = {}
    page_token = None

    while True:
        params = {"userId": "me", "maxResults": 100}
        if page_token:
            params["pageToken"] = page_token
        response = service.users().drafts().list(**params).execute()

        for item in response.get("drafts", []):
            draft = (
                service.users()
                .drafts()
                .get(userId="me", id=item["id"], format="metadata")
                .execute()
            )
            headers = draft["message"].get("payload", {}).get("headers", [])
            quote_id = next(
                (
                    header["value"]
                    for header in headers
                    if header["name"].lower() == QUOTE_HEADER.lower()
                ),
                None,
            )
            if quote_id:
                found[quote_id.strip()] = item["id"]

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return found
