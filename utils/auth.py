from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# Leemos el Google Sheet y creamos borradores en Gmail (nunca enviamos correos).
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]
PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOKEN = PROJECT_ROOT / "token.json"
CREDENTIALS = PROJECT_ROOT / "credentials.json"

# Obtener las credenciales para leer el Google Sheet y crear borradores en Gmail
def get_credentials() -> Credentials:
    creds = None
    if TOKEN.exists():
        # Sin pasar SCOPES aquí: así se leen los alcances guardados en el token.
        creds = Credentials.from_authorized_user_file(str(TOKEN))
        # Un token antiguo (solo Sheets) no sirve para Gmail: hay que reautorizar.
        if not creds.has_scopes(SCOPES):
            creds = None
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN.write_text(creds.to_json())
    return creds


if __name__ == "__main__":
    get_credentials()
    print("Autorización lista. Alcances:")
    for scope in SCOPES:
        print(f"  - {scope}")