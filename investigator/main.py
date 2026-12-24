"""Investigator: consumes alert messages from Kafka and handles the firing ones.

Run: investigator/.venv/bin/python investigator/main.py
Env: OPENAI_API_KEY, OPENAI_MODEL, KAFKA_BOOTSTRAP (default localhost:9092), ALERTS_TOPIC (default alerts)
"""
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import openai
from confluent_kafka import Consumer

from llm import MODEL, diagnose
from prompt import INSTRUCTIONS, build_input

TOPIC = os.environ.get("ALERTS_TOPIC", "alerts")
BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")

RUNS = Path(__file__).with_name("runs.jsonl")

log = logging.getLogger("investigator")


def parse(value):
    """Return the alert as a dict, or None (after logging why) if the value is unusable."""
    try:
        alert = json.loads(value)
    except (TypeError, ValueError) as e:  # TypeError: the message has no value
        log.error("skipping unparseable message: %s; value=%r", e, value)
        return None
    if not isinstance(alert, dict):
        log.error("skipping message that is not a JSON object: value=%r", value)
        return None
    return alert


def record(alert, response=None, error=None):
    run = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": MODEL,
        "alert": alert,
        "instructions": INSTRUCTIONS,
        "response": response,
        "error": error,
    }
    with RUNS.open("a") as f:
        f.write(json.dumps(run) + "\n")


def handle(alert):
    if alert.get("status") != "firing":
        log.info("skipped alert_id=%s status=%s", alert.get("alert_id"), alert.get("status"))
        return
    log.info("alert_id=%s alertname=%s service=%s",
             alert.get("alert_id"), alert.get("alertname"), alert.get("service"))
    try:
        response = diagnose(INSTRUCTIONS, build_input(alert))
    except openai.OpenAIError as e:
        log.error("diagnosis failed for alert_id=%s: %s", alert.get("alert_id"), e)
        record(alert, error=f"{type(e).__name__}: {e}")
        return
    print(response, flush=True)
    record(alert, response)


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    consumer = Consumer({
        "bootstrap.servers": BOOTSTRAP,
        "group.id": "investigator",
        "auto.offset.reset": "earliest",
        "enable.auto.commit": False,
    })
    consumer.subscribe([TOPIC])
    log.info("consuming %s from %s", TOPIC, BOOTSTRAP)
    try:
        while True:
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                log.error("consumer error: %s", msg.error())
                continue
            alert = parse(msg.value())
            if alert is not None:
                handle(alert)
            time.sleep(20)  # TEMPORARY: crash test
            # Commit after handling: a crash in between repeats the alert instead of losing it.
            consumer.commit(message=msg, asynchronous=False)
    except KeyboardInterrupt:
        pass
    finally:
        consumer.close()


if __name__ == "__main__":
    main()
