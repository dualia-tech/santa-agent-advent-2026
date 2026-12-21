"""Pruebas de la herramienta create_draft.

No llaman a Gemini ni a Gmail: la creación del borrador se mockea.
Ejecutar:  python -m unittest -v
"""
import base64
import unittest
from unittest.mock import patch

import gmail
import tools
from google.genai import types
from selection import Selection


def make_selection(*rows: dict) -> Selection:
    return Selection(opportunities=list(rows))


def opportunity(**changes) -> dict:
    base = {
        "id_cotizacion": "COT-001",
        "cliente": "Melchor",
        "contacto": "Melchor",
        "email": "melchor@ejemplo.example",
        "estado": "Respondió",
        "monto": 1000,
        "days_since_contact": 1,
        "reason": "El cliente respondió y espera noticias",
    }
    return {**base, **changes}


def valid_args(**changes) -> dict:
    base = {
        "quote_id": "COT-001",
        "recipient": "melchor@ejemplo.example",
        "subject": "Seguimiento de su cotización",
        "body": "Estimado Melchor:\n\nQuedo atento a sus comentarios.\n\nSanta Claus",
        "reason": "El cliente respondió y espera noticias",
    }
    return {**base, **changes}


class ToolDeclarationTests(unittest.TestCase):
    def test_declaration_matches_the_prompt_parameters(self):
        declaration = tools.CREATE_DRAFT_TOOL.function_declarations[0]
        self.assertEqual(declaration.name, "create_draft")
        self.assertEqual(
            set(declaration.parameters.properties),
            {"quote_id", "recipient", "subject", "body", "reason"},
        )
        self.assertEqual(set(declaration.parameters.required), set(tools.REQUIRED_FIELDS))


class BuildMessageTests(unittest.TestCase):
    def test_message_has_recipient_subject_and_body(self):
        message = gmail.build_message("melchor@ejemplo.example", "Asunto", "Cuerpo")
        raw = base64.urlsafe_b64decode(message["raw"]).decode("utf-8")
        self.assertIn("To: melchor@ejemplo.example", raw)
        self.assertIn("Subject: Asunto", raw)
        self.assertIn("Cuerpo", raw)

    def test_gmail_module_has_no_send_function(self):
        for name in dir(gmail):
            self.assertNotIn("send", name.lower())


class ExecuteCreateDraftTests(unittest.TestCase):
    def setUp(self):
        self.mock_create = patch("tools.create_draft", return_value="draft-1").start()
        self.addCleanup(patch.stopall)
        self.selection = make_selection(opportunity())
        self.created: dict[str, str] = {}

    def test_valid_call_creates_the_draft(self):
        result = tools.execute_create_draft(valid_args(), self.selection, self.created)
        self.assertEqual(result, {"status": "ok", "quote_id": "COT-001", "draft_id": "draft-1"})
        self.assertEqual(self.created, {"COT-001": "draft-1"})
        self.mock_create.assert_called_once_with(
            recipient="melchor@ejemplo.example",
            subject="Seguimiento de su cotización",
            body=valid_args()["body"],
        )

    def test_recipient_is_compared_without_case_or_spaces(self):
        args = valid_args(recipient="  MELCHOR@EJEMPLO.EXAMPLE  ")
        result = tools.execute_create_draft(args, self.selection, self.created)
        self.assertEqual(result["status"], "ok")

    def test_unknown_quote_is_rejected(self):
        result = tools.execute_create_draft(
            valid_args(quote_id="COT-999"), self.selection, self.created
        )
        self.assertEqual(result["status"], "rejected")
        self.assertIn("COT-999", result["error"])
        self.mock_create.assert_not_called()

    def test_recipient_must_match_the_sheet(self):
        result = tools.execute_create_draft(
            valid_args(recipient="otro@ejemplo.example"), self.selection, self.created
        )
        self.assertEqual(result["status"], "rejected")
        self.assertIn("destinatario", result["error"])
        self.mock_create.assert_not_called()

    def test_missing_field_is_rejected(self):
        result = tools.execute_create_draft(
            valid_args(subject="   "), self.selection, self.created
        )
        self.assertEqual(result["status"], "rejected")
        self.assertIn("subject", result["error"])
        self.mock_create.assert_not_called()

    def test_second_draft_for_the_same_quote_is_rejected(self):
        self.created["COT-001"] = "draft-anterior"
        result = tools.execute_create_draft(valid_args(), self.selection, self.created)
        self.assertEqual(result["status"], "rejected")
        self.assertIn("Ya se creó", result["error"])
        self.mock_create.assert_not_called()

    def test_limit_of_drafts_per_run_is_enforced(self):
        self.created.update({f"COT-{i}": f"draft-{i}" for i in range(2, 7)})
        result = tools.execute_create_draft(valid_args(), self.selection, self.created)
        self.assertEqual(result["status"], "rejected")
        self.assertIn("máximo", result["error"])
        self.mock_create.assert_not_called()


class RunToolCallsTests(unittest.TestCase):
    def setUp(self):
        self.selection = make_selection(opportunity())

    def test_valid_call_returns_a_function_response_with_the_same_id(self):
        call = types.FunctionCall(name="create_draft", args=valid_args(), id="call-1")
        with patch("tools.create_draft", return_value="draft-1"):
            executed = tools.run_tool_calls([call], self.selection, {})
        result, part = executed[0]
        self.assertEqual(result["status"], "ok")
        self.assertEqual(part.function_response.name, "create_draft")
        self.assertEqual(part.function_response.id, "call-1")
        self.assertEqual(part.function_response.response, result)

    def test_unknown_tool_is_rejected(self):
        call = types.FunctionCall(name="send_email", args={}, id="call-2")
        executed = tools.run_tool_calls([call], self.selection, {})
        result, part = executed[0]
        self.assertEqual(result["status"], "rejected")
        self.assertIn("send_email", result["error"])
        self.assertEqual(part.function_response.id, "call-2")


if __name__ == "__main__":
    unittest.main()
