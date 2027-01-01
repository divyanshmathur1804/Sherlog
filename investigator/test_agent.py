"""Run: python3 -m unittest discover investigator"""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from agent import run_agent, save_run
from report import CATEGORIES, check_report

INCIDENT = Path(__file__).resolve().parent.parent / "evals/incidents/001-inventory-500"
ALERT = {"alertname": "HighErrorRate", "service": "orders"}
REASONING = SimpleNamespace(type="reasoning", id="r1")
ERRORS = {"service": "orders", "level": "ERROR"}


def call(call_id, name="search_logs", **arguments):
    return SimpleNamespace(type="function_call", call_id=call_id, name=name, arguments=json.dumps(arguments))


def reply(*output, text="", status="completed"):
    return SimpleNamespace(output=list(output), output_text=text, status=status)


class FakeClient:
    """Plays back replies, repeating the last one, and keeps what each model call was sent."""

    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.responses = self

    def create(self, **request):
        self.requests.append({**request, "input": list(request["input"])})
        return self.replies[min(len(self.requests), len(self.replies)) - 1]


def outputs(request):
    return [i for i in request["input"] if isinstance(i, dict) and i.get("type") == "function_call_output"]


def report(call_id, *ids, **changes):
    fields = {"root_cause": "reserve fails", "service": "inventory", "category": "errors (request failure)",
              "confidence": "high", "claims": [{"claim": "it fails", "evidence_ids": list(ids)}],
              "suggested_action": "look at inventory", "root_cause_evidence_ids": list(ids),
              "started_at": "2026-12-29T06:07:06Z", "affected": ["orders"], **changes}
    return call(call_id, "submit_report", **fields)


