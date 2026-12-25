import os
import gspread
from dotenv import load_dotenv
from utils.auth import get_credentials

# Traer las variables de entorno
load_dotenv()


def read_quotes() -> list[dict]:
    """Devuelve cada fila de la hoja como un diccionario."""
    client = gspread.authorize(get_credentials())
    spreadSheet = client.open_by_key(os.environ["SPREADSHEET_ID"]).sheet1
    return spreadSheet.get_all_records()


# Por ahora mostrar las cotizaciones del SpreadSheet
if __name__ == "__main__":
    quotes = read_quotes()
    print(f"Se leyeron {len(quotes)} cotizaciones")
    print(quotes[0])


