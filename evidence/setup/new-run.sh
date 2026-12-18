#!/bin/sh
# Prepare a fresh workspace for one dark-factory run. One root per run; a root is never reused.
# Order matters: kit -> venv -> runner image -> kit read-only -> operator commit -> one worktree per seat.
# Run it as the OS user the seats will run as, on a machine with git, Docker and Python 3.12+.
#
# Usage: sh new-run.sh <root> <mandates-dir> "<operator name>" <operator email>
#   <root>          a short absolute path (it appears in every tool call), e.g. /srv/df/run1
#   <mandates-dir>  folder with one <seat>.md per seat
# Optional environment:
#   SEATS    seat names, lower case        (default: every *.md in <mandates-dir>)
#   TRACK    track for the offline check   (default: exposure)
#   KIT_URL  the event's kickoff repository
set -eu
ROOT="$1"; MANDATES="$2"; OP_NAME="$3"; OP_EMAIL="$4"
TRACK="${TRACK:-exposure}"
KIT_URL="${KIT_URL:-https://github.com/band-ai/starfield-buildathon-2026}"
SEATS="${SEATS:-$(cd "$MANDATES" && ls *.md | sed 's/\.md$//' | tr '\n' ' ')}"

[ ! -e "$ROOT" ] || { echo "$ROOT exists: use a path no run has used"; exit 1; }
[ "${#ROOT}" -le 20 ] || echo "note: a root of at most 20 characters keeps the dispatch short"
for s in $SEATS; do [ -f "$MANDATES/$s.md" ] || { echo "missing $MANDATES/$s.md"; exit 1; }; done

mkdir -p "$ROOT"
K="$ROOT/$(basename "$KIT_URL" .git)"
W="$ROOT/band-work"
R="$W/result"

echo "== kit"
git clone -q "$KIT_URL" "$K"
git -C "$K" log -1 --format='kit commit %h %cI'
python3 -m venv "$K/.venv"
"$K/.venv/bin/python" -m pip install -q --upgrade pip
"$K/.venv/bin/python" -m pip install -q -r "$K/harness/requirements.txt"
"$K/.venv/bin/python" -m playwright install chromium

echo "== runner image (the first isolated run builds it once per machine)"
if docker image ls --format '{{.Repository}}' | grep -q '^df-harness-runner$'; then
  echo "runner image present"
else
  (cd "$K" && .venv/bin/python -m harness run --track toy --build scaffold --stages 1 \
     --mode isolated --out "$ROOT/warmup") || echo "warm-up exited non-zero (expected for a bare scaffold)"
  docker image ls | grep df-harness-runner || { echo "runner image was not built"; exit 1; }
fi

echo "== kit read-only"
chmod -R a-w "$K"

echo "== result repository and operator commit"
mkdir -p "$R/mandates" "$W/wt" "$W/scratch" "$W/checks" "$W/locks"
git -C "$R" init -q -b main
git -C "$R" config extensions.worktreeConfig true
for s in $SEATS; do cp "$MANDATES/$s.md" "$R/mandates/$s.md"; done
printf '# Dark Factory entry\n' > "$R/README.md"
printf '# Factory\n' > "$R/FACTORY.md"
cat > "$R/LICENSE" <<LICENCE
MIT License

Copyright (c) $(date +%Y) $OP_NAME

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
LICENCE
git -C "$R" add README.md FACTORY.md LICENSE mandates
git -C "$R" -c user.name="$OP_NAME" -c user.email="$OP_EMAIL" commit -q -m "Operator: mandates, licence and placeholders"
git -C "$R" log -1 --format='operator commit %H'

echo "== one worktree per seat, each with its own identity"
for s in $SEATS; do
  name="$(printf '%s' "$s" | cut -c1 | tr a-z A-Z)$(printf '%s' "$s" | cut -c2-)"
  git -C "$R" worktree add -q -b "$s" "$W/wt/$s" main
  git -C "$W/wt/$s" config --worktree user.name "$name"
  git -C "$W/wt/$s" config --worktree user.email "$s@example.test"
  mkdir -p "$W/scratch/$s"
done
git -C "$R" worktree list

echo "== checks"
sha256sum "$R"/mandates/*.md
if git -C "$R" commit --allow-empty -q -m probe 2>/dev/null; then
  echo "WARNING: the main checkout accepted a commit without an identity (set user.useConfigOnly true and remove any global identity)"
  git -C "$R" reset -q --hard HEAD~1
else
  echo "main checkout refuses commits without an identity: ok"
fi
(cd "$K" && .venv/bin/python -m harness check "$R" --track "$TRACK") || true
echo "workspace ready: $ROOT (expect exactly the stage-1 and room.json lines above)"
