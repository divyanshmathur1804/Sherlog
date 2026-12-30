"""Run: python3 -m unittest discover investigator"""
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

from deploys import make_recent_deploys
from traces import _own_time, make_trace_tools, summarise

HERE = Path(__file__).resolve().parent
INCIDENTS = HERE.parent / "evals/incidents"
TRACE = "0" * 16
WINDOW = ("1970-01-01T00:00:00Z", "1970-01-02T00:00:00Z")


def span(id, start, ms, service="orders", name="work", parent=None, kind="CLIENT", trace=TRACE, **tags):
    return {"traceId": trace, "id": id, "parentId": parent, "name": name, "kind": kind,
            "timestamp": 1_000_000 + start * 1000, "duration": ms * 1000,
            "localEndpoint": {"serviceName": service}, "tags": tags}


def tools(traces):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "traces.json"
        path.write_text(json.dumps(traces))
        return make_trace_tools(traces_file=path)  # read now, so the folder can go


class SummariseTests(unittest.TestCase):
    def test_the_saved_order_trace(self):
        text = summarise(json.loads((HERE / "fixtures/order_trace.json").read_text()))
        self.assertIn("orders -> inventory (HTTP); orders -> payments (Kafka)", text)
        self.assertIn("errors: none", text)
        self.assertNotIn(" connection", text.split("slowest")[1])

    def test_own_time_counts_overlap_once_and_ignores_time_outside_the_parent(self):
        children = [span("b", 10, 60), span("c", 20, 60), span("d", 90, 500)]
        self.assertEqual(_own_time(span("a", 0, 100), children), 20_000)  # 100 - (10..80) - (90..100)

    def test_connection_spans_are_skipped_and_their_children_move_up(self):
        text = summarise([span("a", 0, 100, name="request"),
                          span("c", 0, 100, name="connection", parent="a"),
                          span("q", 0, 70, name="query", parent="c")])
        self.assertIn("(2 of 2)", text)
        self.assertIn("30ms orders request", text)

    def test_errored_spans_http_and_grpc(self):
        text = summarise([span("a", 0, 50, status="502"),
                          span("g", 1, 20, parent="a", **{"grpc.status_code": "14"}),
                          span("o", 1, 20, parent="a", **{"grpc.status_code": "OK"}),
                          span("e", 2, 5, parent="g", error="ERROR: duplicate key\n  Detail: Key (id)=(1) exists.")])
        self.assertIn("errors, deepest first (3 of 3)", text)
        self.assertIn("gRPC status 14", text)
        self.assertIn("duplicate key | Detail: Key (id)=(1) exists.", text)

    def test_cut_lists_and_long_errors_say_so(self):
        text = summarise([span(str(i), i, 1, error="x" * 700) for i in range(7)])
        self.assertIn("(5 of 7)", text)
        self.assertIn("(3 of 7)", text)
        self.assertIn("(600 of 700 characters)", text)

    def test_a_message_without_a_consume_span_is_reported(self):
        send = span("p", 1, 2, name="orders-topic send", parent="a", kind="PRODUCER")
        text = summarise([span("a", 0, 10), send])
        self.assertIn("at least 10ms", text)
        self.assertIn("not consumed: orders orders-topic send", text)
        done = summarise([span("a", 0, 10), send, span("k", 500, 5, "payments", parent="p", kind="CONSUMER")])
        self.assertNotIn("not consumed", done)

    def test_time_waiting_in_kafka_is_ranked_with_the_spans(self):
        text = summarise([span("a", 0, 13),
                          span("p", 1, 2, name="orders-topic send", parent="a", kind="PRODUCER"),
                          span("k", 48_003, 10_000, "payments", name="orders-topic process", parent="p",
                               kind="CONSUMER")])
        self.assertIn("1. 48000ms payments queue wait in Kafka before orders-topic process (no span)", text)
        self.assertIn("2. 10000ms payments orders-topic process", text)

    def test_connection_held_across_a_slow_call_is_a_warning(self):
        text = make_trace_tools(traces_file=INCIDENTS / "003-inventory-slow-db/traces.json")[0](
            "6b3387c7e8f54d19f74afdfc371143d7")
        self.assertIn("errors: none", text)
        self.assertIn('1. 3010ms inventory query "select check_stock_ledger(?)"', text)
        self.assertIn("orders held a database connection for 3028ms across its 3024ms call to inventory", text)


class TraceToolTests(unittest.TestCase):
    def test_unknown_and_malformed_ids_give_a_message(self):
        get_trace, _ = tools([[span("a", 0, 1)]])
        self.assertIn("no trace with id", get_trace("f" * 32))
        self.assertIn("no trace with id", get_trace("../../etc"))

    def test_zipkin_rejecting_an_id_means_unknown(self):
        get_trace, _ = make_trace_tools()
        for code in (400, 404):
            error = urllib.error.HTTPError("url", code, "no", {}, None)
            with patch("urllib.request.urlopen", side_effect=error):
                self.assertIn("no trace with id", get_trace("0" * 32))

    def test_zipkin_down_gives_a_message(self):
        get_trace, find_traces = make_trace_tools(zipkin_url="http://localhost:1")
        self.assertIn("not answering", get_trace("f" * 32))
        self.assertIn("not answering", find_traces("orders", *WINDOW))

    def test_errored_first_then_slowest_at_most_five(self):
        traces = [[span("a", 0, ms, trace=f"{ms:016x}")] for ms in range(1, 8)]
        traces.append([span("a", 0, 1, trace="e" * 16, status="500")])
        traces.append([span("a", 0, 9000, trace="f" * 16, name="http post /api/admin/faults")])
        lines = tools(traces)[1]("orders", *WINDOW).splitlines()
        self.assertTrue(lines[0].startswith("showing 5 of 8 matching traces: all 1 errored, then the 4 slowest"))
        self.assertEqual([line.split()[0] for line in lines[1:]],
                         ["e" * 16] + [f"{ms:016x}" for ms in (7, 6, 5, 4)])

    def test_empty_result(self):
        _, find_traces = tools([[span("a", 0, 1)]])
        self.assertIn("no traces for payments", find_traces("payments", *WINDOW))
        self.assertIn("no traces for orders", find_traces("orders", "2030-01-01T00:00:00Z", "2030-01-02T00:00:00Z"))


class DeployTests(unittest.TestCase):
    def deploys(self, *rows, **query):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "deploys.jsonl"
            path.write_text("".join(json.dumps(
                {"ts": ts, "service": "payments", "version": v, "previousVersion": "x", "kind": "deploy",
                 "summary": "s"}) + "\n" for ts, v in rows) + "not json\n")
            return make_recent_deploys(path)("payments", "2026-01-02T12:00:00Z", **query)

    def test_newest_first_and_outside_the_window_left_out(self):
        text = self.deploys(("2025-12-01T00:00:00Z", "1.0.0"), ("2026-01-02T10:00:00Z", "1.0.1"),
                            ("2026-01-02T11:00:00Z", "1.0.2"), ("2026-01-03T00:00:00Z", "1.0.3"))
        lines = text.splitlines()
        self.assertIn("-> 1.0.2", lines[1])
        self.assertIn("-> 1.0.1", lines[2])
        self.assertNotIn("1.0.0", text)
        self.assertNotIn("1.0.3", text)
        self.assertIn("1 unreadable lines skipped", text)

    def test_empty_result(self):
        self.assertIn("no deploys of payments", self.deploys(("2025-12-01T00:00:00Z", "1.0.0"), lookback="30m"))


if __name__ == "__main__":
    unittest.main()
