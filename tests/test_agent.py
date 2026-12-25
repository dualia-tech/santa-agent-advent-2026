"""Pruebas del ciclo completo del agente (día 22).

No llaman a Gemini ni a Gmail: usan un cliente falso y mockean la creación del
borrador. Ejecutar:  python -m unittest -v
"""
import contextlib
import io
import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent
from google.genai import errors, types
from googleapiclient.errors import HttpError
from utils.selection import Selection


def opportunity(**changes) -> dict:
    base = {
        "id_cotizacion": "COT-001",
        "cliente": "Reyes Magos",
        "contacto": "Baltasar",
        "email": "baltasar@reyesmagos.example",
        "regalo_cotizado": "12 trineos pequeños",
        "monto": 14400,
        "estado": "Respondió",
        "fecha_envio": "2026-12-08",
        "fecha_ultimo_contacto": "2026-12-15",
        "num_seguimientos": 0,
        "notas": "Preguntó por el plazo de entrega.",
        "days_since_contact": 2,
        "reason": "El cliente respondió hace 2 días",
    }
    return {**base, **changes}


def make_selection(*rows: dict) -> Selection:
    return Selection(opportunities=list(rows))


def valid_args(**changes) -> dict:
    base = {
        "quote_id": "COT-001",
        "recipient": "baltasar@reyesmagos.example",
        "subject": "Seguimiento de su cotización",
        "body": "Estimado Baltasar:\n\nQuedo atento.\n\nSanta Claus",
        "reason": "El cliente respondió",
    }
    return {**base, **changes}


class FakeResponse:
    """Imita lo mínimo que run_agent() usa de una respuesta de Gemini."""

    def __init__(self, *, text: str | None = None, function_calls=None):
        self.text = text
        self.function_calls = function_calls
        content = types.Content(
            role="model",
            parts=[types.Part(function_call=call) for call in (function_calls or [])],
        )
        self.candidates = [SimpleNamespace(content=content)]


class FakeModels:
    def __init__(self, responses: list[FakeResponse]):
        self.responses = list(responses)
        self.requests: list[dict] = []

    def generate_content(self, *, model, contents, config):
        self.requests.append({"model": model, "contents": contents, "config": config})
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class FakeClient:
    def __init__(self, responses: list[FakeResponse]):
        self.models = FakeModels(responses)


class RunAgentTests(unittest.TestCase):
    def test_runs_the_tool_and_returns_the_model_summary(self):
        call = types.FunctionCall(name="create_draft", args=valid_args(), id="call-1")
        client = FakeClient([
            FakeResponse(function_calls=[call]),
            FakeResponse(text="Listo, un borrador preparado."),
        ])
        selection = make_selection(opportunity())

        with patch("utils.tools.create_draft", return_value="draft-1"):
            with contextlib.redirect_stdout(io.StringIO()):
                summary, created = agent.run_agent(selection, client, "modelo-de-prueba")

        self.assertEqual(summary, "Listo, un borrador preparado.")
        self.assertEqual(created, {"COT-001": "draft-1"})
        self.assertEqual(len(client.models.requests), 2)

        # La segunda petición lleva la respuesta de función con el mismo id
        second_contents = client.models.requests[1]["contents"]
        self.assertEqual(second_contents[1].role, "model")
        response_part = second_contents[2].parts[0]
        self.assertEqual(response_part.function_response.name, "create_draft")
        self.assertEqual(response_part.function_response.id, "call-1")
        self.assertEqual(response_part.function_response.response["status"], "ok")

    def test_unknown_tool_is_rejected_and_the_cycle_continues(self):
        call = types.FunctionCall(name="send_email", args={}, id="call-2")
        client = FakeClient([
            FakeResponse(function_calls=[call]),
            FakeResponse(text="Resumen final."),
        ])

        with patch("utils.tools.create_draft") as mock_create:
            with contextlib.redirect_stdout(io.StringIO()):
                summary, created = agent.run_agent(
                    make_selection(opportunity()), client, "modelo-de-prueba"
                )

        self.assertEqual(summary, "Resumen final.")
        self.assertEqual(created, {})
        mock_create.assert_not_called()
        response_part = client.models.requests[1]["contents"][2].parts[0]
        self.assertEqual(response_part.function_response.response["status"], "rejected")

    def test_max_turns_is_respected(self):
        call = types.FunctionCall(name="send_email", args={}, id="call-x")
        client = FakeClient(
            [FakeResponse(function_calls=[call]) for _ in range(agent.MAX_TURNS)]
        )

        with contextlib.redirect_stdout(io.StringIO()):
            summary, created = agent.run_agent(
                make_selection(opportunity()), client, "modelo-de-prueba"
            )

        self.assertEqual(len(client.models.requests), agent.MAX_TURNS)
        self.assertIn("máximo de turnos", summary)
        self.assertEqual(created, {})

    def test_invalid_quote_is_rejected_and_the_cycle_continues(self):
        call = types.FunctionCall(
            name="create_draft",
            args=valid_args(quote_id="COT-999"),
            id="call-3",
        )
        client = FakeClient([
            FakeResponse(function_calls=[call]),
            FakeResponse(text="No pude crear ese borrador."),
        ])

        with patch("utils.tools.create_draft") as mock_create:
            with contextlib.redirect_stdout(io.StringIO()):
                summary, created = agent.run_agent(
                    make_selection(opportunity()), client, "modelo-de-prueba"
                )

        self.assertEqual(summary, "No pude crear ese borrador.")
        self.assertEqual(created, {})
        mock_create.assert_not_called()
        response_part = client.models.requests[1]["contents"][2].parts[0]
        self.assertEqual(response_part.function_response.response["status"], "rejected")
        self.assertIn("COT-999", response_part.function_response.response["error"])

    def test_duplicate_call_for_the_same_quote_is_rejected(self):
        calls = [
            types.FunctionCall(name="create_draft", args=valid_args(), id="call-1"),
            types.FunctionCall(name="create_draft", args=valid_args(), id="call-2"),
        ]
        client = FakeClient([
            FakeResponse(function_calls=calls),
            FakeResponse(text="Resumen final."),
        ])

        with patch("utils.tools.create_draft", return_value="draft-1") as mock_create:
            with contextlib.redirect_stdout(io.StringIO()):
                _, created = agent.run_agent(
                    make_selection(opportunity()), client, "modelo-de-prueba"
                )

        self.assertEqual(created, {"COT-001": "draft-1"})
        mock_create.assert_called_once()
        parts = client.models.requests[1]["contents"][2].parts
        self.assertEqual(parts[0].function_response.response["status"], "ok")
        self.assertEqual(parts[1].function_response.response["status"], "rejected")

    def test_api_error_returns_a_fallback_and_keeps_created_drafts(self):
        call = types.FunctionCall(name="create_draft", args=valid_args(), id="call-1")
        failure = errors.ServerError(
            503,
            {"error": {"message": "demand", "code": 503, "status": "UNAVAILABLE"}},
        )
        client = FakeClient([FakeResponse(function_calls=[call]), failure])

        with patch("utils.tools.create_draft", return_value="draft-1"):
            with contextlib.redirect_stdout(io.StringIO()):
                summary, created = agent.run_agent(
                    make_selection(opportunity()), client, "modelo-de-prueba"
                )

        self.assertIn("Gemini no respondió", summary)
        self.assertEqual(created, {"COT-001": "draft-1"})


