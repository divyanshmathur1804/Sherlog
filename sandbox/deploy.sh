#!/usr/bin/env bash
# Record a fake deployment: appends one JSON line to deploys.jsonl.
#
#   ./deploy.sh [--rollback] <service> <version|auto> "<summary>"
#
#   version "auto"  deploy:   bump the patch number of the service's last version (first deploy: 1.0.0)
#                   rollback: return to the version the last deploy replaced
#   DEPLOYS_FILE    overrides the output file (default: deploys.jsonl next to this script)
#
# Exit codes: 0 recorded, 1 error, 2 bad usage, 3 nothing to roll back to.
set -euo pipefail

usage() {
	echo 'usage: deploy.sh [--rollback] <service> <version|auto> "<summary>"' >&2
	exit 2
}

kind=deploy
if [[ "${1:-}" == "--rollback" ]]; then
	kind=rollback
	shift
fi
[[ $# -eq 3 ]] || usage
service=$1
version=$2
summary=$3

[[ $service =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "bad service name: $service" >&2; exit 2; }
[[ $version =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "bad version: $version" >&2; exit 2; }

file=${DEPLOYS_FILE:-"$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/deploys.jsonl"}
touch "$file"

# Last event for this service. Matching the whole key/value pair, closing quote included, means
# "payments" does not match "payments-2". A summary cannot match either: its quotes are escaped.
last=$(grep -F "\"service\":\"$service\"" "$file" | tail -n 1 || true)
field() { printf '%s' "$last" | sed -n "s/.*\"$1\":\"\([^\"]*\)\".*/\1/p"; }

previous=$(field version)
[[ -n $previous ]] || previous=none

if [[ $version == auto ]]; then
	if [[ $kind == rollback ]]; then
		last_previous=$(field previousVersion)
		if [[ $(field kind) == rollback || -z $last_previous || $last_previous == none ]]; then
			echo "no deploy of $service to roll back" >&2
			exit 3
		fi
		version=$last_previous
	elif [[ $previous == none ]]; then
		version=1.0.0
	else
		[[ $previous =~ ^([0-9]+)\.([0-9]+)\.([0-9]+)$ ]] \
			|| { echo "cannot auto-bump '$previous'; give an explicit version" >&2; exit 1; }
		version="${BASH_REMATCH[1]}.${BASH_REMATCH[2]}.$((BASH_REMATCH[3] + 1))"
	fi
fi

# Make the summary safe inside a JSON string: escape backslash first, then quote, flatten whitespace.
esc=${summary//\\/\\\\}
esc=${esc//\"/\\\"}
esc=${esc//$'\n'/ }
esc=${esc//$'\r'/ }
esc=${esc//$'\t'/ }
esc=$(printf '%s' "$esc" | tr -d '\000-\010\013\014\016-\037')

ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
line=$(printf '{"ts":"%s","service":"%s","version":"%s","previousVersion":"%s","kind":"%s","summary":"%s"}' \
	"$ts" "$service" "$version" "$previous" "$kind" "$esc")

printf '%s\n' "$line" >> "$file"
echo "$line"
