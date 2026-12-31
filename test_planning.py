import unittest
from datetime import date
from unittest.mock import patch

from planning import Planning, documents


class AccessTests(unittest.TestCase):
    @patch("planning.request", return_value={"today": "2027-01-11"})
    def test_applicant(self, api):
        guest = Planning(None)
        self.assertEqual(len(documents(guest)), 4)
        with self.assertRaises(PermissionError):
            guest.rows("shifts", guest.today, guest.today)
        with self.assertRaises(PermissionError):
            Planning("W001")
        api.assert_called_once_with("today")

    @patch("planning.request")
    def test_worker_scope_even_if_api_ignores_filter(self, api):
        own = {"worker_id": "W001", "date": "2027-01-15"}
        api.side_effect = [{"today": "2027-01-11"}, [{"id": "W001", "contract": "payroll"}],
                           [own, dict(own, worker_id="W003")]]
        session = Planning("test-samira")
        self.assertEqual(session.rows("shifts", session.today, date(2027, 1, 17)), [own])
        api.assert_called_with("shifts?worker_id=W001")
        self.assertIn("leave-policy-2027", documents(session))
        self.assertNotIn("leave-policy-2025", documents(session))
