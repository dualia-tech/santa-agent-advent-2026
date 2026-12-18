from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Hoy solo necesitamos permiso de lectura del Google Sheet.
SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
TOKEN = Path("token.json")
CREDENTIALS = Path("credentials.json")

#Obtener las credenciales para poder leer el Google Sheet
def get_credentials() -> Credentials:
    creds = None
    if TOKEN.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN.write_text(creds.to_json())
    return creds