"""Tests simples du module logs."""

import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from src.logs import compute_stats, detect, read_logs


class LogsTests(unittest.TestCase):
    def setUp(self):
        # Ces seuils courts rendent les tests rapides et faciles à vérifier.
        self.rules = {
            "R1": {"max_failures": 3, "window_minutes": 10},
            "R2": {"min_failures": 2, "window_minutes": 10},
        }

    @staticmethod
    def make_event(minute, event_type="FAILURE", user="alice", ip="192.0.2.10"):
        """Crée un événement de test à une minute donnée."""
        # Les événements de test ont tous la même date, sauf la minute.
        return {
            "date": datetime(2026, 11, 25, 10, minute),
            "type": event_type,
            "user": user,
            "ip": ip,
        }

    def test_r1_triggers_when_failures_are_in_the_time_window(self):
        # Trois échecs en neuf minutes atteignent le seuil R1 de trois.
        events = [
            self.make_event(0),
            self.make_event(4),
            self.make_event(9),
        ]

        alerts = detect(events, self.rules)

        self.assertEqual([alert["rule"] for alert in alerts], ["R1"])

    def test_r1_does_not_trigger_when_failures_are_too_far_apart(self):
        # Chaque échec est séparé du suivant de plus de dix minutes.
        events = [
            self.make_event(0),
            self.make_event(11),
            self.make_event(22),
        ]

        self.assertEqual(detect(events, self.rules), [])

    def test_r1_uses_the_threshold_from_the_rules(self):
        rules = {
            "R1": {"max_failures": 4, "window_minutes": 10},
            "R2": {"min_failures": 2, "window_minutes": 10},
        }
        events = [self.make_event(1), self.make_event(2), self.make_event(3)]

        self.assertEqual(detect(events, rules), [])
        events.append(self.make_event(4))
        self.assertIn("R1", [alert["rule"] for alert in detect(events, rules)])

    def test_r1_includes_an_event_exactly_at_the_window_limit(self):
        rules = {
            "R1": {"max_failures": 2, "window_minutes": 10},
            "R2": {"min_failures": 2, "window_minutes": 10},
        }
        events = [self.make_event(0), self.make_event(10)]

        self.assertIn("R1", [alert["rule"] for alert in detect(events, rules)])

    def test_r2_needs_failures_for_the_same_user_and_ip(self):
        # Le premier cas doit déclencher R2. Dans le second, le compte est différent.
        matching_events = [
            self.make_event(1),
            self.make_event(5),
            self.make_event(6, event_type="SUCCESS"),
        ]
        different_user_events = [
            self.make_event(1),
            self.make_event(5),
            self.make_event(6, event_type="SUCCESS", user="bob"),
        ]

        matching_alerts = detect(matching_events, self.rules)
        other_alerts = detect(different_user_events, self.rules)

        self.assertIn("R2", [alert["rule"] for alert in matching_alerts])
        self.assertNotIn("R2", [alert["rule"] for alert in other_alerts])

    def test_r2_does_not_trigger_for_an_old_failure_or_a_different_ip(self):
        old_failure = [
            self.make_event(0),
            self.make_event(0),
            self.make_event(11, event_type="SUCCESS"),
        ]
        different_ip = [
            self.make_event(1, ip="192.0.2.10"),
            self.make_event(2, ip="192.0.2.10"),
            self.make_event(3, event_type="SUCCESS", ip="192.0.2.11"),
        ]

        self.assertNotIn("R2", [alert["rule"] for alert in detect(old_failure, self.rules)])
        self.assertNotIn("R2", [alert["rule"] for alert in detect(different_ip, self.rules)])

    def test_alert_ids_are_the_same_when_data_is_analyzed_again(self):
        # Réanalyser les mêmes événements doit produire les mêmes identifiants.
        events = [
            self.make_event(1),
            self.make_event(2),
            self.make_event(3),
        ]

        first_alerts = detect(events, self.rules)
        second_alerts = detect(events, self.rules)

        self.assertEqual(
            [alert["id"] for alert in first_alerts],
            [alert["id"] for alert in second_alerts],
        )

    def test_distinct_events_get_distinct_alert_ids(self):
        rules = {
            "R1": {"max_failures": 2, "window_minutes": 10},
            "R2": {"min_failures": 2, "window_minutes": 10},
        }
        # Deux rafales séparées de plus de dix minutes : deux alertes distinctes.
        events = [
            self.make_event(1),
            self.make_event(1),
            self.make_event(30),
            self.make_event(30),
        ]

        alerts = detect(events, rules)

        self.assertEqual(len(alerts), 2)
        self.assertNotEqual(alerts[0]["id"], alerts[1]["id"])

    def test_r1_gives_one_alert_for_a_long_burst(self):
        # Huit échecs de suite, seuil 3 : une seule alerte pour toute la rafale.
        events = [self.make_event(minute) for minute in range(8)]

        alerts = detect(events, self.rules)

        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["rule"], "R1")

    def test_r1_burst_alert_is_per_ip(self):
        # Deux IP différentes qui atteignent le seuil : une alerte chacune.
        events = [self.make_event(minute, ip="192.0.2.10") for minute in range(4)]
        events += [self.make_event(minute, ip="192.0.2.11") for minute in range(4)]

        alerts = detect(events, self.rules)

        self.assertEqual(sorted(alert["ip"] for alert in alerts),
                         ["192.0.2.10", "192.0.2.11"])

    def test_r1_does_not_trigger_one_failure_below_threshold(self):
        # Cas limite « seuil moins 1 » : deux échecs, seuil trois.
        events = [self.make_event(1), self.make_event(2)]

        self.assertEqual(detect(events, self.rules), [])

    def test_detect_does_not_depend_on_input_order(self):
        # Mêmes événements dans le désordre : même résultat.
        events = [self.make_event(9), self.make_event(0), self.make_event(4)]

        self.assertEqual([alert["rule"] for alert in detect(events, self.rules)], ["R1"])

    def test_read_logs_does_not_crash_on_invalid_utf8(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_bytes(
                b"Nov 25 10:00:00 host sshd[1]: Failed password for \xff "
                b"from 192.0.2.10 port 22 ssh2\n"
                b"Nov 25 10:01:00 host sshd[2]: Accepted password for bob "
                b"from 192.0.2.11 port 22 ssh2\n"
            )

            events, unrecognized_count = read_logs([log_path], 2026)

        # La ligne abîmée est lue (octet remplacé), le fichier ne fait pas planter.
        self.assertEqual(len(events) + unrecognized_count, 2)
        self.assertIn("SUCCESS", [event["type"] for event in events])

    def test_read_logs_counts_blank_and_foreign_lines(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_text(
                "\nNov 25 10:00:00 host cron[1]: job done\n", encoding="utf-8"
            )

            events, unrecognized_count = read_logs([log_path], 2026)

        self.assertEqual(events, [])
        self.assertEqual(unrecognized_count, 2)

    def test_read_logs_sorts_events_and_counts_unrecognized_lines(self):
        # Le fichier temporaire est créé uniquement pendant le test, puis supprimé.
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_text(
                "Nov 25 10:02:00 host sshd[22]: Failed password for alice "
                "from 192.0.2.10 port 22 ssh2\n"
                "ligne inconnue\n"
                "Nov 25 10:01:00 host sshd[21]: Accepted password for bob "
                "from 192.0.2.11 port 22 ssh2\n",
                encoding="utf-8",
            )

            events, unrecognized_count = read_logs([log_path], 2026)

        self.assertEqual(unrecognized_count, 1)
        self.assertEqual(
            [event["type"] for event in events],
            ["SUCCESS", "FAILURE"],
        )
        self.assertEqual(events[0]["date"], datetime(2026, 11, 25, 10, 1))
        self.assertEqual(events[0]["line"], 3)

    def test_read_logs_accepts_other_common_ssh_authentication_lines(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_text(
                "Nov 25 10:01:00 host sshd[1]: Accepted publickey for alice "
                "from 192.0.2.10 port 22 ssh2\n"
                "Nov 25 10:02:00 host sshd[2]: Failed keyboard-interactive/pam "
                "for alice from 192.0.2.10 port 22 ssh2\n"
                "Nov 25 10:03:00 host sshd[3]: Invalid user guest "
                "from 192.0.2.11 port 22\n",
                encoding="utf-8",
            )

            events, unrecognized_count = read_logs([log_path], 2026)

        self.assertEqual(unrecognized_count, 0)
        self.assertEqual(
            [event["type"] for event in events],
            ["SUCCESS", "FAILURE", "FAILURE"],
        )
        self.assertEqual([event["user"] for event in events], ["alice", "alice", "guest"])

    def test_read_logs_counts_bad_dates_and_ips_and_keeps_reading(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_text(
                "date-invalide host sshd[1]: Failed password for alice "
                "from 192.0.2.10 port 22 ssh2\n"
                "Nov 25 10:02:00 host sshd[2]: Failed password for alice "
                "from not-an-ip port 22 ssh2\n"
                "Nov 25 10:03:00 host sshd[3]: Accepted password for alice "
                "from 192.0.2.10 port 22 ssh2\n",
                encoding="utf-8",
            )

            events, unrecognized_count = read_logs([log_path], 2026)

        self.assertEqual(unrecognized_count, 2)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["type"], "SUCCESS")

    def test_read_logs_handles_an_empty_file(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "empty.txt"
            log_path.write_text("", encoding="utf-8")

            events, unrecognized_count = read_logs([log_path], 2026)

        self.assertEqual(events, [])
        self.assertEqual(unrecognized_count, 0)

    def test_read_logs_does_not_read_the_same_file_twice(self):
        with TemporaryDirectory() as temporary_directory:
            log_path = Path(temporary_directory) / "auth_ssh.txt"
            log_path.write_text(
                "Nov 25 10:01:00 host sshd[1]: Failed password for alice "
                "from 192.0.2.10 port 22 ssh2\n",
                encoding="utf-8",
            )

            events, unrecognized_count = read_logs([log_path, log_path], 2026)

        self.assertEqual(len(events), 1)
        self.assertEqual(unrecognized_count, 0)

    def test_stats_count_only_failures_and_return_top_three_ips(self):
        # La réussite depuis 192.0.2.3 ne doit pas augmenter les compteurs d'échecs.
        events = [
            self.make_event(1, ip="192.0.2.1"),
            self.make_event(2, ip="192.0.2.1"),
            self.make_event(3, ip="192.0.2.2"),
            self.make_event(4, event_type="SUCCESS", ip="192.0.2.3"),
        ]

        stats = compute_stats(events)

        self.assertEqual(
            stats["failures_by_ip"],
            {"192.0.2.1": 2, "192.0.2.2": 1},
        )
        self.assertEqual(stats["failures_by_user"], {"alice": 3})
        self.assertEqual(
            stats["top3_ips"][0],
            {"ip": "192.0.2.1", "failures": 2},
        )


if __name__ == "__main__":
    unittest.main()