"""Día 21: prueba manual de Function Calling con Gemini y Gmail.

Uso:  python try_tools.py 2026-12-17 1
      (fecha de referencia y cuántas oportunidades enviar al modelo; por defecto, 1)

Crea borradores de verdad en la cuenta autenticada. No envía ningún correo.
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
from utils.tools import CREATE_DRAFT_TOOL, run_tool_calls

load_dotenv()

MAX_TURNS = 3   # tope de seguridad para no quedarnos en un ciclo infinito


def main() -> None:
    reference_date = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None
    how_many = int(sys.argv[2]) if len(sys.argv) > 2 else 1

    selection = select_opportunities(read_quotes(), today=reference_date)
    # Para probar barato, solo enviamos las primeras oportunidades
    selection = dataclasses.replace(selection, opportunities=selection.opportunities[:how_many])

    client = genai.Client()   # lee GEMINI_API_KEY del entorno
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[CREATE_DRAFT_TOOL],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )

    contents = [
        types.Content(role="user", parts=[types.Part(text=build_user_message(selection))])
    ]
    created: dict[str, str] = {}

    for turn in range(1, MAX_TURNS + 1):
        response = client.models.generate_content(
            model=os.environ["GEMINI_MODEL"], contents=contents, config=config
        )
        function_calls = response.function_calls or []

        if not function_calls:
            print(response.text)
            print(f"\nBorradores creados en esta ejecución ({len(created)}):")
            for quote_id, draft_id in created.items():
                print(f"  - {quote_id} → borrador {draft_id}")
            return

        print(f"\nTurno {turn}: el modelo pidió {len(function_calls)} llamada(s) a herramientas")
        executed = run_tool_calls(function_calls, selection, created)
        for call, (result, _) in zip(function_calls, executed):
            print(f"  - {call.name} · {result}")

        contents.append(response.candidates[0].content)
        contents.append(
            types.Content(role="user", parts=[part for _, part in executed])
        )

    print("Se alcanzó el máximo de turnos sin una respuesta final del modelo.")


if __name__ == "__main__":
    main()
