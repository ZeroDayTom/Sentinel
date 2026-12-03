"""Lecture et analyse de journaux SSH simulés pour ASSR Sentinel."""

from collections import Counter
from datetime import datetime, timedelta
import ipaddress
from pathlib import Path
import re


# Ces deux expressions régulières servent à repérer les informations utiles
# dans une ligne de journal SSH. La date peut être ISO ou au format syslog.
_DATE_PATTERN = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}|"
    r"[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})"
)
_EVENT_PATTERN = re.compile(
    r"sshd(?:\[\d+\])?:\s*(?:"
    r"(?P<action>Accepted|Failed)\s+"
    r"(?:password|publickey|keyboard-interactive(?:/pam)?|hostbased|gssapi-with-mic)\s+"
    r"for\s+(?:invalid user\s+)?(?P<user>\S+)"
    r"|Invalid user\s+(?P<invalid_user>\S+)"
    r")\s+from\s+(?P<ip>[^\s]+)",
    re.IGNORECASE,
)


def _parse_date(value, default_year):
    """Convertit une date du journal en objet datetime.

    Les dates ISO contiennent déjà leur année. Les dates syslog utilisent
    l'année fournie dans la configuration.
    """
    if "-" in value:
        return datetime.fromisoformat(value)
    return datetime.strptime(f"{default_year} {value}", "%Y %b %d %H:%M:%S")


def read_logs(paths, default_year):
    """Lit les journaux et renvoie les événements reconnus et le nombre d'erreurs.

    Chaque événement est un dictionnaire contenant sa date, son type, le compte,
    l'adresse IP et l'emplacement de la ligne dans le fichier.
    """
    # La configuration fournit une liste de fichiers, mais on accepte aussi
    # un seul chemin pour rendre la fonction plus pratique à utiliser.
    if isinstance(paths, (str, Path)):
        paths = [paths]

    events = []
    unrecognized_count = 0

    # Si le même fichier apparaît deux fois dans la configuration, on ne le
    # lit qu'une fois afin de ne pas compter ses lignes en double.
    read_paths = set()
    for path in paths:
        path = Path(path)
        path_identity = str(path.resolve())
        if path_identity in read_paths:
            continue
        read_paths.add(path_identity)

        # errors="replace" remplace un octet illisible par « ? » au lieu de planter :
        # la ligne concernée sera simplement comptée comme non reconnue.
        with path.open("r", encoding="utf-8", errors="replace") as log_file:
            for line_number, line in enumerate(log_file, start=1):
                # Une ligne doit contenir à la fois une date et un événement SSH reconnu.
                date_match = _DATE_PATTERN.search(line)
                event_match = _EVENT_PATTERN.search(line)

                if not date_match or not event_match:
                    unrecognized_count += 1
                    continue

                try:
                    # Une date mal formée ou une IP invalide rend cette ligne inexploitable.
                    event_date = _parse_date(date_match.group("date"), default_year)
                    event_ip = str(ipaddress.ip_address(event_match.group("ip")))
                except ValueError:
                    unrecognized_count += 1
                    continue

                # Les noms des événements suivent le format commun du projet.
                action = event_match.group("action")
                # « Invalid user » est aussi un échec, même sans le mot Failed.
                if action is None or action.lower() == "failed":
                    event_type = "FAILURE"
                else:
                    event_type = "SUCCESS"
                user = event_match.group("user") or event_match.group("invalid_user")
                events.append({
                    "date": event_date,
                    "type": event_type,
                    "user": user,
                    "ip": event_ip,
                    "file": str(path),
                    "line": line_number,
                })

    # Les lignes des différents fichiers ne sont pas forcément dans l'ordre.
    events.sort(key=lambda event: event["date"])
    return events, unrecognized_count


def compute_stats(events):
    """Compte les échecs par adresse IP et par compte.

    Les connexions réussies ne sont pas incluses dans ces statistiques.
    """
    failures_by_ip = Counter()
    failures_by_user = Counter()

    for event in events:
        if event["type"] == "FAILURE":
            failures_by_ip[event["ip"]] += 1
            failures_by_user[event["user"]] += 1

    # Le signe moins met le plus grand nombre en premier. En cas d'égalité,
    # l'adresse IP sert de second critère pour obtenir un résultat stable.
    top_ips = sorted(
        failures_by_ip.items(),
        key=lambda item: (-item[1], item[0]),
    )[:3]

    return {
        "failures_by_ip": dict(failures_by_ip),
        "failures_by_user": dict(failures_by_user),
        "top3_ips": [
            {"ip": ip, "failures": count}
            for ip, count in top_ips
        ],
    }


