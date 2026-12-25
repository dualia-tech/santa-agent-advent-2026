"""Día 20: prueba manual del prompt contra la Gemini API (todavía sin herramientas).

Uso:  python try_prompt.py 2026-12-17 1
      (fecha de referencia y cuántas oportunidades enviar al modelo; por defecto, 1)
"""
import dataclasses
import os
import sys
from datetime import date

from dotenv import load_dotenv
from google import genai
from google.genai import types

from utils.prompts import SYSTEM_PROMPT, build_user_message
from utils.selection import select_opportunities
from utils.sheets import read_quotes

load_dotenv()

# Hoy el modelo todavía no tiene create_draft (llega el día 21), así que le pedimos
# que escriba los borradores como texto para poder revisarlos.
TEST_MODE_NOTE = (
    "\n\n(Modo de prueba del día 20: todavía no tienes la herramienta create_draft conectada. "
    "En lugar de llamarla, escribe cada borrador como texto con las líneas 'Asunto:' y "
    "'Cuerpo:', y después el resumen para Santa.)"
)


def main() -> None:
    reference_date = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    how_many = int(sys.argv[2]) if len(sys.argv) > 2 else 1

    selection = select_opportunities(read_quotes(), today=reference_date)
    # Para probar barato, solo enviamos las primeras oportunidades
    selection = dataclasses.replace(selection, opportunities=selection.opportunities[:how_many])

    client = genai.Client()   # lee GEMINI_API_KEY del entorno
    response = client.models.generate_content(
        model=os.environ["GEMINI_MODEL"],
        contents=build_user_message(selection) + TEST_MODE_NOTE,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
    )
    print(response.text)


if __name__ == "__main__":
    main()