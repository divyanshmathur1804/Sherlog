"""get_trace and find_traces: the investigator's view of Zipkin.

The code picks where traces come from with make_trace_tools(); the model only picks what to look at.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from search_logs import SERVICES, _stamp, _time

MAX_SLOWEST = 3
MAX_ERRORS = 5
MAX_WARNINGS = 3
MAX_TRACES = 5
SQL_LIMIT = 200
ERROR_LIMIT = 600  # database errors often put the useful detail after the first line
HELD_MS = 500  # a connection held across a remote call for this long is worth a warning
ZIPKIN_LIMIT = 10000  # Zipkin returns only 10 traces unless told otherwise
TRACE_ID = re.compile(r"[0-9a-f]{16}(?:[0-9a-f]{16})?")


def make_trace_tools(zipkin_url="http://localhost:9411", traces_file=None):
    """Return (get_trace, find_traces), reading from a fixture file if given, else from Zipkin."""
    if traces_file is not None:
        data = json.loads(Path(traces_file).read_text())
        traces = [data] if data and isinstance(data[0], dict) else data  # one trace, or a list of them

    def fetch(path):
        with urllib.request.urlopen(f"{zipkin_url}/api/v2/{path}", timeout=30) as response:
            return json.load(response)

    def get_trace(trace_id):
        """Summarise one request: times, service path, errored spans and slowest spans."""
        trace_id = str(trace_id).strip().lower()
        unknown = f"no trace with id {trace_id!r}"
        if not TRACE_ID.fullmatch(trace_id):
            return f"Error: {unknown}: a trace id is 16 or 32 hex characters"
        if traces_file is not None:
            spans = next((t for t in traces if t and t[0]["traceId"] == trace_id), None)
        else:
            try:
                spans = fetch(f"trace/{trace_id}")
            except urllib.error.HTTPError as e:
                if e.code not in (400, 404):  # 400 for ids it rejects, such as all zeros
                    return f"Error: could not read trace {trace_id}: Zipkin answered HTTP {e.code}"
                spans = None
            except (OSError, ValueError) as e:
                return f"Error: could not read trace {trace_id}: Zipkin is not answering ({type(e).__name__})"
        if not spans or _hidden(spans):
            return unknown
        return summarise(spans)

    def find_traces(service, start, end):
        """At most 5 traces that touch a service, errored ones first and then the slowest."""
        if service not in SERVICES:
            raise ValueError(f"service must be one of {', '.join(SERVICES)}")
        start, end = _time(start), _time(end)
        if start >= end:
            raise ValueError("start must be before end")
        if traces_file is not None:
            found = traces
        else:
            query = urllib.parse.urlencode({
                "serviceName": service,
                "endTs": int(end.timestamp() * 1000),
                "lookback": int((end - start).total_seconds() * 1000),
                "limit": ZIPKIN_LIMIT,
            })
            try:
                found = fetch(f"traces?{query}")
            except (OSError, ValueError) as e:
                return f"Error: could not search traces: Zipkin is not answering ({type(e).__name__})"

        rows = []
        for spans in found:
            if not spans or _hidden(spans) or service not in {_service(s) for s in spans}:
                continue
            first = min(s.get("timestamp", 0) for s in spans)
            if not start.timestamp() <= first / 1e6 <= end.timestamp():
                continue
            errored = any(_error(s) for s in spans)
            rows.append((errored, _extent(spans), spans[0]["traceId"], bool(_unconsumed(spans))))
        window = f"{_stamp(start, 'seconds')} and {_stamp(end, 'seconds')}"
        if not rows:
            return f"no traces for {service} between {window}"
        rows.sort(key=lambda r: (not r[0], -r[1]))
        lines = [f"{_shown(rows)} for {service} between {window} (time is end to end):"]
        for errored, extent, trace_id, unconsumed in rows[:MAX_TRACES]:
            lines.append(f"{trace_id}  {_ms(extent)}  {'ERROR' if errored else 'ok'}"
                         f"{'  message not consumed' if unconsumed else ''}")
        if len(found) >= ZIPKIN_LIMIT and traces_file is None:
            lines.append(f"Zipkin's limit of {ZIPKIN_LIMIT} traces was reached; narrow the window")
        return "\n".join(lines)

    return get_trace, find_traces


def _shown(rows):
    """Say which of the matches are listed, so the list is not read as a sample of them."""
    total, errored = len(rows), sum(r[0] for r in rows)
    if total <= MAX_TRACES:
        return f"showing all {total} matching traces"
    if not errored:
        return f"showing the {MAX_TRACES} slowest of {total} matching traces"
    if errored >= MAX_TRACES:
        return f"showing the {MAX_TRACES} slowest errored traces of {total} matching traces ({errored} errored)"
    return (f"showing {MAX_TRACES} of {total} matching traces: all {errored} errored, "
            f"then the {MAX_TRACES - errored} slowest of the rest")


def summarise(spans):
    """Text summary of one trace's spans. No I/O."""
    by_id = {s["id"]: s for s in spans}
    parent = {s["id"]: _parent(s, by_id) for s in spans}
    children = {}
    for span in spans:
        if not _is_connection(span):
            children.setdefault(parent[span["id"]], []).append(span)

    work = [s for s in spans if not _is_connection(s)]
    roots = [s for s in spans if parent[s["id"]] is None]
    root = min(roots or spans, key=lambda s: s.get("timestamp", 0))
    unconsumed = _unconsumed(spans)
    extent = _ms(_extent(spans))
    lines = [f"trace {spans[0]['traceId']}: request {_ms(root.get('duration', 0))}, "
             f"end to end {'at least ' + extent if unconsumed else extent}, {len(spans)} spans",
             "path: " + _path(work, by_id, parent, root)]
    for span in unconsumed:
        lines.append(f"not consumed: {_service(span)} {span.get('name')} has no matching consume span "
                     "(still waiting, or the consume span was lost)")

    errors = sorted((s for s in spans if _error(s)),
                    key=lambda s: (-_depth(s, parent), s.get("timestamp", 0)))
    if errors:
        lines.append(f"errors, deepest first ({min(MAX_ERRORS, len(errors))} of {len(errors)}):")
        lines += [f"  {_service(s)} {s.get('name')}: {_cut(_error(s), ERROR_LIMIT)}"
                  for s in errors[:MAX_ERRORS]]
    else:
        lines.append("errors: none")

    timed = []  # (microseconds, description): own time of each span, and each wait between spans
    for span in work:
        sql = span.get("tags", {}).get("jdbc.query[0]")
        timed.append((_own_time(span, children.get(span["id"], [])),
                      f"{_service(span)} {span.get('name')}" + (f' "{_cut(sql, SQL_LIMIT)}"' if sql else "")))
    timed += _queue_waits(spans, by_id)
    timed.sort(key=lambda entry: -entry[0])
    lines.append(f"slowest, by own time or queue wait ({min(MAX_SLOWEST, len(timed))} of {len(timed)}):")
    lines += [f"  {number}. {_ms(time)} {what}" for number, (time, what) in enumerate(timed[:MAX_SLOWEST], 1)]

    warnings = _held_connections(spans)
    if warnings:
        lines.append(f"warnings ({min(MAX_WARNINGS, len(warnings))} of {len(warnings)}):")
        lines += [f"  {text}" for text in warnings[:MAX_WARNINGS]]
    return "\n".join(lines)


