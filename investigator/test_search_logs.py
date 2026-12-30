"""Run: python3 -m unittest discover investigator"""
import json
import tempfile
import unittest
from pathlib import Path

from search_logs import make_search_logs

INCIDENTS = Path(__file__).resolve().parent.parent / "evals/incidents"


def line(ts="2026-01-01T00:00:00Z", level="INFO", message="ok", stack=None, **fields):
    row = {"@timestamp": ts, "log": {"level": level, "logger": "com.example.orders.A"}, "message": message, **fields}
    if stack:
        row["error"] = {"type": "java.lang.RuntimeException", "message": "boom " * 100, "stack_trace": stack}
    return json.dumps(row)


def wrapped(cause):
    return ("java.lang.RuntimeException: boom\n"
            "\tat org.example.Lib.call(Lib.java:1)\n"
            "\tat com.example.orders.service.OrderService.create(OrderService.java:42)\n"
            "\tSuppressed: java.io.IOException: close\n"
            "\tCaused by: java.lang.IllegalStateException: suppressed one\n"
            "Caused by: java.lang.IllegalArgumentException: middle\n"
            f"Caused by: {cause}: deepest\n")


class SearchLogsTests(unittest.TestCase):
    def search(self, *lines, **query):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "logs").mkdir()
            (Path(folder) / "logs/orders.log").write_text("".join(text + "\n" for text in lines))
            return make_search_logs(folder)(**query)

    def test_deepest_cause_is_reported_and_splits_groups(self):
        result = self.search(line(level="ERROR", stack=wrapped("java.net.ConnectException")),
                             line(level="ERROR", stack=wrapped("java.net.SocketTimeoutException")))
        self.assertEqual({g["root_cause_type"] for g in result["groups"]},
                         {"ConnectException", "SocketTimeoutException"})
        group = result["groups"][0]
        self.assertEqual(group["app_frame"], "OrderService.create(OrderService.java:42)")
        self.assertEqual(len(group["error_message_example"]), 200)

    def test_unparseable_lines_are_counted_not_fatal(self):
        result = self.search(line(), "not json", '{"message": "no time or level"}', "[]", "")
        self.assertEqual((result["matched_lines"], result["skipped_lines"]), (1, 3))

    def test_level_is_a_floor_and_errors_survive_max_groups(self):
        lines = [line(message="busy")] * 5 + [line(level="WARN", message="careful"),
                                             line(level="ERROR", message="rare")]
        self.assertEqual([g["message"] for g in self.search(*lines, level="WARN")["groups"]], ["rare", "careful"])
        top = self.search(*lines, max_groups=1)
        self.assertEqual((top["groups"][0]["message"], top["groups_omitted"]), ("rare", 2))

    def test_ids_in_messages_group_together_but_status_fields_do_not(self):
        result = self.search(line(message="order 1 failed", upstreamStatus=500),
                             line(message="order 2 failed", upstreamStatus=500),
                             line(message="order 3 failed", upstreamStatus=503))
        self.assertEqual([(g["message"], g["count"]) for g in result["groups"]],
                         [("order <n> failed", 2), ("order <n> failed", 1)])

    def test_trace_id_lists_groups_in_time_order(self):
        result = self.search(line("2026-01-01T00:00:00Z", message="first", traceId="a"),
                             line("2026-01-01T00:00:01Z", level="ERROR", message="second", traceId="a"),
                             line(message="other", traceId="b"), trace_id="a")
        self.assertEqual([g["message"] for g in result["groups"]], ["first", "second"])

    def test_buckets_are_capped_and_empty_ones_have_no_statistics(self):
        for last in ("00:04:59", "00:05:00", "23:59:59"):
            result = self.search(line(durationMs=2), line(f"2026-01-01T{last}Z", durationMs=4))
            group = result["groups"][0]
            self.assertLessEqual(len(group["counts"]), 30)
            self.assertEqual(sum(group["counts"]), 2)
        self.assertIsNone(group["measurements"]["durationMs"]["median"][1])
        long = self.search(line("2025-01-01T00:00:00Z"), line("2026-01-01T00:00:00Z"))
        self.assertLessEqual(len(long["groups"][0]["counts"]), 30)

    def test_example_traces_are_first_latest_and_slowest(self):
        result = self.search(line("2026-01-01T00:00:00Z", traceId="a", durationMs=2),
                             line("2026-01-01T00:00:01Z", traceId="slow", durationMs=900),
                             line("2026-01-01T00:00:02Z", traceId="z", durationMs=3),
                             line("2026-01-01T00:00:03Z", durationMs=999))
        self.assertEqual(result["groups"][0]["example_trace_ids"], {"first": "a", "latest": "z", "slowest": "slow"})
        untimed = self.search(line(traceId="a"))
        self.assertEqual(untimed["groups"][0]["example_trace_ids"], {"first": "a", "latest": "a"})

    def test_window_is_the_time_searched_not_the_bucket_edges(self):
        result = self.search(line("2026-01-01T00:00:08Z"), line("2026-01-01T00:00:23Z"))
        self.assertEqual((result["buckets_start"], result["window_start"], result["window_end"]),
                         ("2026-01-01T00:00:00Z", "2026-01-01T00:00:08.000Z", "2026-01-01T00:00:23.000Z"))

    def test_says_where_the_logs_begin_even_when_nothing_matches(self):
        result = self.search(line("2026-01-01T00:00:08Z"), start="2025-12-31T23:00:00Z", level="ERROR")
        self.assertEqual((result["matched_lines"], result["logs_start"], result["window_start"]),
                         (0, "2026-01-01T00:00:08.000Z", "2026-01-01T00:00:08.000Z"))

    def test_window_outside_the_logs_matches_nothing(self):
        result = self.search(line(), start="2027-01-01T00:00:00Z")
        self.assertEqual((result["matched_lines"], result["groups"]), (0, []))

    def test_bad_arguments_are_rejected(self):
        for query in ({"service": "../truth"}, {"level": "LOUD"}, {"max_groups": 0}, {"start": "noon"}):
            with self.assertRaises(ValueError, msg=query):
                self.search(line(), **query)

    def test_recorded_incident_001(self):
        result = make_search_logs(INCIDENTS / "001-inventory-500")("orders", level="ERROR")
        self.assertEqual(result["matched_lines"], 190)
        [group] = result["groups"]
        self.assertEqual(group["app_frame"], "InventoryClient.reserveStock(InventoryClient.java:33)")
        self.assertIn("Stock reservation failed", group["error_message_example"])
        self.assertIsNone(group["root_cause_type"])
        self.assertEqual(group["counts"], [0] * 6 + [9, 27, 26, 27, 27, 26, 27, 21])

    def test_recorded_incident_002_shows_the_slowdown(self):
        result = make_search_logs(INCIDENTS / "002-payments-lag")("payments", contains="event processed")
        [group] = result["groups"]
        medians = group["measurements"]["durationMs"]["median"]
        medians = [m for m in medians if m is not None]  # None: nothing finished in that bucket
        self.assertLess(medians[0], 100)
        self.assertGreater(medians[-1], 9000)


if __name__ == "__main__":
    unittest.main()