class FilterExistingTests(unittest.TestCase):
    def test_skips_quotes_that_already_have_an_agent_draft(self):
        selection = make_selection(
            opportunity(id_cotizacion="COT-001"),
            opportunity(id_cotizacion="COT-002", email="otro@ejemplo.example"),
        )

        remaining, skipped = agent.filter_existing(selection, {"COT-001": "draft-1"})

        self.assertEqual(
            [row["id_cotizacion"] for row in remaining.opportunities], ["COT-002"]
        )
        self.assertEqual(len(skipped), 1)
        self.assertEqual(skipped[0]["id_cotizacion"], "COT-001")
        self.assertEqual(skipped[0]["existing_draft_id"], "draft-1")


class MainTests(unittest.TestCase):
    def setUp(self):
        self.argv = patch.object(agent.sys, "argv", ["agent.py", "2026-12-17"]).start()
        self.quotes = patch("agent.read_quotes", return_value=[opportunity()]).start()
        self.addCleanup(patch.stopall)

    def test_aborts_if_existing_drafts_cannot_be_read(self):
        failure = HttpError(
            SimpleNamespace(status=500, reason="Server Error"), b"boom"
        )
        with patch("agent.existing_drafts", side_effect=failure):
            with patch("agent.genai.Client") as mock_client:
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    agent.main()

        mock_client.assert_not_called()
        self.assertIn("No se pudieron revisar", output.getvalue())

    def test_missing_model_does_not_call_gemini(self):
        with patch("agent.existing_drafts", return_value={}):
            with patch.dict(os.environ, {"GEMINI_MODEL": ""}):
                with patch("agent.genai.Client") as mock_client:
                    with contextlib.redirect_stdout(io.StringIO()) as output:
                        agent.main()

        mock_client.assert_not_called()
        self.assertIn("Falta GEMINI_MODEL", output.getvalue())

    def test_existing_draft_skips_the_model(self):
        with patch("agent.existing_drafts", return_value={"COT-001": "draft-1"}):
            with patch("agent.genai.Client") as mock_client:
                with contextlib.redirect_stdout(io.StringIO()) as output:
                    agent.main()

        mock_client.assert_not_called()
        self.assertIn("Ya tienen borrador en Gmail", output.getvalue())
        self.assertIn("No hay oportunidades nuevas", output.getvalue())


if __name__ == "__main__":
    unittest.main()
