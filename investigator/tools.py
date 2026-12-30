"""Tool registry and dispatcher for the investigator.

make_tools() gives the schemas to send to OpenAI and the functions behind them; dispatch() runs one
of the model's calls. The code picks the incident folder, so no tool has a parameter for it.
"""
import inspect
import json
import logging
from pathlib import Path

from deploys import make_recent_deploys
from search_logs import FILTER_LEVELS, SERVICES, make_search_logs
from traces import make_trace_tools

log = logging.getLogger("investigator")


def _string(description, optional=False, choices=None):
    schema = {"type": ["string", "null"] if optional else "string", "description": description}
    if choices:
        schema["enum"] = [*choices, None] if optional else list(choices)
    return schema


def _tool(name, description, **properties):
    # Strict mode wants every property required; optional ones accept null instead.
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
        "strict": True,
    }


TIME = "ISO 8601 time in UTC, e.g. 2030-01-31T14:05:00Z."

SCHEMAS = [
    _tool(
        "search_logs",
        "Search the services' logs. Returns matching lines as groups of similar lines, most severe first: "
        "the message, exception type, where in the code it was raised, how many, counts over time, "
        "durations where the lines record them, and example trace ids. Use it to see what a service "
        "reported and when that changed, and to find trace ids. Counts in the first and last time bucket "
        "may cover only part of the bucket. Counts are only for window_start to window_end. The recorded logs "
        "run from logs_start to logs_end, so finding nothing before logs_start says nothing about that time.",
        service=_string("Service to search. null searches all.", optional=True, choices=SERVICES),
        level=_string("Minimum level: WARN also returns ERROR. null returns every level.",
                      optional=True, choices=FILTER_LEVELS),
        contains=_string("Only lines with this text in the message, exception type or exception message "
                         "(case-insensitive). null for no text filter.", optional=True),
        trace_id=_string("Only the lines of one request. null for all requests.", optional=True),
        start=_string(TIME + " null starts at the first line.", optional=True),
        end=_string(TIME + " null ends at the last line.", optional=True),
        max_groups={"type": ["integer", "null"], "description": "Most groups to return, at least 1. null for 10."},
    ),
    _tool(
        "get_trace",
        "Summarise one request across services, by trace id: total time, which service called which, "
        "failed steps, the steps where most time went, and warnings. Use it on a trace id from "
        "search_logs or find_traces to see where a request failed or spent its time.",
        trace_id=_string("16 or 32 hex characters."),
    ),
    _tool(
        "find_traces",
        "List up to 5 requests that went through a service in a time window, failed ones first and then "
        "the slowest, not a sample of all requests: trace id, duration and whether it failed. Use it to pick requests to open with "
        "get_trace.",
        service=_string("Service the request went through.", choices=SERVICES),
        start=_string(TIME),
        end=_string(TIME),
    ),
    _tool(
        "recent_deploys",
        "List a service's deploys and rollbacks before a given time, newest first, with versions and "
        "change summaries. Use it to check whether the service changed shortly before a problem began.",
        service=_string("Service to look up.", choices=SERVICES),
        before=_string(TIME + " Only events up to this time are listed."),
        lookback=_string('How far back from "before" to look: a number and m, h or d, such as 30m or 7d. '
                         "null for 24h.", optional=True),
    ),
]


def make_tools(incident_dir):
    """Return (schemas, {name: function}) reading only from one incident folder."""
    folder = Path(incident_dir)
    get_trace, find_traces = make_trace_tools(traces_file=folder / "traces.json")
    functions = {
        "search_logs": make_search_logs(folder),
        "get_trace": get_trace,
        "find_traces": find_traces,
        "recent_deploys": make_recent_deploys(folder / "deploys.jsonl"),
    }
    return SCHEMAS, functions


def failed(output):
    """True if a call did not run properly. Finding nothing is not a failure."""
    return output.startswith("Error:")


def dispatch(functions, name, arguments):
    """Run one tool call. Always returns a string; problems come back as text the model can act on."""
    try:
        function = functions.get(name) if isinstance(name, str) else None
        if function is None:
            return f"Error: there is no tool {name!r}. Use one of: {', '.join(functions)}."
        try:
            values = json.loads(arguments)
        except (TypeError, ValueError) as e:
            return f"Error: the arguments for {name} are not valid JSON ({e}). Send one JSON object."
        if not isinstance(values, dict):
            return f"Error: the arguments for {name} must be a JSON object, not {arguments!r}."
        # null means "not given", so the function's own default applies.
        values = {key: value for key, value in values.items() if value is not None}
        wrong = _wrong_types(name, values)
        if wrong:
            return f"Error: wrong argument type for {name}: {wrong}."
        signature = inspect.signature(function)
        try:
            signature.bind(**values)
        except TypeError as e:
            unknown = [key for key in values if key not in signature.parameters]
            extra = f"; unknown: {', '.join(unknown)}" if unknown else ""
            return f"Error: wrong arguments for {name}: {e}{extra}. It takes {', '.join(signature.parameters)}."
        result = function(**values)
        return result if isinstance(result, str) else json.dumps(result)
    # Both are ValueErrors, but they mean the data is broken, not the arguments. Keep them first.
    except (json.JSONDecodeError, UnicodeError) as e:
        return _failed(name, e)
    except ValueError as e:  # a value the tool would not accept
        return f"Error: {name} rejected the arguments: {e}"
    except Exception as e:
        return _failed(name, e)


def _wrong_types(name, values):
    """What is mistyped according to the tool's schema, so a TypeError inside a tool is never blamed on it."""
    properties = next((s["parameters"]["properties"] for s in SCHEMAS if s["name"] == name), {})
    kinds = {"string": str, "integer": int}
    wrong = []
    for key, value in values.items():
        if key in properties:
            expected = properties[key]["type"]
            expected = expected[0] if isinstance(expected, list) else expected
            if not isinstance(value, kinds[expected]) or isinstance(value, bool):
                wrong.append(f"{key} must be of type {expected}")
    return ", ".join(wrong)


def _failed(name, error):
    # The text of these errors can hold file paths, and the folder name gives away the answer.
    log.error("tool %s failed", name, exc_info=error)
    return (f"Error: {name} failed ({type(error).__name__}). This is not something different arguments "
            "are likely to fix; try another tool.")
