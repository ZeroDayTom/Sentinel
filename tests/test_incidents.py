import unittest
import tempfile
from pathlib import Path

from src.incidents import (
    BusinessError,
    change_status,
    create_incidents,
    load_incidents,
    save_incidents,
)


class TestIncidents(unittest.TestCase):

    def test_invalid_transition_is_rejected(self):
        incidents = [
            {
                "id": "INC-0001",
                "alert_id": "ALR-0001",
                "status": "RESOLVED",
                "created_at": "2026-11-28T10:00:00",
                "updated_at": "2026-11-28T10:00:00",
                "history": [],
            }
        ]

        with self.assertRaises(BusinessError):
            change_status(incidents, "INC-0001", "OPEN")

        # Le statut ne doit pas avoir changé.
        self.assertEqual(incidents[0]["status"], "RESOLVED")

    def test_incidents_can_be_saved_and_reloaded(self):
        incidents = []

        alerts = [
            {"id": "ALR-0001"}
        ]

        create_incidents(alerts, incidents)

        with tempfile.TemporaryDirectory() as temporary_directory:
            file_path = Path(temporary_directory) / "incidents.json"

            save_incidents(incidents, file_path)
            loaded_incidents = load_incidents(file_path)

        self.assertEqual(loaded_incidents, incidents)
        self.assertEqual(len(loaded_incidents), 1)
        self.assertEqual(loaded_incidents[0]["alert_id"], "ALR-0001")


if __name__ == "__main__":
    unittest.main()