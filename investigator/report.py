"""submit_report: how the agent gives its answer, and the checks on it."""
import json
from datetime import datetime, timedelta

from search_logs import SERVICES

NAME = "submit_report"
CONFIDENCE = ("low", "medium", "high")
# The values the truth files use, among others: a list of only the right answers would give them away.
CATEGORIES = (
    "errors (request failure)", "errors (dependency failure)", "errors (bad deploy)",
    "latency (slow DB)", "latency (slow dependency)", "latency (resource exhaustion)",
    "lag (slow consumer)", "lag (consumer down)", "lag (traffic spike)",
    "other",
)
TEXT_FIELDS = ("root_cause", "suggested_action")
CHOICES = {"service": (*SERVICES, "unknown"), "category": CATEGORIES, "confidence": CONFIDENCE}


def _object(**properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


SCHEMA = {
    "type": "function",
    "name": NAME,
    "description": "Give your findings and end the investigation. Call it once you have seen the results "
                   "you want to cite, not in the same turn as the calls that produce them.",
    "parameters": _object(
        root_cause={"type": "string", "description": "What is wrong, and what you could not determine."},
        service={"type": "string", "enum": list(CHOICES["service"]),
                 "description": "The service the problem starts in."},
        category={"type": "string", "enum": list(CATEGORIES), "description": "The kind of failure as seen in the service where the problem starts, "
                                 "not as its callers see it."},
        confidence={"type": "string", "enum": list(CONFIDENCE), "description": "In the service and root cause."},
        root_cause_evidence_ids={"type": "array", "items": {"type": "string"},
                                 "description": "IDs of the tool results that show the root cause, such as E3. "
                                                "At least one unless service is unknown."},
        started_at={"type": ["string", "null"],
                    "description": "When the first bad operation you saw began, in the service where the problem "
                                   "starts, as a UTC time such as 2030-01-31T14:05:00Z. A log line with durationMs "
                                   "is written when the work ends. Not the alert's time, and not the start of what "
                                   "you searched. Give it only if your results also show that service working "
                                   "normally before it: if the earliest you saw is already bad, search earlier "
                                   "or give null."},
        affected={"type": ["array", "null"], "items": {"type": "string", "enum": list(SERVICES)},
                  "description": "Other services your results show having errors or delays because of the "
                                 "problem, not the one it starts in. Less traffic alone does not count. An empty list if you looked and found none; null if you could not tell."},
        claims={"type": "array", "description": "The findings that support the root cause, at least one.",
                "items": _object(
                    claim={"type": "string", "description": "One finding, stated as a sentence."},
                    evidence_ids={"type": "array", "items": {"type": "string"},
                                  "description": "IDs of the tool results that show it, such as E3."})},
        suggested_action={"type": "string", "description": "What to do next."},
    ),
    "strict": True,
}


def check_report(arguments, seen, unseen=()):
    """Return (report, []) or (None, problems).

    seen: IDs of results the model has read. unseen: IDs issued in the same response as this report.
    """
    try:
        report = json.loads(arguments)
    except (TypeError, ValueError) as e:
        return None, [f"the arguments are not valid JSON ({e})"]
    if not isinstance(report, dict):
        return None, ["the arguments must be a JSON object"]

    problems = [f"{field} must be a non-empty string" for field in TEXT_FIELDS if not _text(report.get(field))]
    problems += [f"{field} must be one of: {', '.join(allowed)}"
                 for field, allowed in CHOICES.items() if report.get(field) not in allowed]
    problems += _root_cause_id_problems(report, seen, unseen)
    problems += _started_at_problems(report) + _affected_problems(report)
    claims = report.get("claims")
    if not isinstance(claims, list) or not claims:
        problems.append("claims must be a list with at least one claim")
        claims = []
    for number, claim in enumerate(claims, 1):
        if not isinstance(claim, dict) or not _text(claim.get("claim")):
            problems.append(f"claim {number} has no text")
            continue
        ids = claim.get("evidence_ids")
        if not isinstance(ids, list) or not ids:
            problems.append(f"claim {number} has no evidence_ids")
            continue
        problems += _id_problems(f"claim {number}", ids, seen, unseen)
    return (None, problems) if problems else (report, [])


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _id_problems(what, ids, seen, unseen):
    problems = []
    for evidence_id in map(str, ids):
        if evidence_id in unseen:
            problems.append(f"{what} cites {evidence_id}, which was issued in this same response: "
                            "read its result before citing it")
        elif evidence_id not in seen:
            problems.append(f"{what} cites {evidence_id}, which is not an ID of any tool result")
    return problems


def _root_cause_id_problems(report, seen, unseen):
    ids = report.get("root_cause_evidence_ids")
    if not isinstance(ids, list):
        return ["root_cause_evidence_ids must be a list"]
    if not ids and report.get("service") != "unknown":
        return ["root_cause_evidence_ids needs at least one ID unless service is unknown"]
    return _id_problems("root_cause_evidence_ids", ids, seen, unseen)


def _started_at_problems(report):
    value = report.get("started_at", "missing")
    if value is None:
        return []
    try:
        if datetime.fromisoformat(value).utcoffset() == timedelta(0):
            return []
    except (TypeError, ValueError):
        pass
    return ["started_at must be null or a UTC time such as 2030-01-31T14:05:00Z"]


def _affected_problems(report):
    value = report.get("affected", "missing")
    if value is None:
        return []
    if not isinstance(value, list) or any(name not in SERVICES for name in value):
        return [f"affected must be null or a list of: {', '.join(SERVICES)}"]
    if report.get("service") in value:
        return ["affected lists other services: remove the one the problem starts in"]
    return []
