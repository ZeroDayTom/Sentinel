import unittest

from src.supervision import run_supervision, summarize


class TestSupervision(unittest.TestCase):

    def test_summarize_counts_statuses(self):
        results = [
            {"machine": "SRV-01", "status": "UP"},
            {"machine": "SRV-01", "status": "DOWN"},
            {"machine": "SRV-02", "status": "ERROR"},
        ]

        summary = summarize(results)

        self.assertEqual(summary["global"]["UP"], 1)
        self.assertEqual(summary["global"]["DOWN"], 1)
        self.assertEqual(summary["global"]["ERROR"], 1)

    def test_unknown_machine_is_ignored(self):
        machines = [
            {
                "id": "SRV-01",
                "services": [
                    {"name": "SSH", "port": 22, "timeout": 5}
                ],
            }
        ]

        scenarios = [
            {
                "date": "2026-11-28T10:00:00",
                "machine": "SRV-99",
                "port": 22,
                "status": "UP",
            }
        ]

        results = run_supervision(machines, scenarios)

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()