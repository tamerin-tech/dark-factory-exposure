"""See the dashboard with data: load a sample fleet into a running Exposure service through its
public API, using the event kit's own simulator, then print the operations token for /dashboard.

Written by the operator for reviewers; not part of any stage folder.
Usage: python see_it_with_data.py <kickoff-kit checkout> <service url> [stage, default 4] [days, default 20]
"""
import sys

kit, url = sys.argv[1], sys.argv[2].rstrip("/")
stage = int(sys.argv[3]) if len(sys.argv) > 3 else 4
days = int(sys.argv[4]) if len(sys.argv) > 4 else 20
sys.path.insert(0, f"{kit}/challenges/exposure/test")
world = __import__(f"world_{stage}")

quarter = world.make_quarter(7)
sim = world.World(quarter, world.Http(url), stage)
for _ in range(days):
    if sim.finished():
        break
    sim.step()
print(f"Loaded {days} simulated days. Open {url}/dashboard and submit this operations token:")
print(quarter["reset"]["ops_token"])
