"""See the dashboard with data: load a sample fleet into a running Exposure service through its
public API, using the event kit's own simulator, then print the operations token for /dashboard.

The simulator RESETS the service first: use a disposable instance. Run from the repository root
with the kit's Python requirements installed (the kit's .venv works).
Written by the operator for reviewers; not part of any stage folder.

Usage: python evidence/see_it_with_data.py <kickoff kit checkout> <service url> <stage 2|3|4> [days, default 20]
Example (stage 4, after starting stage-4 as its RUN.md says):
       python evidence/see_it_with_data.py /path/to/starfield-buildathon-2026 http://localhost:8080 4
The stage must match the running folder: each stage's simulator speaks that stage's protocol.
"""
import sys

if len(sys.argv) < 4 or sys.argv[3] not in ("2", "3", "4"):
    sys.exit(__doc__)
kit, url, stage = sys.argv[1], sys.argv[2].rstrip("/"), int(sys.argv[3])
days = int(sys.argv[4]) if len(sys.argv) > 4 else 20
sys.path.insert(0, f"{kit}/challenges/exposure/test")
world = __import__(f"world_{stage}")

print(f"Resetting {url} and loading {days} simulated days with the stage-{stage} simulator ...")
quarter = world.make_quarter(7)
sim = world.World(quarter, world.Http(url), stage)
for _ in range(days):
    if sim.finished():
        break
    sim.step()
print(f"Done. Open {url}/dashboard and submit this operations token:")
print(quarter["reset"]["ops_token"])
