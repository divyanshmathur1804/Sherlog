"""Run: python3 -m unittest discover investigator"""
import inspect
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools import dispatch, make_tools

INCIDENT = Path(__file__).resolve().parent.parent / "evals/incidents/001-inventory-500"
NULLS = {"service": None, "level": None, "contains": None, "trace_id": None, "start": None,
         "end": None, "max_groups": None}


class ToolTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemas, cls.functions = make_tools(INCIDENT)

    def call(self, name, arguments):
        return dispatch(self.functions, name, arguments if isinstance(arguments, str) else json.dumps(arguments))

    def test_schemas_are_strict_and_match_the_functions(self):
        self.assertEqual({s["name"] for s in self.schemas}, set(self.functions))
        for schema in self.schemas:
            parameters = schema["parameters"]
            self.assertTrue(schema["strict"])
            self.assertFalse(parameters["additionalProperties"])
            self.assertEqual(parameters["required"], list(parameters["properties"]))
            self.assertEqual(list(parameters["properties"]),
                             list(inspect.signature(self.functions[schema["name"]]).parameters))

    def test_good_search_logs_call_with_nulls(self):
        result = json.loads(self.call("search_logs", {**NULLS, "service": "orders", "level": "ERROR"}))
        self.assertEqual(result["matched_lines"], 190)

    def test_unknown_tool(self):
        self.assertIn("Use one of: search_logs", self.call("restart_service", "{}"))
        self.assertIn("no tool", dispatch(self.functions, ["x"], "{}"))

    def test_arguments_that_are_not_a_json_object(self):
        self.assertIn("not valid JSON", self.call("get_trace", "{not json"))
        self.assertIn("not valid JSON", dispatch(self.functions, "get_trace", None))
        self.assertIn("must be a JSON object", self.call("get_trace", "[1]"))

    def test_wrong_and_missing_arguments(self):
        self.assertIn("trace_id", self.call("get_trace", {}))
        self.assertIn("trace_id", self.call("get_trace", {"trace_id": None}))
        self.assertIn("unknown: id", self.call("get_trace", {"id": "a"}))
        self.assertIn("unknown: verbose", self.call("get_trace", {"trace_id": "a", "verbose": True}))

    def test_tool_value_errors_are_passed_on(self):
        bad = {"service": "orders", "before": "2030-01-01T00:00:00Z", "lookback": "a week"}
        self.assertIn('lookback must look like "30m"', self.call("recent_deploys", bad))
        self.assertIn("max_groups must be of type integer", self.call("search_logs", {"max_groups": "ten"}))

    def test_other_failures_do_not_leak_paths(self):
        def broken():
            raise FileNotFoundError(str(INCIDENT))

        with self.assertLogs("investigator", "ERROR"):
            text = dispatch({"broken": broken}, "broken", "{}")
        self.assertIn("FileNotFoundError", text)
        self.assertNotIn(INCIDENT.name, text)

    def test_broken_data_is_not_blamed_on_the_arguments(self):
        for error in (json.JSONDecodeError("bad", "x", 0), UnicodeDecodeError("utf-8", b"x", 0, 1, "bad"),
                      TypeError("bad"), KeyError("ts")):
            def broken():
                raise error

            with self.assertLogs("investigator", "ERROR"):
                text = dispatch({"broken": broken}, "broken", "{}")
            self.assertIn(f"failed ({type(error).__name__})", text)
            self.assertNotIn("rejected", text)

    def test_successful_output_does_not_name_the_answer(self):
        window = {"start": "2000-01-01T00:00:00Z", "end": "2100-01-01T00:00:00Z"}
        folders = [f for f in sorted(INCIDENT.parent.iterdir()) if f.is_dir()]
        banned = [f.name for f in folders] + [str(INCIDENT.parents[2]), "evals/", "incidents", "truth.json",
                                              "notes.md", "pg_sleep", "INJECTED", "/admin/faults",
                                              "slow-db", "slow-processing", "reserve-failure", "memory-leak"]
        for folder in folders:
            _, functions = make_tools(folder)
            calls = []
            trace_ids = [t[0]["traceId"] for t in json.loads((folder / "traces.json").read_text())]
            for service in ("orders", "payments", "inventory"):
                calls += [("search_logs", {"service": service}), ("search_logs", {"service": service, "level": "ERROR"}),
                          ("find_traces", {"service": service, **window}),
                          ("recent_deploys", {"service": service, "before": window["end"], "lookback": "40000d"})]
            calls.append(("search_logs", {}))
            calls += [("get_trace", {"trace_id": i}) for i in trace_ids]
            calls += [("search_logs", {"trace_id": i}) for i in trace_ids[::20]]
            for name, arguments in calls:
                text = dispatch(functions, name, json.dumps(arguments))
                self.assertFalse(text.startswith("Error"), text)
                for word in banned:
                    self.assertNotIn(word.lower(), text.lower(), f"{folder.name} {name} {arguments}")

    def test_no_tool_reads_the_answer_files(self):
        with tempfile.TemporaryDirectory() as folder:
            copy = Path(folder) / "incident"
            shutil.copytree(INCIDENT, copy)
            for name in ("notes.md", "truth.json", "summary.md", "summary-v1.md", "alert.json"):
                (copy / name).write_text("SENTINEL")
            _, functions = make_tools(copy)
            window = {"start": "2000-01-01T00:00:00Z", "end": "2100-01-01T00:00:00Z"}
            calls = [("search_logs", {}), ("search_logs", {"contains": "SENTINEL"}),
                     ("find_traces", {"service": "orders", **window}),
                     ("get_trace", {"trace_id": "6b334e0a7fc9472c6bfb104b3079807c"}),
                     ("recent_deploys", {"service": "orders", "before": window["end"], "lookback": "40000d"})]
            for name, arguments in calls:
                text = dispatch(functions, name, json.dumps(arguments))
                self.assertFalse(text.startswith("Error"), text)
                self.assertNotIn("SENTINEL", text)


if __name__ == "__main__":
    unittest.main()
