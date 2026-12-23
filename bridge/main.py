"""Alert bridge: Alertmanager webhook -> alert messages on Kafka.

POST /alerts takes an Alertmanager webhook body, builds one message per alert in the
Sherlog alert format, and produces each to the `alerts` topic keyed by alert_id.

Run: bridge/.venv/bin/python bridge/main.py   (port 5001)
Env: KAFKA_BOOTSTRAP (default localhost:9092), ALERTS_TOPIC (default alerts)
"""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

from confluent_kafka import Producer

PORT = 5001
TOPIC = os.environ.get("ALERTS_TOPIC", "alerts")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
WINDOW = timedelta(minutes=1)
# Labels that get their own field; anything else goes into `labels`.
TOP_LEVEL_LABELS = ("alertname", "category", "service", "severity")

producer = Producer({"bootstrap.servers": BOOTSTRAP})


def parse_ts(s):
    # Alertmanager sends nanosecond precision ("...:37.123456789Z"); keep whole seconds.
    s = re.sub(r"\.\d+", "", s)
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def fmt_ts(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def number(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def reshape(alert):
    labels = alert.get("labels", {})
    ann = alert.get("annotations", {})
    started = parse_ts(alert["startsAt"])
    return {
        "alert_id": alert["fingerprint"],
        "status": alert["status"],
        "alertname": labels.get("alertname"),
        "category": labels.get("category"),
        "service": labels.get("service"),
        "severity": labels.get("severity"),
        "started_at": fmt_ts(started),
        "window_start": fmt_ts(started - WINDOW),
        "window_end": fmt_ts(started),
        "observed_value": number(ann.get("observed_value")),
        "threshold": number(ann.get("threshold")),
        "summary": ann.get("summary"),
        "description": ann.get("description"),
        "labels": {k: v for k, v in labels.items() if k not in TOP_LEVEL_LABELS},
        "source_expr": ann.get("source_expr"),
    }


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/alerts":
            self.send_error(404)
            return
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            body = json.loads(raw)
            messages = [reshape(a) for a in body.get("alerts", [])]
        except (json.JSONDecodeError, KeyError, ValueError) as e:
            print(f"bad webhook body: {e!r}", flush=True)
            self.send_error(400)
            return

        failures = []

        def on_delivery(err, _msg):
            if err:
                failures.append(err)

        for m in messages:
            print(json.dumps(m, indent=2), flush=True)
            producer.produce(TOPIC, key=m["alert_id"], value=json.dumps(m), on_delivery=on_delivery)
        remaining = producer.flush(10)

        if failures or remaining:
            # Non-2xx makes Alertmanager retry the notification.
            print(f"kafka delivery failed: {failures or remaining} undelivered", flush=True)
            self.send_error(502)
            return
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass  # keep the terminal for alert messages


if __name__ == "__main__":
    print(f"bridge listening on :{PORT}, producing to {BOOTSTRAP} topic {TOPIC}", flush=True)
    HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