def _service(span):
    return span.get("localEndpoint", {}).get("serviceName", "unknown")


def _is_connection(span):
    """How long a database connection was held. It overlaps the work done on that connection."""
    return span.get("name") == "connection"


def _hidden(spans):
    """Fault admin calls name the answer, and actuator scrapes are not requests worth reading."""
    text = " ".join(f"{s.get('name', '')} {s.get('tags', {}).get('uri', '')} "
                    f"{s.get('tags', {}).get('http.url', '')}" for s in spans)
    return "/api/admin/faults" in text or all("/actuator" in str(s.get("name", "")) for s in spans)


def _parent(span, by_id):
    """Id of the nearest ancestor that is not a connection span, or None."""
    seen = {span["id"]}
    current = span.get("parentId")
    while current in by_id and current not in seen:
        if not _is_connection(by_id[current]):
            return current
        seen.add(current)
        current = by_id[current].get("parentId")
    return None


def _depth(span, parent):
    depth, seen, current = 0, {span["id"]}, parent[span["id"]]
    while current is not None and current not in seen:
        seen.add(current)
        depth, current = depth + 1, parent[current]
    return depth


def _interval(span):
    start = span.get("timestamp", 0)
    return start, start + span.get("duration", 0)


def _own_time(span, children):
    """Microseconds of the span not covered by any child: overlaps counted once, clipped to the span."""
    start, end = _interval(span)
    covered, reached = 0, start
    for child_start, child_end in sorted(map(_interval, children)):
        child_start, child_end = max(child_start, reached), min(child_end, end)
        if child_end > child_start:
            covered += child_end - child_start
            reached = child_end
    return end - start - covered


