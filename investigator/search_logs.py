"""search_logs: the investigator's view of the services' JSON logs, as groups of similar lines.

The code picks the log folder with make_search_logs(); the model only picks what to search for.
"""
import json
import re
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path

SERVICES = ("orders", "payments", "inventory")
LEVELS = {"TRACE": 0, "DEBUG": 1, "INFO": 2, "WARN": 3, "ERROR": 4, "FATAL": 5}
FILTER_LEVELS = ("INFO", "WARN", "ERROR")
# Fields that get min/median/max. Other numbers (quantity, amount, ids) would be meaningless.
MEASUREMENTS = ("durationMs",)
# Fields that are part of what makes a group, so a 500 and a 503 stay apart.
KEY_FIELDS = ("dependency", "upstreamStatus", "responseStatus")
MAX_BUCKETS = 30
BUCKET_SECONDS = (10, 30, 60, 300, 900, 3600, 21600, 86400)
MESSAGE_LIMIT = 200

UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.IGNORECASE)
HEX_ID = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{16,}\b", re.IGNORECASE)
NUMBER = re.compile(r"\d+(?:\.\d+)?")
APP_FRAME = re.compile(r"^\s*at (?:\S*/)?(com\.example\.[^(\s]+)\(([^)]*)\)", re.MULTILINE)
# Unindented only: an indented "Caused by" belongs to a suppressed exception.
CAUSED_BY = re.compile(r"^Caused by: ([^:\r\n]+)", re.MULTILINE)


def make_search_logs(incident_dir):
    """Return search_logs bound to <incident_dir>/logs."""
    log_dir = Path(incident_dir) / "logs"
    if not log_dir.is_dir():
        raise FileNotFoundError(f"no logs folder: {log_dir}")

    def search_logs(service=None, level=None, contains=None, trace_id=None,
                    start=None, end=None, max_groups=10):
        """Search the logs and return matching lines as groups.

        service: "orders", "payments" or "inventory"; None searches all three.
        level: minimum level, "INFO", "WARN" or "ERROR"; None applies no filter.
        contains: case-insensitive text in the message, exception type or exception message.
        trace_id: only the lines of one request.
        start, end: ISO 8601 (UTC if no zone), inclusive, clamped to the time the logs cover.
        max_groups: most severe, then most frequent, groups to return.

        logs_start and logs_end are the first and last recorded lines: nothing is known outside them.
        window_start and window_end are the time actually searched and counted. The first and last buckets
        usually reach past it, so their counts cover less than bucket_seconds.
        """
        if service is not None and service not in SERVICES:
            raise ValueError(f"service must be one of {', '.join(SERVICES)}")
        if level is not None and level not in FILTER_LEVELS:
            raise ValueError(f"level must be one of {', '.join(FILTER_LEVELS)}")
        if max_groups < 1:
            raise ValueError("max_groups must be at least 1")
        start = None if start is None else _time(start)
        end = None if end is None else _time(end)

        rows, skipped = [], 0
        for name in SERVICES:  # all files, so the time the logs cover does not depend on the filter
            found, bad = _read(log_dir / f"{name}.log")
            rows += [(t, name, row) for t, row in found]
            if service in (None, name):
                skipped += bad

        result = {"matched_lines": 0, "skipped_lines": skipped, "logs_start": None, "logs_end": None,
                  "window_start": None,
                  "window_end": None, "bucket_seconds": None, "buckets_start": None, "groups_omitted": 0, "groups": []}
        if not rows:
            return result
        earliest, latest = min(r[0] for r in rows), max(r[0] for r in rows)
        result.update(logs_start=_stamp(earliest), logs_end=_stamp(latest))
        start = earliest if start is None else max(start, earliest)
        end = latest if end is None else min(end, latest)
        if start > end:
            return result

        step, first_bucket, buckets = _buckets(start, end)
        matched = sorted(
            (r for r in rows
             if start <= r[0] <= end
             and service in (None, r[1])
             and (level is None or _rank(r[2]) >= LEVELS[level])
             and (trace_id is None or r[2].get("traceId") == trace_id)
             and (contains is None or contains.lower() in _searchable(r[2]))),
            key=lambda r: r[0])

        groups = {}
        for t, name, row in matched:
            key, shown = _describe(name, row)
            group = groups.setdefault(key, {"shown": shown, "rank": _rank(row), "rows": []})
            group["rows"].append((t, row))

        ordered = sorted(groups.values(),
                         key=lambda g: (-g["rank"], -len(g["rows"]), g["rows"][0][0]))
        kept = ordered[:max_groups]
        if trace_id is not None:  # one request reads best in the order it happened
            kept.sort(key=lambda g: g["rows"][0][0])

        result.update(
            matched_lines=len(matched), window_start=_stamp(start), window_end=_stamp(end), bucket_seconds=step, buckets_start=_stamp(first_bucket, "seconds"),
            groups_omitted=len(ordered) - len(kept),
            groups=[_summarise(g, first_bucket, step, buckets) for g in kept])
        return result

    return search_logs


