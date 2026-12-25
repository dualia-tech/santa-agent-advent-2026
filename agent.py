"""Día 22 y 23: el agente completo.

Lee la hoja, selecciona las oportunidades, pide a Gemini los borradores y los crea
en Gmail. Nunca envía correos: todo queda pendiente de la aprobación de Santa.
En el día 23 se evita duplicar borradores ya creados por el agente.
"""
import os
import sys
from dataclasses import replace
from datetime import date

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from googleapiclient.errors import HttpError

from utils.gmail import existing_drafts
from utils.prompts import SYSTEM_PROMPT, build_user_message
from utils.selection import Selection, print_summary, select_opportunities
from utils.sheets import read_quotes
from utils.tools import CREATE_DRAFT_TOOL, run_tool_calls

load_dotenv()

MAX_TURNS = 5   # tope de seguridad para no quedarnos en un ciclo infinito


def build_config() -> types.GenerateContentConfig:
    """Configuración del modelo: prompt del sistema y herramienta, sin ejecución automática."""
    return types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        tools=[CREATE_DRAFT_TOOL],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    )


def run_agent(
    selection: Selection, client: genai.Client, model: str
) -> tuple[str, dict[str, str]]:
    """Ejecuta el ciclo completo y devuelve el resumen del modelo y los borradores creados."""
    contents = [
        types.Content(role="user", parts=[types.Part(text=build_user_message(selection))])
    ]
    created: dict[str, str] = {}
    config = build_config()

    for turn in range(1, MAX_TURNS + 1):
        try:
            response = client.models.generate_content(
                model=model, contents=contents, config=config
            )
        except errors.APIError as error:
            return f"Gemini no respondió ({error}). Se detuvo la ejecución.", created
        function_calls = response.function_calls or []

        if not function_calls:
            return response.text or "", created

        print(f"\nTurno {turn}: el modelo pidió {len(function_calls)} llamada(s) a herramientas")
        executed = run_tool_calls(function_calls, selection, created)
        for call, (result, _) in zip(function_calls, executed):
            print(f"  - {call.name} · {result}")

        contents.append(response.candidates[0].content)
        contents.append(types.Content(role="user", parts=[part for _, part in executed]))

    return "El agente alcanzó el máximo de turnos sin un resumen final.", created


def report_run(selection: Selection, created: dict[str, str]) -> None:
    """Reporte determinista de la ejecución, además del resumen que escribe el modelo."""
    print(f"\nBorradores creados en esta ejecución ({len(created)}):")
    for quote_id, draft_id in created.items():
        print(f"  - {quote_id} → borrador {draft_id}")
    if not created:
        print("  (ninguno)")

    pending = [row for row in selection.opportunities if row["id_cotizacion"] not in created]
    if pending:
        print(f"\nOportunidades sin borrador ({len(pending)}):")
        for row in pending:
            print(f"  - {row['id_cotizacion']} · {row['cliente']} → {row['reason']}")

    print("\nNingún correo fue enviado: los borradores esperan la aprobación de Santa.")


def filter_existing(
    selection: Selection, existing: dict[str, str]
) -> tuple[Selection, list[dict]]:
    """Separa las oportunidades que ya tienen un borrador del agente en Gmail."""
    remaining = []
    skipped = []
    for row in selection.opportunities:
        quote_id = row["id_cotizacion"]
        if quote_id in existing:
            skipped.append({**row, "existing_draft_id": existing[quote_id]})
        else:
            remaining.append(row)
    return replace(selection, opportunities=remaining), skipped


def main() -> None:
    reference_date = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else None

    selection = select_opportunities(read_quotes(), today=reference_date)
    if not selection.opportunities:
        print_summary(selection)
        print("\nNo hay oportunidades para redactar en esta ejecución.")
        return

    try:
        existing = existing_drafts()
    except HttpError as error:
        print(f"No se pudieron revisar los borradores existentes en Gmail: {error}")
        return

    selection, skipped = filter_existing(selection, existing)
    print_summary(selection)
    if skipped:
        print(f"\nYa tienen borrador en Gmail ({len(skipped)}):")
        for row in skipped:
            print(
                f"  - {row['id_cotizacion']} · {row['cliente']} "
                f"→ borrador {row['existing_draft_id']}"
            )

    if not selection.opportunities:
        print("\nNo hay oportunidades nuevas para redactar en esta ejecución.")
        return

    model = os.environ.get("GEMINI_MODEL")
    if not model:
        print("\nFalta GEMINI_MODEL en el entorno (.env).")
        return

    client = genai.Client()   # lee GEMINI_API_KEY del entorno
    summary, created = run_agent(selection, client, model)
    print("\n" + summary)
    report_run(selection, created)


if __name__ == "__main__":
    main()
