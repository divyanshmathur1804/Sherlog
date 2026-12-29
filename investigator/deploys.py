"""recent_deploys: deploy and rollback events from a deploys.jsonl file.

The code picks the file with make_recent_deploys(); the model only picks what to ask about.
"""
import json
import re
from datetime import timedelta
from pathlib import Path

from search_logs import SERVICES, _stamp, _time

UNITS = {"m": "minutes", "h": "hours", "d": "days"}


def make_recent_deploys(deploys_file):
    """Return recent_deploys bound to one deploys.jsonl. It is read on every call, so it can grow."""
    path = Path(deploys_file)

    def recent_deploys(service, before, lookback="24h"):
        """Deploys and rollbacks of a service in the lookback ("30m", "24h", "7d") up to before, newest first."""
        if service not in SERVICES:
            raise ValueError(f"service must be one of {', '.join(SERVICES)}")
        match = re.fullmatch(r"(\d+)([mhd])", str(lookback))
        if not match:
            raise ValueError('lookback must look like "30m", "24h" or "7d"')
        end = _time(before)
        start = end - timedelta(**{UNITS[match[2]]: int(match[1])})

        found, bad = [], 0
        for line in path.read_text().splitlines() if path.exists() else []:
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                when = _time(row["ts"])
                if row["service"] == service and start <= when <= end:
                    found.append((when, row))
            except (ValueError, KeyError, TypeError):
                bad += 1

        window = f"{_stamp(start, 'seconds')} and {_stamp(end, 'seconds')}"
        if not path.exists():
            lines = [f"no deploy history: {path.name} does not exist"]
        elif not found:
            lines = [f"no deploys of {service} between {window}"]
        else:
            lines = [f"{len(found)} deploy events for {service} between {window}, newest first:"]
            # Reversed first, so events in the same second keep the later line on top.
            lines += [f"{row['ts']} {row.get('kind')} {row.get('previousVersion')} -> {row.get('version')}: "
                      f"{row.get('summary')}"
                      for _, row in sorted(reversed(found), key=lambda f: f[0], reverse=True)]
        if bad:
            lines.append(f"{bad} unreadable lines skipped")
        return "\n".join(lines)

    return recent_deploys
