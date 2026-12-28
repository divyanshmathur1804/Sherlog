"""Remember which firings have reached Slack, so each is posted once.

Env: REDIS_URL (default redis://localhost:6379/0), DEDUPE_TTL_SECONDS (default 86400)
The TTL should be longer than Alertmanager's repeat_interval (4h by default).
If Redis is unavailable, alerts are handled anyway: a duplicate is better than a missed alert.
"""
import logging
import os
from pathlib import Path

import redis
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))

TTL = int(os.environ.get("DEDUPE_TTL_SECONDS", "86400"))
client = redis.Redis.from_url(os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
                              socket_connect_timeout=2, socket_timeout=2)

log = logging.getLogger("investigator")


def key(alert):
    # started_at is part of the key, so firing again after a resolve counts as new.
    return f"posted:{alert.get('alert_id')}:{alert.get('started_at')}"


def already_posted(alert):
    try:
        return bool(client.exists(key(alert)))
    except redis.RedisError as e:
        log.warning("dedupe check failed, handling alert anyway: %s", e)
        return False


def mark_posted(alert):
    try:
        client.set(key(alert), 1, ex=TTL)
    except redis.RedisError as e:
        log.warning("dedupe write failed, this alert may be posted again: %s", e)