class AgentTests(unittest.TestCase):
    def test_a_tool_call_then_a_report(self):
        first = call("c1", **ERRORS)
        client = FakeClient(reply(REASONING, first), reply(report("r", "E1")))
        result = run_agent(client, "m", ALERT, INCIDENT)
        self.assertEqual((result["stopped"], result["steps"], result["report"]["service"]),
                         ("reported", 2, "inventory"))
        self.assertEqual(client.requests[1]["input"][1:3], [REASONING, first])  # the whole output goes back
        [output] = outputs(client.requests[1])
        self.assertTrue(output["output"].startswith("[E1]\n{"))
        self.assertIn('"matched_lines": 190', output["output"])
        self.assertEqual([(c["step"], c["id"], c["name"]) for c in result["calls"]],
                         [(1, "E1", "search_logs"), (2, None, "submit_report")])
        self.assertNotIn("tool_choice", client.requests[0])

    def test_a_bad_id_is_rejected_and_then_corrected(self):
        client = FakeClient(reply(call("c1", **ERRORS)), reply(report("r1", "E1", "E9")), reply(report("r2", "E1")))
        result = run_agent(client, "m", ALERT, INCIDENT)
        rejection = outputs(client.requests[2])[-1]["output"]
        self.assertIn("claim 1 cites E9", rejection)
        self.assertNotIn("cites E1,", rejection)
        self.assertEqual((result["stopped"], result["report"]["claims"][0]["evidence_ids"]), ("reported", ["E1"]))
        self.assertEqual(list(result["evidence"]), ["E1"])  # reports are not evidence

    def test_an_id_from_the_same_response_is_rejected(self):
        client = FakeClient(reply(call("c1", **ERRORS), report("r1", "E1")), reply(report("r2", "E1")))
        result = run_agent(client, "m", ALERT, INCIDENT)
        self.assertIn("issued in this same response", result["calls"][1]["rejected"])
        self.assertEqual((result["stopped"], result["steps"]), ("reported", 2))

    def test_claims_need_ids_and_fields_need_allowed_values(self):
        client = FakeClient(reply(call("c1", **ERRORS)), reply(report("r1")),
                            reply(report("r2", "E1", claims=[], confidence="certain")), reply(report("r3", "E1")))
        rejected = [c["rejected"] for c in run_agent(client, "m", ALERT, INCIDENT)["calls"] if "rejected" in c]
        self.assertIn("claim 1 has no evidence_ids", rejected[0])
        self.assertIn("at least one claim", rejected[1])
        self.assertIn("confidence must be one of", rejected[1])

    def test_start_affected_and_root_cause_ids_are_checked(self):
        def problems(**changes):
            fields = json.loads(report("r", "E1", **changes).arguments)
            return "; ".join(check_report(json.dumps(fields), {"E1"})[1])

        for good in (dict(started_at=None), dict(started_at="2026-12-29T06:07:06.780+00:00"),
                     dict(affected=[]), dict(affected=None),
                     dict(service="unknown", root_cause_evidence_ids=[])):
            self.assertEqual(problems(**good), "", good)
        for bad in ("06:07:06", "2026-12-29T06:07:06", "2026-12-29T11:37:06+05:30", "unknown", 5):
            self.assertIn("started_at must be", problems(started_at=bad), bad)
        self.assertIn("affected must be", problems(affected=["billing"]))
        self.assertIn("affected lists other services", problems(affected=["inventory"]))
        self.assertIn("at least one ID", problems(root_cause_evidence_ids=[]))
        self.assertIn("root_cause_evidence_ids cites E9", problems(root_cause_evidence_ids=["E9"]))

    def test_what_was_searched_comes_from_the_calls(self):
        client = FakeClient(reply(call("c1", **ERRORS), call("c2", "get_trace", trace_id="zz")),
                            reply(report("r", "E1", searched="everything")))
        first, failed_call = run_agent(client, "m", ALERT, INCIDENT)["report"]["searched"]
        self.assertEqual((first["id"], first["arguments"], first["matched_lines"]), ("E1", ERRORS, 190))
        self.assertTrue(first["window_start"] and first["window_end"])
        self.assertEqual((failed_call["tool"], failed_call["failed"]), ("get_trace", True))

    def test_a_plain_text_reply_is_recovered(self):
        client = FakeClient(reply(call("c1", **ERRORS)), reply(text="it is inventory"), reply(report("r", "E1")))
        result = run_agent(client, "m", ALERT, INCIDENT)
        self.assertIn("Call submit_report", client.requests[2]["input"][-1]["content"])
        self.assertEqual((result["stopped"], result["steps"]), ("reported", 3))

    def test_the_last_step_forces_the_report_and_an_invalid_one_fails(self):
        client = FakeClient(reply(call("c1", **ERRORS)), reply(report("r", "E9")))
        result = run_agent(client, "m", ALERT, INCIDENT, max_steps=2)
        self.assertEqual(client.requests[1]["tool_choice"], {"type": "function", "name": "submit_report"})
        self.assertEqual((result["stopped"], result["report"], result["steps"]), ("failed", None, 2))
        self.assertIn("cites E9", result["failure"])

    def test_a_model_that_never_reports_fails(self):
        for last in (reply(call("c", service="orders")), reply(text="", status="incomplete")):
            client = FakeClient(last)
            result = run_agent(client, "m", ALERT, INCIDENT, max_steps=3)
            self.assertEqual((len(client.requests), result["stopped"], result["report"]), (3, "failed", None))

    def test_every_id_the_model_saw_is_unique_and_saved(self):
        client = FakeClient(reply(call("c1", **ERRORS), call("c2", **ERRORS)),
                            reply(call("c3", "no_such_tool"), call("c4", "get_trace", trace_id="zz"),
                                  call("c5", "recent_deploys", service="orders", before="2000-01-01T00:00:00Z")),
                            reply(report("r", "E3")))
        with tempfile.TemporaryDirectory() as folder:
            save_run(run_agent(client, "m", ALERT, INCIDENT), Path(folder) / "runs.jsonl", model="m")
            saved = json.loads((Path(folder) / "runs.jsonl").read_text())
        seen = {o["output"].split("]")[0][1:]: o["output"] for o in outputs(client.requests[-1])
                if o["output"].startswith("[E")}
        self.assertEqual(list(seen), ["E1", "E2", "E3"])  # same call twice differs; failed calls get none
        self.assertEqual(set(saved["evidence"]), set(seen))
        for evidence_id, text in seen.items():
            self.assertEqual(f"[{evidence_id}]\n{saved['evidence'][evidence_id]['output']}", text)
        self.assertIn("no deploys", saved["evidence"]["E3"]["output"])  # finding nothing is evidence
        self.assertEqual([c["id"] for c in saved["calls"]], ["E1", "E2", None, None, "E3", None])

    def test_every_truth_category_can_be_reported(self):
        for truth in INCIDENT.parent.glob("*/truth.json"):
            self.assertIn(json.loads(truth.read_text())["category"], CATEGORIES, truth.parent.name)

    def test_nothing_sent_to_the_model_names_the_incident(self):
        client = FakeClient(reply(text="done"))
        run_agent(client, "m", ALERT, INCIDENT, max_steps=2)
        self.assertNotIn(INCIDENT.name, repr(client.requests))


if __name__ == "__main__":
    unittest.main()