def _extent(spans):
    intervals = [_interval(s) for s in spans]
    return max(end for _, end in intervals) - min(start for start, _ in intervals)


def _ms(microseconds):
    return "<1ms" if 0 < microseconds < 1000 else f"{round(microseconds / 1000)}ms"


def _cut(text, limit):
    text = " | ".join(line.strip() for line in str(text).splitlines() if line.strip())
    return text if len(text) <= limit else f"{text[:limit]}... ({limit} of {len(text)} characters)"


def _error(span):
    """Why the span counts as errored, or None. The one test used for flags and lists."""
    tags = span.get("tags", {})
    if tags.get("error") is not None:
        return tags["error"] or "error"
    for name in ("grpc.status_code", "rpc.grpc.status_code"):
        if name in tags and str(tags[name]).upper() not in ("0", "OK"):
            return f"gRPC status {tags[name]}"
    if str(tags.get("otel.status_code", "")).upper() == "ERROR":
        return "error status"
    for name in ("status", "http.status_code", "http.response.status_code"):
        value = str(tags.get(name, ""))
        if value.isdigit() and 500 <= int(value) < 600:
            return f"status {value}"
    return None


def _unconsumed(spans):
    consumed = {s.get("parentId") for s in spans if s.get("kind") == "CONSUMER"}
    return [s for s in spans if s.get("kind") == "PRODUCER" and s["id"] not in consumed]


def _queue_waits(spans, by_id):
    """Time each message sat in Kafka, from the end of its send to the start of processing. No span covers it."""
    waits = []
    for consume in spans:
        send = by_id.get(consume.get("parentId"))
        if consume.get("kind") != "CONSUMER" or send is None or send.get("kind") != "PRODUCER":
            continue
        wait = consume.get("timestamp", 0) - _interval(send)[1]
        if wait >= 1000:  # under 1ms is not a wait, and processing can start before the send is acknowledged
            waits.append((wait, f"{_service(consume)} queue wait in Kafka before {consume.get('name')} (no span)"))
    return waits


def _path(work, by_id, parent, root):
    edges = []
    for span in sorted(work, key=lambda s: s.get("timestamp", 0)):
        above = by_id.get(parent[span["id"]])
        if above is None or _service(above) == _service(span):
            continue
        tags = span.get("tags", {})
        if span.get("kind") == "CONSUMER":
            how = "Kafka"
        elif any(name.startswith(("grpc.", "rpc.")) for name in tags):
            how = "gRPC"
        else:
            how = "HTTP"
        edge = f"{_service(above)} -> {_service(span)} ({how})"
        if edge not in edges:
            edges.append(edge)
    return "; ".join(edges) or _service(root)


def _held_connections(spans):
    """A connection that stays open during a slow remote call can exhaust the pool under load."""
    warnings = []
    calls = [s for s in spans if s.get("kind") == "CLIENT"
             and (str(s.get("name", "")).startswith("http ")
                  or any(n.startswith(("grpc.", "rpc.")) for n in s.get("tags", {})))]
    for held in filter(_is_connection, spans):
        held_start, held_end = _interval(held)
        for call in calls:
            call_start, call_end = _interval(call)
            if _service(call) != _service(held) or min(held_end, call_end) - max(held_start, call_start) < HELD_MS * 1000:
                continue
            callee = next((_service(s) for s in spans if s.get("parentId") == call["id"]), None)
            warnings.append(f"{_service(held)} held a database connection for {_ms(held_end - held_start)} "
                            f"across its {_ms(call_end - call_start)} call"
                            f"{' to ' + callee if callee else ''}; under load this can exhaust the pool")
    return warnings
