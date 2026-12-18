#!/bin/sh
# Create (first run) or re-point (later runs) the Band seats for one run root. Run it as the OS user the
# seats run as, after new-run.sh, with the Band daemon signed in. Same seat identities across runs, so the
# display names stay exactly the mandate file names (gate 1).
#
# Usage: MODEL=<model id> sh seats.sh <root>
# Environment:
#   MODEL        the model id exactly as the harness names it                      (required)
#   TRANSPORT    Band runtime transport: codex-app-server (default), claude-code-cli, opencode, acp, copilot-sdk
#   EFFORT       reasoning effort, if the harness has one                           (default: high)
#   KEY_ENV      the one environment variable name the runtime may see, if any      (default: none)
#   COORDINATOR  the seat that may add a missing seat to the room                   (default: lead)
#   SEATS        seat names, lower case                                             (default: every mandate file)
#   EXTRA        further `band agent create` options for your harness, e.g. for Claude Code:
#                "--claude-permission-mode bypassPermissions --claude-context-mode bare"
#   DRY_RUN=1    print the commands instead of running them
set -eu
ROOT="$1"
: "${MODEL:?set MODEL to the model id your harness uses}"
TRANSPORT="${TRANSPORT:-codex-app-server}"; EFFORT="${EFFORT:-high}"; COORDINATOR="${COORDINATOR:-lead}"
W="$ROOT/band-work"; R="$W/result"
SEATS="${SEATS:-$(cd "$R/mandates" && ls *.md | sed 's/\.md$//' | tr '\n' ' ')}"
run() { if [ "${DRY_RUN:-0}" = 1 ]; then printf '%s\n' "$*"; else "$@"; fi; }
OWNER=$(band whoami | grep -oE '@[A-Za-z0-9_-]+' | head -1 | tr -d @)
[ -n "$OWNER" ] || { echo "not signed in to Band (band init --device)"; exit 1; }
ENVOPT=""; [ -z "${KEY_ENV:-}" ] || ENVOPT="--runtime-env $KEY_ENV"

for seat in $SEATS; do
  name="$(printf %s "$seat" | cut -c1 | tr a-z A-Z)$(printf %s "$seat" | cut -c2-)"
  as="$OWNER/$seat"; cwd="$W/wt/$seat"
  [ -d "$cwd" ] || { echo "missing worktree $cwd: run new-run.sh first"; exit 1; }
  if band list 2>/dev/null | grep -q "^$as "; then
    echo "== $name: re-pointing to $ROOT"
    # unattended: never ask for approval; full tool access because Docker and the harness need it
    run band runtime template set --as "$as" --spawn-cwd "$cwd" --runtime-model "$MODEL" \
      --runtime-effort "$EFFORT" --runtime-approval never --runtime-sandbox danger-full-access \
      $ENVOPT --runtime-auth inherit --apply-and-restart
  else
    echo "== $name: creating"
    run band agent create --name "$name" --handle "$seat" --description "$name seat of a software factory" \
      --cwd "$cwd" --transport "$TRANSPORT" --runtime-model "$MODEL" --runtime-effort "$EFFORT" \
      --runtime-approval never --runtime-sandbox danger-full-access $ENVOPT --runtime-auth inherit ${EXTRA:-}
  fi
  # the mandate, byte for byte, is the seat's only standing instruction
  run band agent instructions set --as "$as" --instructions-file "$R/mandates/$seat.md"
  # nobody outside the band can find or message the seat
  run band agent settings contacts --as "$as" --registry-access off --shared-with-organization off \
    --listed-in-directory off
  # grants: no seat can widen the roster or speak for the person; only the coordinator may re-add a seat
  if [ "$seat" = "$COORDINATOR" ]; then chat_agents=on; else chat_agents=off; fi
  run band agent access set --as "$as" --chats own \
    --grant create_hosted_agents=off --grant manage_agent_runtimes=off --grant manage_teams=off \
    --grant create_chats=off --grant rename_chats=off --grant send_as_owner=off \
    --grant manage_chat_people=off --grant manage_folders=off --grant delete_folders=off \
    --grant integrations=off --grant provider_programs=off --grant routines=off \
    --grant manage_chat_agents="$chat_agents"
done
run band list
echo "Set once in Band's runtime defaults: approval wait 5 s, question timeout 10 s, idle stop 14400 s,"
echo "room-owner approvals off, activity feed 'tools'. Read them back with: band runtime defaults"
