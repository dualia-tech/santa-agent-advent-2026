"""Conexión con Gmail para crear borradores.

Este módulo NO tiene ninguna función para enviar correos: la garantía de que
nada sale sin la aprobación de Santa está en el código.
"""
import base64
from email.message import EmailMessage

from googleapiclient.discovery import build

from auth import get_credentials


def build_message(recipient: str, subject: str, body: str) -> dict:
    """Construye el mensaje MIME y lo devuelve codificado en base64url."""
    message = EmailMessage()
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    return {"raw": raw}


def create_draft(recipient: str, subject: str, body: str) -> str:
    """Crea un borrador en la cuenta autenticada y devuelve su id."""
    service = build("gmail", "v1", credentials=get_credentials())
    draft = (
        service.users()
        .drafts()
        .create(userId="me", body={"message": build_message(recipient, subject, body)})
        .execute()
    )
    return draft["id"]
