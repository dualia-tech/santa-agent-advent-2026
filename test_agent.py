"""Pruebas del ciclo completo del agente

No llaman a Gemini ni a Gmail: usan un cliente falso y mockean la creación del
borrador. Ejecutar:  python -m unittest -v
"""
import contextlib
import io
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import agent
from google.genai import types
from selection import Selection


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
        return self.responses.pop(0)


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

        with patch("tools.create_draft", return_value="draft-1"):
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

        with patch("tools.create_draft") as mock_create:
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


if __name__ == "__main__":
    unittest.main()
