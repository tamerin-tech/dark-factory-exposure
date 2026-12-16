"""Verify the literal Stage 3 Docker instructions and sample dependency provenance."""

import importlib.util
import sys
from pathlib import Path


PREVIOUS = Path(__file__).resolve().parents[1] / "s2"
sys.path.insert(0, str(PREVIOUS))
spec = importlib.util.spec_from_file_location("s2_documented_gate", PREVIOUS / "documented_gate.py")
instructions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(instructions)
instructions.__doc__ = __doc__
for field in ("CONTAINER", "VOLUME", "START", "SAMPLE", "COPY", "TEST"):
    setattr(instructions, field, getattr(instructions, field).replace("stage-2", "stage-3"))
base_sample = instructions.sample_browser


def sample_browser(base, directory, screenshots):
    credential = base_sample(base, directory, screenshots)
    verifier = instructions.s1.StageCase()
    verifier.service = instructions.s1.Service(base)
    verifier.roles = {"ops": credential}
    present = verifier.exposures()
    inherited = [row for row in present if any(root != row["package"] for root in row["via"])]
    if not inherited:
        raise RuntimeError("documented sample did not contain dependency provenance")
    day = verifier.get("/summary")["day"]
    if verifier.exposures(as_of=day) != present:
        raise RuntimeError("sample exposure sources differ on the current history boundary")
    print(f"Sample independently verified dependency provenance on {len(inherited)} exposures.", flush=True)
    return credential


instructions.sample_browser = sample_browser

if __name__ == "__main__":
    raise SystemExit(instructions.main())