def _make_alert(rule, event, user, description, event_number):
    """Construit une alerte avec un identifiant reproductible.

    Le numéro d'événement rend l'identifiant distinct pour deux événements séparés
    ayant la même date, la même IP et le même compte. Avec les mêmes données triées,
    l'identifiant reste stable à chaque analyse.
    """
    date_id = event["date"].strftime("%Y%m%d%H%M%S")
    user_id = user if user else "all"
    # Les éléments sont lisibles et identiques quand on réanalyse les mêmes données.
    alert_id = f"ALR-{rule}-{date_id}-{event['ip']}-{user_id}-{event_number:04d}"

    return {
        "id": alert_id,
        "rule": rule,
        "date": event["date"],
        "ip": event["ip"],
        "user": user,
        # La gravité reste à valider par l'équipe.
        "severity": "HIGH",
        "description": description,
    }


def detect(events, rules):
    """Détecte R1 (échecs par IP) et R2 (échecs suivis d'une réussite).

    Les seuils et les fenêtres de temps viennent de la configuration.
    """
    # Le tri permet à la détection de fonctionner même si les événements
    # fournis par l'appelant ne sont pas dans l'ordre chronologique.
    ordered_events = sorted(events, key=lambda event: event["date"])
    alerts = {}
    # Date de la dernière alerte R1 de chaque IP. Elle sert à ne créer qu'une
    # seule alerte par rafale d'échecs, au lieu d'une alerte par échec.
    last_r1_alert = {}

    r1_threshold = int(rules["R1"]["max_failures"])
    r1_window = timedelta(minutes=float(rules["R1"]["window_minutes"]))
    r2_threshold = int(rules["R2"]["min_failures"])
    r2_window = timedelta(minutes=float(rules["R2"]["window_minutes"]))

    for index, event in enumerate(ordered_events):
        event_date = event["date"]
        ip = event["ip"]
        user = event["user"]

        if event["type"] == "FAILURE":
            # R1 : compter les échecs de cette IP dans les dernières minutes.
            count = 0
            # On repart du début et on compte les échecs récents de cette IP,
            # jusqu'à l'événement actuellement examiné inclus.
            for previous in ordered_events[:index + 1]:
                age = event_date - previous["date"]
                if (previous["type"] == "FAILURE" and previous["ip"] == ip
                        and age <= r1_window):
                    count += 1

            if count >= r1_threshold:
                # Même rafale : cette IP a déjà déclenché R1 il y a moins que
                # la fenêtre, on ne crée pas une nouvelle alerte pour chaque échec.
                last_date = last_r1_alert.get(ip)
                same_burst = (last_date is not None
                              and event_date - last_date <= r1_window)

                if not same_burst:
                    alert = _make_alert(
                        "R1", event, None,
                        f"Au moins {r1_threshold} échecs depuis l'adresse IP {ip} "
                        f"en {r1_window.total_seconds() / 60:g} minutes.",
                        index + 1,
                    )
                    alerts[alert["id"]] = alert
                    last_r1_alert[ip] = event_date

        elif event["type"] == "SUCCESS":
            # R2 : compter les échecs antérieurs du même compte et de la même IP.
            count = 0
            # La tranche s'arrête avant l'événement courant : seules les
            # tentatives précédant la connexion réussie peuvent compter.
            for previous in ordered_events[:index]:
                age = event_date - previous["date"]
                if (previous["type"] == "FAILURE" and previous["ip"] == ip
                        and previous["user"] == user and age <= r2_window):
                    count += 1

            if count >= r2_threshold:
                alert = _make_alert(
                    "R2", event, user,
                    f"Connexion réussie pour {user} depuis {ip} après "
                    f"{count} échecs en {r2_window.total_seconds() / 60:g} minutes.",
                    index + 1,
                )
                alerts[alert["id"]] = alert

    # Le dictionnaire évite de conserver deux alertes ayant le même identifiant.
    # Le tri final rend l'ordre des alertes prévisible pour l'affichage et les tests.
    return sorted(alerts.values(), key=lambda alert: (alert["date"], alert["id"]))