def _time(text):
    t = datetime.fromisoformat(text)
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _stamp(t, precision="milliseconds"):
    return t.astimezone(timezone.utc).isoformat(timespec=precision).replace("+00:00", "Z")


def _read(path):
    """([(time, row)], number of lines that could not be parsed)."""
    rows, bad = [], 0
    if not path.exists():
        return rows, bad
    with path.open(errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                if not isinstance(row["log"]["level"], str):
                    raise TypeError
                rows.append((_time(row["@timestamp"]), row))
            except (ValueError, KeyError, TypeError):
                bad += 1
    return rows, bad


def _rank(row):
    return LEVELS.get(row["log"]["level"], 0)


def _error(row):
    error = row.get("error")
    return error if isinstance(error, dict) else {}


def _searchable(row):
    error = _error(row)
    return "\n".join(str(v) for v in (row.get("message"), error.get("type"), error.get("message")) if v).lower()


def _short(name):
    """Class name without its package, or None."""
    return name.rsplit(".", 1)[-1] if name else None


def _template(message):
    return NUMBER.sub("<n>", HEX_ID.sub("<n>", UUID.sub("<n>", message)))


def _describe(service, row):
    """(group key, the fields of the group that come from the key)."""
    error = _error(row)
    stack = error.get("stack_trace") or ""
    causes = CAUSED_BY.findall(stack)
    root_cause = causes[-1].strip() if causes else None
    frame = APP_FRAME.search(stack)
    app_frame = None
    if frame:
        method = ".".join(frame[1].split(".")[-2:])
        app_frame = f"{method}({frame[2]})"
    logger = row["log"].get("logger") or ""
    message = _template(str(row.get("message", "")))
    fields = {k: row[k] for k in KEY_FIELDS if k in row}
    key = (service, row["log"]["level"], logger, message, error.get("type"), root_cause, app_frame,
           json.dumps(fields, sort_keys=True))
    return key, {
        "service": service,
        "level": row["log"]["level"],
        "logger": re.sub(r"^com\.example\.", "c.e.", logger),
        "message": message,
        "error_type": _short(error.get("type")),
        "root_cause_type": _short(root_cause),
        "app_frame": app_frame,
        "fields": fields,
    }


def _buckets(start, end):
    """(width in seconds, start of the first bucket, number of buckets), at most MAX_BUCKETS."""
    def layout(step):
        first = int(start.timestamp() // step)
        return step, first * step, int(end.timestamp() // step) - first + 1

    for step in BUCKET_SECONDS:
        _, first, count = layout(step)
        if count <= MAX_BUCKETS:
            break
    else:
        days = 1
        while count > MAX_BUCKETS:
            days += 1
            step, first, count = layout(days * 86400)
    return step, datetime.fromtimestamp(first, timezone.utc), count


def _summarise(group, first_bucket, step, buckets):
    rows = group["rows"]
    slots = [[] for _ in range(buckets)]
    for t, row in rows:
        slots[int((t - first_bucket) / timedelta(seconds=step))].append(row)

    example = next((str(m)[:MESSAGE_LIMIT] for _, r in rows if (m := _error(r).get("message"))), None)
    summary = {
        **group["shown"],
        "error_message_example": example,
        "count": len(rows),
        "first": _stamp(rows[0][0]),
        "last": _stamp(rows[-1][0]),
        "counts": [len(slot) for slot in slots],
        "example_trace_ids": _examples([r for _, r in rows]),
    }
    measurements = {}
    for name in MEASUREMENTS:
        values = [[r[name] for r in slot if _is_number(r.get(name))] for slot in slots]
        if any(values):
            measurements[name] = {
                stat: [fn(v) if v else None for v in values]
                for stat, fn in (("min", min), ("median", statistics.median), ("max", max))
            }
    if measurements:
        summary["measurements"] = measurements
    return summary


def _is_number(value):
    return isinstance(value, (int, float))


def _examples(rows):
    """Trace ids to follow up, from rows in time order. "slowest" only if the rows are timed."""
    traced = [r for r in rows if r.get("traceId")]
    if not traced:
        return {}
    examples = {"first": traced[0]["traceId"], "latest": traced[-1]["traceId"]}
    timed = [r for r in traced if _is_number(r.get("durationMs"))]
    if timed:
        examples["slowest"] = max(timed, key=lambda r: r["durationMs"])["traceId"]
    return examples
