import json
import tempfile
import unittest
from pathlib import Path

from src.inventory import load_inventory


def write_inventory(folder, machines):
    """Écrit une liste de machines dans un fichier JSON temporaire et renvoie son chemin."""
    path = Path(folder) / "inventory.json"
    path.write_text(json.dumps(machines), encoding="utf-8")
    return path


def machine(machine_id, ip="192.168.1.10", port=22):
    """Fabrique une machine de test, valide par défaut."""
    return {
        "id": machine_id,
        "name": "test",
        "ip": ip,
        "environment": "test",
        "services": [{"name": "ssh", "port": port, "timeout": 3}],
    }


class TestInventory(unittest.TestCase):

    def test_invalid_ip_and_port_are_rejected(self):
        # Une machine valide, une avec une IP impossible, une avec le port 70000
        with tempfile.TemporaryDirectory() as folder:
            path = write_inventory(folder, [
                machine("SRV-01"),
                machine("SRV-02", ip="300.1.1.1"),
                machine("SRV-03", port=70000),
            ])
            machines, anomalies = load_inventory(path)

        # Seule SRV-01 est gardée, les deux autres sont dans les anomalies
        self.assertEqual([m["id"] for m in machines], ["SRV-01"])
        self.assertEqual(len(anomalies), 2)

    def test_duplicate_id_is_detected_and_first_is_kept(self):
        # Deux machines avec le même id SRV-01
        with tempfile.TemporaryDirectory() as folder:
            path = write_inventory(folder, [
                machine("SRV-01", ip="192.168.1.10"),
                machine("SRV-01", ip="192.168.1.11"),
            ])
            machines, anomalies = load_inventory(path)

        # La première est gardée, la deuxième est rejetée comme doublon
        self.assertEqual(len(machines), 1)
        self.assertEqual(machines[0]["ip"], "192.168.1.10")
        self.assertIn("déjà utilisé", anomalies[0]["reason"])


if __name__ == "__main__":
    unittest.main()
