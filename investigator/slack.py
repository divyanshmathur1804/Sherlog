"""Post a diagnosis to Slack through an incoming webhook.

Env: SLACK_WEBHOOK_URL, which can be set in investigator/.env; an exported variable takes precedence.
"""
import http.client
import json
import logging
import os
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

import certifi
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

TIMEOUT = 10  # seconds
ATTEMPTS = 3
# Waiting happens inside the Kafka poll loop, which must poll again within max.poll.interval.ms (5 minutes).
MAX_WAIT = 60  # seconds

log = logging.getLogger("investigator")


def escape(value):
    # Slack reads <...> as links and mentions (<!channel> pings everyone), and neither
    # the alert nor the model's answer should be able to do that.
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def post_diagnosis(alert, answer):
    """Send one message. Returns True if Slack accepted it; logs and returns False if not."""
    def field(name):
        return escape(alert.get(name) or "unknown")

    # The model writes Markdown; Slack's bold is a single asterisk.
    answer = re.sub(r"\*\*(.+?)\*\*", r"*\1*", escape(answer))
    text = (
        f"*{field('alertname')}* on *{field('service')}*\n"
        f"Alert ID: `{field('alert_id')}`\n"
        f"Started: {field('started_at')}\n"
        f"Summary: {field('summary')}\n\n"
        f"{answer}"
    )
    return send(text, alert.get("alert_id"))


def send(text, alert_id):
    # The webhook URL is a secret, and some of these errors quote it, so it is never logged.
    try:
        request = urllib.request.Request(
            os.environ["SLACK_WEBHOOK_URL"],
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
    except (KeyError, ValueError):
        log.error("slack post failed for alert_id=%s: SLACK_WEBHOOK_URL is missing or not a URL", alert_id)
        return False
    # python.org builds of Python on macOS have no root certificates of their own.
    context = ssl.create_default_context(cafile=certifi.where())

    for attempt in range(1, ATTEMPTS + 1):
        wait = 2 ** (attempt - 1)
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT, context=context):
                return True
        except urllib.error.HTTPError as e:
            reason = f"HTTP {e.code}"
            if e.code == 429:
                retry_after = e.headers.get("Retry-After", "")
                if retry_after.isdigit():
                    wait = int(retry_after)
            elif e.code < 500:
                break  # a wrong or revoked URL: retrying cannot help
        except (OSError, http.client.HTTPException, ValueError) as e:
            reason = type(e).__name__
        if attempt == ATTEMPTS or wait > MAX_WAIT:
            break
        log.warning("slack post failed for alert_id=%s (%s), retrying in %ss", alert_id, reason, wait)
        time.sleep(wait)

    log.error("giving up on slack post for alert_id=%s: %s", alert_id, reason)
    return False
