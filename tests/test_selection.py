"""Pruebas de la selección de oportunidades (día 19).

Usan unittest, que viene con Python: no hay que instalar nada.
Ejecutar:  python -m unittest -v
"""
import csv
import unittest
from datetime import date
from pathlib import Path

from utils import config
from utils.selection import select_opportunities

TODAY = date(2026, 12, 17)   # fecha para la que se calcularon los datos de prueba


def load_csv() -> list[dict]:
    """Lee el CSV igual que lo haría gspread: monto y seguimientos como números."""
    path = Path(__file__).resolve().parent.parent / "data" / "dummy" / "cotizaciones_polo_norte.csv"
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        row["monto"] = int(row["monto"])
        row["num_seguimientos"] = int(row["num_seguimientos"])
    return rows


def get_ids(rows: list[dict]) -> list[str]:
    return [row["id_cotizacion"] for row in rows]


def make_row(**changes) -> dict:
    """Una cotización mínima válida, para probar casos concretos."""
    base = {
        "id_cotizacion": "COT-X", "cliente": "Cliente", "contacto": "Contacto",
        "email": "x@ejemplo.example", "regalo_cotizado": "Regalo", "monto": 1000,
        "fecha_envio": "2026-12-01", "estado": "Sin respuesta",
        "fecha_ultimo_contacto": "2026-12-01", "num_seguimientos": 0, "notas": "",
    }
    return {**base, **changes}


class CsvDataTests(unittest.TestCase):
    def setUp(self):
        self.result = select_opportunities(load_csv(), today=TODAY)

    def test_opportunities_follow_priority_order(self):
        # Respondió primero; luego más días sin contacto; en empate (5 días), mayor monto
        expected = ["COT-001", "COT-002", "COT-010", "COT-003", "COT-011"]
        self.assertEqual(get_ids(self.result.opportunities), expected)

    def test_limit_is_respected_and_the_rest_goes_over_limit(self):
        self.assertEqual(len(self.result.opportunities), config.MAX_DRAFTS_PER_RUN)
        self.assertEqual(get_ids(self.result.over_limit), ["COT-012", "COT-013"])

    def test_closed_quotes_never_appear(self):
        everything = (self.result.opportunities + self.result.over_limit
                      + self.result.suggest_close + self.result.missing_data)
        self.assertNotIn("COT-006", get_ids(everything))   # Ganada
        self.assertNotIn("COT-007", get_ids(everything))   # Perdida

    def test_recent_contacts_are_not_selected(self):
        everything = (self.result.opportunities + self.result.over_limit
                      + self.result.suggest_close + self.result.missing_data)
        self.assertNotIn("COT-004", get_ids(everything))   # Interesado, 2 días
        self.assertNotIn("COT-005", get_ids(everything))   # Sin respuesta, 3 días

    def test_three_follow_ups_suggest_closing(self):
        self.assertEqual(get_ids(self.result.suggest_close), ["COT-008"])

    def test_missing_email_is_reported_not_invented(self):
        self.assertEqual(get_ids(self.result.missing_data), ["COT-009"])
        self.assertEqual(self.result.missing_data[0]["reason"], "Falta el correo del contacto")

    def test_exact_boundary_cases_do_qualify(self):
        qualifying = get_ids(self.result.opportunities + self.result.over_limit)
        self.assertIn("COT-012", qualifying)   # Sin respuesta, exactamente 5 días
        self.assertIn("COT-013", qualifying)   # Interesado, exactamente 3 días

    def test_one_day_before_the_boundary_they_do_not_qualify(self):
        yesterday = select_opportunities(load_csv(), today=date(2026, 12, 16))
        qualifying = get_ids(yesterday.opportunities + yesterday.over_limit)
        self.assertNotIn("COT-012", qualifying)   # 4 días
        self.assertNotIn("COT-013", qualifying)   # 2 días

    def test_each_opportunity_carries_days_and_reason_for_the_model(self):
        for opportunity in self.result.opportunities:
            self.assertIn("days_since_contact", opportunity)
            self.assertTrue(opportunity["reason"])


class SpecificCaseTests(unittest.TestCase):
    def test_replied_goes_first_even_if_contact_was_today(self):
        rows = [
            make_row(id_cotizacion="COT-A", estado="Sin respuesta", fecha_ultimo_contacto="2026-11-01"),
            make_row(id_cotizacion="COT-B", estado="Respondió", fecha_ultimo_contacto="2026-12-17"),
        ]
        result = select_opportunities(rows, today=TODAY)
        self.assertEqual(get_ids(result.opportunities), ["COT-B", "COT-A"])

    def test_tie_on_days_is_resolved_by_amount(self):
        rows = [
            make_row(id_cotizacion="COT-A", monto=100, fecha_ultimo_contacto="2026-12-01"),
            make_row(id_cotizacion="COT-B", monto=900, fecha_ultimo_contacto="2026-12-01"),
        ]
        result = select_opportunities(rows, today=TODAY)
        self.assertEqual(get_ids(result.opportunities), ["COT-B", "COT-A"])

    def test_invalid_date_is_reported(self):
        result = select_opportunities([make_row(fecha_ultimo_contacto="15/12/2026")], today=TODAY)
        self.assertEqual(len(result.missing_data), 1)
        self.assertEqual(result.opportunities, [])

    def test_unknown_status_is_reported(self):
        result = select_opportunities([make_row(estado="Pendiente")], today=TODAY)
        self.assertEqual(len(result.missing_data), 1)
        self.assertIn("Pendiente", result.missing_data[0]["reason"])

    def test_replied_with_three_follow_ups_still_gets_a_draft(self):
        # Decisión del día 23: Respondió queda exento de la regla 5
        result = select_opportunities(
            [make_row(estado="Respondió", num_seguimientos=3)], today=TODAY
        )
        self.assertEqual(len(result.opportunities), 1)
        self.assertEqual(result.suggest_close, [])

    def test_rule_5_suggests_closing_for_other_statuses_with_three_follow_ups(self):
        for status in ("Interesado", "Sin respuesta"):
            with self.subTest(status=status):
                result = select_opportunities(
                    [make_row(estado=status, num_seguimientos=3)], today=TODAY
                )
                self.assertEqual(len(result.suggest_close), 1)
                self.assertEqual(result.opportunities, [])

    def test_invalid_follow_ups_are_reported(self):
        result = select_opportunities(
            [make_row(num_seguimientos="muchos")], today=TODAY
        )
        self.assertEqual(result.opportunities, [])
        self.assertEqual(len(result.missing_data), 1)
        self.assertIn("seguimientos", result.missing_data[0]["reason"])

    def test_invalid_amount_is_reported(self):
        result = select_opportunities([make_row(monto="mucho")], today=TODAY)
        self.assertEqual(result.opportunities, [])
        self.assertEqual(len(result.missing_data), 1)
        self.assertEqual(result.missing_data[0]["reason"], "El monto no es válido")

    def test_empty_follow_ups_count_as_zero(self):
        result = select_opportunities([make_row(num_seguimientos="")], today=TODAY)
        self.assertEqual(len(result.opportunities), 1)


if __name__ == "__main__":
    unittest.main()