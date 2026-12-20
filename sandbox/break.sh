#!/usr/bin/env bash
# Break the sandbox on demand. Run from Git Bash, with the services running.
#
#   ./break.sh baseline                  once, first: record an "Initial release" for each service
#   ./break.sh status                    show every service's fault flags
#   ./break.sh <service> bad-deploy      record a deploy of <service>, then switch on its default fault
#   ./break.sh <service> <fault>         switch one fault on, with no deploy (e.g. a database that gets slow)
#   ./break.sh <service> fix             switch all of <service>'s faults off and roll back its last deploy
#
# Services: orders, inventory, payments.  SHERLOG_HOST overrides "localhost".
# Writes deploys.jsonl (what the agent may see) and injected.jsonl (the ground truth for evals; the agent must not).
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
host=${SHERLOG_HOST:-localhost}

port_of()          { case $1 in orders) echo 8080;; inventory) echo 8082;; payments) echo 8081;; *) return 1;; esac; }
faults_of()        { case $1 in orders) echo "memory-leak";; inventory) echo "reserve-failure slow-db";; payments) echo "slow-processing";; esac; }
default_fault_of() { case $1 in orders) echo memory-leak;; inventory) echo reserve-failure;; payments) echo slow-processing;; esac; }
# Written like real commit messages: they must not give away the cause. Finding it is the agent's job.
deploy_summary_of() {
	case $1 in
		orders) echo "Refactor order lookup path";;
		inventory) echo "Tighten stock reservation checks";;
		payments) echo "Add extra validation to order event handling";;
	esac
}

die() { echo "$*" >&2; exit 1; }

usage() {
	sed -n '2,10p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//' >&2
	exit 2
}

admin_url() { echo "http://$host:$(port_of "$1")/api/admin/faults"; }

require_up() {
	curl -sS -f --max-time 5 "$(admin_url "$1")" > /dev/null 2>&1 \
		|| die "$1 is not answering on port $(port_of "$1"). Is it running?"
}

set_fault() { # service fault true|false
	curl -sS -f --max-time 5 -X POST -H 'Content-Type: application/json' \
		-d "{\"name\":\"$2\",\"enabled\":$3}" "$(admin_url "$1")" > /dev/null \
		|| die "could not set $2=$3 on $1"
}

# Ground truth for later evals: what was really broken, and when.
record_truth() { # service fault on|off scenario
	printf '{"ts":"%s","service":"%s","fault":"%s","action":"%s","scenario":"%s"}\n' \
		"$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "$3" "$4" >> "$here/injected.jsonl"
}

deploys_file() { echo "${DEPLOYS_FILE:-$here/deploys.jsonl}"; }
has_deploy() { grep -qF "\"service\":\"$1\"" "$(deploys_file)" 2> /dev/null; }

show_flags() { echo "$1: $(curl -sS --max-time 5 "$(admin_url "$1")" 2> /dev/null || echo 'not reachable')"; }

[[ $# -ge 1 ]] || usage

if [[ $1 == baseline ]]; then
	for s in orders inventory payments; do
		if has_deploy "$s"; then
			echo "$s already has deploy history"
		else
			"$here/deploy.sh" "$s" auto "Initial release" > /dev/null
			echo "recorded initial release of $s"
		fi
	done
	exit 0
fi

if [[ $1 == status ]]; then
	for s in orders inventory payments; do show_flags "$s"; done
	exit 0
fi

[[ $# -eq 2 ]] || usage
service=$1
action=$2
port_of "$service" > /dev/null || die "unknown service '$service' (orders, inventory, payments)"
require_up "$service"

case $action in
	bad-deploy)
		has_deploy "$service" || die "no deploy history for $service yet. Run ./break.sh baseline first."
		fault=$(default_fault_of "$service")
		# Deploy first, then the fault: errors must start after the deploy they blame.
		"$here/deploy.sh" "$service" auto "$(deploy_summary_of "$service")" > /dev/null
		set_fault "$service" "$fault" true
		record_truth "$service" "$fault" on bad-deploy
		echo "Deployed $service; the new version is bad ($fault is now on)."
		;;
	fix)
		for fault in $(faults_of "$service"); do
			set_fault "$service" "$fault" false
			record_truth "$service" "$fault" off fix
		done
		if "$here/deploy.sh" --rollback "$service" auto "Roll back to previous version" > /dev/null; then
			echo "Rolled $service back."
		else
			[[ $? -eq 3 ]] || die "rollback event failed"
			echo "No deploy of $service to roll back; faults are off."
		fi
		;;
	*)
		case " $(faults_of "$service") " in
			*" $action "*) ;;
			*) die "$service has no fault '$action'. Known: $(faults_of "$service") (or bad-deploy, fix)";;
		esac
		set_fault "$service" "$action" true
		record_truth "$service" "$action" on fault-only
		echo "$action is now on for $service (no deploy recorded)."
		;;
esac
show_flags "$service"
