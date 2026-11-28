import json
import logging
from datetime import datetime
from pathlib import Path

VALID_STATUSES = {"UP", "DOWN", "ERROR"}


def _parse_date(value):
    """Convertit une date ISO en objet datetime."""
    if isinstance(value, datetime):
        return value
    if not isinstance(value, str):
        raise ValueError("La date doit etre une chaine ISO.")
    try:
        return datetime.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Date invalide : {value}") from exc


def load_scenarios(path):
    """Charge les scenarios JSON et ignore les entrees invalides."""
    file_path = Path(path)

    try:
        with file_path.open("r", encoding="utf-8") as file:
            scenarios = json.load(file)
    except FileNotFoundError:
        raise
    except json.JSONDecodeError as exc:
        raise ValueError(f"Le fichier de scenarios contient un JSON invalide : {exc}") from exc

    if not isinstance(scenarios, list):
        raise ValueError("Le fichier de scenarios doit contenir une liste JSON.")

    valid_scenarios = []

    for line_number, scenario in enumerate(scenarios, start=1):
        if not isinstance(scenario, dict):
            logging.warning("Scenario ligne %s ignore : une entree doit etre un objet.", line_number)
            continue

        required_fields = {"date", "machine", "port", "status"}
        if not required_fields.issubset(scenario):
            logging.warning("Scenario ligne %s ignore : champ obligatoire manquant.", line_number)
            continue

        try:
            scenario_date = _parse_date(scenario["date"])
            machine_id = scenario["machine"]
            port = scenario["port"]
            status = str(scenario["status"]).upper()

            if not isinstance(machine_id, str) or not machine_id.strip():
                raise ValueError("identifiant de machine invalide")
            if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
                raise ValueError("port invalide")
            if status not in VALID_STATUSES:
                raise ValueError("statut invalide")

            valid_scenarios.append({
                "date": scenario_date,
                "machine": machine_id,
                "port": port,
                "status": status,
            })
        except (TypeError, ValueError) as exc:
            logging.warning("Scenario ligne %s ignore : %s.", line_number, exc)

    return valid_scenarios


def run_supervision(machines, scenarios):
    """Associe chaque scenario a un service de l'inventaire."""
    results = []

    machines_by_id = {
        machine["id"]: machine
        for machine in machines
        if isinstance(machine, dict) and "id" in machine
    }

    for scenario in scenarios:
        machine = machines_by_id.get(scenario["machine"])
        if machine is None:
            logging.warning(
                "Scenario ignore : machine inconnue %s.", scenario["machine"]
            )
            continue

        service = next(
            (
                item for item in machine.get("services", [])
                if item.get("port") == scenario["port"]
            ),
            None,
        )

        if service is None:
            logging.warning(
                "Scenario ignore : port %s non declare pour %s.",
                scenario["port"],
                scenario["machine"],
            )
            continue

        results.append({
            "date": scenario["date"],
            "machine": scenario["machine"],
            "port": scenario["port"],
            "status": scenario["status"],
            "service": service["name"],
        })

    return results


def summarize(results):
    """Calcule les compteurs par machine et pour l'ensemble du parc."""
    summary = {
        "by_machine": {},
        "global": {"UP": 0, "DOWN": 0, "ERROR": 0},
    }

    for result in results:
        machine_id = result["machine"]
        status = result["status"]

        if status not in VALID_STATUSES:
            continue

        if machine_id not in summary["by_machine"]:
            summary["by_machine"][machine_id] = {
                "UP": 0,
                "DOWN": 0,
                "ERROR": 0,
            }

        summary["by_machine"][machine_id][status] += 1
        summary["global"][status] += 1

    return summary
