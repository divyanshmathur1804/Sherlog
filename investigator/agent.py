"""The agent loop: let the model call tools until it answers or runs out of steps.

Run on a recorded incident: investigator/.venv/bin/python investigator/agent.py <incident folder>
It uses the first alert in the folder's alert.json and appends the result to agent_runs.jsonl.
Env: OPENAI_API_KEY, OPENAI_MODEL, as for llm.py
"""
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

from agent_prompt import INSTRUCTIONS
from prompt import build_input
from report import NAME as REPORT
from report import SCHEMA as REPORT_SCHEMA
from report import check_report
from tools import dispatch, failed, make_tools

RUNS = Path(__file__).with_name("agent_runs.jsonl")

# Which tool outputs and report format a saved run saw. v4a added started_at, affected, IDs for the root
# cause and what was searched. v3 added the definition of category, after v2 runs had been seen. v1 runs are in agent_runs-v1.jsonl.
SETUP = "v4a"
REMINDER = f"Plain text is not read. Call {REPORT} with your findings, or a tool if you need more evidence."

log = logging.getLogger("investigator")


def run_agent(client, model, alert, incident_dir, max_steps=8):
    """Investigate one alert until the model submits a valid report. One step is one model call.

    Returns {"report", "stopped", "failure", "steps", "calls", "evidence"}. stopped is "reported", or
    "failed" with report None and failure saying why. calls lists every tool call, in order. evidence
    maps E1, E2, ... to what each successful tool call returned; failed calls and reports get no ID.
    """
    schemas, functions = make_tools(incident_dir)
    instructions = INSTRUCTIONS.format(max_steps=max_steps)
    items = [{"role": "user", "content": build_input(alert)}]
    calls, evidence = [], {}
    report, failure = None, None

    for step in range(1, max_steps + 1):
        forced = {"tool_choice": {"type": "function", "name": REPORT}} if step == max_steps else {}
        response = client.responses.create(model=model, instructions=instructions, input=items,
                                           tools=[*schemas, REPORT_SCHEMA], **forced)
        items += response.output  # everything, reasoning items included: the API needs them back
        requested = [item for item in response.output if item.type == "function_call"]
        if not requested:
            failure = "the model replied without calling submit_report"
            log.info("step %s %s", step, failure)
            items.append({"role": "user", "content": REMINDER})
            continue

        seen = set(evidence)  # what the model had read when it wrote this response
        failure = "the model did not call submit_report"
        for call in requested:
            evidence_id = None
            if call.name == REPORT:
                checked, problems = check_report(call.arguments, seen, unseen=set(evidence) - seen)
                if problems:
                    failure = "invalid report: " + "; ".join(problems)
                    output = f"Error: report not accepted. {'; '.join(problems)}. Fix this and call {REPORT} again."
                else:
                    report = report or checked
                    output = "Report accepted."
            else:
                output = dispatch(functions, call.name, call.arguments)
                if not failed(output):
                    evidence_id = f"E{len(evidence) + 1}"
                    evidence[evidence_id] = {"tool": call.name, "arguments": call.arguments, "output": output}
                    output = f"[{evidence_id}]\n{output}"
            items.append({"type": "function_call_output", "call_id": call.call_id, "output": output})
            entry = {"step": step, "id": evidence_id, "name": call.name, "arguments": call.arguments,
                     "output_chars": len(output)}
            if call.name == REPORT and failed(output):
                entry["rejected"] = output
            calls.append(entry)
            log.info("step %s %s %s %s -> %s", step, evidence_id or "-", call.name, call.arguments,
                     entry.get("rejected") or f"{len(output)} chars")
        if report:
            report["searched"] = searched(calls, evidence)
            return {"report": report, "stopped": "reported", "failure": None, "steps": step,
                    "calls": calls, "evidence": evidence}

    return {"report": None, "stopped": "failed", "failure": f"no valid report in {max_steps} steps; {failure}",
            "steps": max_steps, "calls": calls, "evidence": evidence}


def searched(calls, evidence):
    """What the run asked its tools for, from the recorded calls: not the model's account of it.

    It shows what was queried, not what the model took from the results.
    """
    entries = []
    for call in calls:
        if call["name"] == REPORT:
            continue
        entry = {"id": call["id"], "tool": call["name"], "arguments": _given(call["arguments"])}
        if call["id"] is None:
            entry["failed"] = True
        elif call["name"] == "search_logs":
            output = json.loads(evidence[call["id"]]["output"])
            entry.update({k: output[k] for k in ("window_start", "window_end", "matched_lines", "groups_omitted")})
        entries.append(entry)
    return entries


def _given(arguments):
    """The arguments that were set, or the text as sent if it is not an object."""
    try:
        return {k: v for k, v in json.loads(arguments).items() if v is not None}
    except (ValueError, AttributeError):
        return arguments


def save_run(result, path=RUNS, **context):
    """Append one run as a JSON line."""
    with Path(path).open("a") as f:
        f.write(json.dumps({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            **context, **result}) + "\n")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(levelname)s %(message)s")
    log.setLevel(logging.INFO)
    import llm  # here, so that importing run_agent needs no API key

    incident = Path(sys.argv[1])
    alert = json.loads((incident / "alert.json").read_text())[0]
    result = run_agent(llm.client.with_options(timeout=120), llm.MODEL, alert, incident)
    print(json.dumps(result["report"], indent=2) if result["report"] else result["failure"])
    print(f"\n{result['stopped']} after {result['steps']} steps, {len(result['calls'])} tool calls")
    save_run(result, setup=SETUP, model=llm.MODEL, incident=incident.name, alert=alert, instructions=INSTRUCTIONS)


if __name__ == "__main__":
    main()
