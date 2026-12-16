import json
from bisect import bisect_right
from collections import defaultdict
from operator import itemgetter

from storage import put_record, read_records, unpack
from versions import parse_version


def at_day(timeline, day, default):
    index = bisect_right(timeline, day, key=itemgetter(0)) - 1
    return timeline[index][1] if index >= 0 else default


class History:
    def __init__(self):
        self.floor = 0
        self.base = {}
        self.revisions = defaultdict(list)
        self.openings = defaultdict(list)
        self.risk = []
        self.record_cache = {}

    @classmethod
    def load(cls, database, metadata):
        history = cls()
        history.floor = metadata.get("history_floor", 0)
        reset = metadata.get("reset", {})
        history.base = {
            row["deployment_id"]: {**row, "packages": [], "last_scan_day": None}
            for row in reset.get("deployments", [])
        }
        history.base.update(read_records(database, "history_base"))
        for key, sequence in read_records(database, "history_revision").items():
            deployment_id, day = key.split("/", 1)
            history.revisions[deployment_id].append((int(day), sequence))
        for revisions in history.revisions.values():
            revisions.sort()
        checkpoints = read_records(database, "history_day")
        for day in sorted(checkpoints, key=int):
            history.append_checkpoint(int(day), checkpoints[day])
        return history

    def append_checkpoint(self, day, checkpoint):
        for deployment_id, openings in checkpoint["openings"].items():
            self.openings[deployment_id].append((day, openings))
        self.risk.append((day, checkpoint["risk"]))

    def add_revision(self, deployment_id, day, sequence):
        revisions = self.revisions[deployment_id]
        if revisions and revisions[-1][0] == day:
            revisions[-1] = day, sequence
        else:
            revisions.append((day, sequence))

    def deployment_at(self, database, deployment_id, day):
        sequence = at_day(self.revisions.get(deployment_id, ()), day, None)
        if sequence is None:
            return self.base[deployment_id]
        record = self.record_cache.get(sequence)
        if record is None:
            (response,) = database.execute(
                "SELECT response FROM retries WHERE sequence = ?", (sequence,)
            ).fetchone()
            record = json.loads(unpack(response))["deployment"]
            record["packages"] = [
                row if "ecosystem" in row else {**row, "ecosystem": "plain"}
                for row in record["packages"]
            ]
            if len(self.record_cache) >= 2048:
                self.record_cache.clear()
            self.record_cache[sequence] = record
        return record

    def openings_at(self, deployment_id, day, advisory_order, ecosystem_mask):
        openings = at_day(self.openings.get(deployment_id, ()), day, ())
        result = {}
        for opened_day, mask in openings:
            if ecosystem_mask is not None:
                mask &= ecosystem_mask
            while mask:
                bit = mask & -mask
                result[advisory_order[bit.bit_length() - 1]] = opened_day
                mask ^= bit
        return result

    def risk_at(self, day):
        return at_day(self.risk, day, ())


def restore_stage_one_history(database, state, contains):
    history = state.history
    criticalities = {
        deployment_id: row["criticality"] for deployment_id, row in history.base.items()
    }
    openings: dict[str, dict[int, int]] = defaultdict(dict)
    current_masks: dict[str, int] = defaultdict(int)
    changed: set[str] = set()
    coverage: dict[tuple[str, str], int] = {}
    publications = read_records(database, "publication_openings")
    published = exploited = 0
    weights = {
        state.advisory_bits[advisory_id]: (
            state.fix_intervals[advisory_id],
            advisory["severity"],
        )
        for advisory_id, advisory in state.advisories.items()
    }
    mask_risk: dict[int, dict[int, list[int]]] = {}

    def affected(package, version):
        key = package, version
        if key not in coverage:
            parsed = parse_version("plain", version)
            coverage[key] = sum(
                state.advisory_bits[advisory_id]
                for advisory_id in state.advisories_by_package["plain", package]
                if contains(state.ranges[advisory_id], parsed)
            )
        return coverage[key]

    def replace_openings(deployment_id, mask, day):
        previous = current_masks[deployment_id]
        if previous == mask:
            return
        days = openings[deployment_id]
        removed = previous & ~mask
        if removed:
            for opened_day, opened_mask in tuple(days.items()):
                remaining = opened_mask & ~removed
                if remaining:
                    days[opened_day] = remaining
                else:
                    del days[opened_day]
        added = mask & ~previous
        if added:
            days[day] = days.get(day, 0) | added
        current_masks[deployment_id] = mask
        changed.add(deployment_id)

    def risk_for(mask):
        if mask not in mask_risk:
            risk: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
            remaining = mask
            while remaining:
                bit = remaining & -remaining
                interval, severity = weights[bit]
                flagged = bool(exploited & bit)
                values = risk[interval]
                values[0] += 1
                values[1] += flagged
                values[2] += severity * (10 if flagged else 1)
                remaining ^= bit
            mask_risk[mask] = risk
        return mask_risk[mask]

    def save_checkpoint(day):
        risk: dict[int, list[int]] = defaultdict(lambda: [0, 0, 0])
        for deployment_id, days in openings.items():
            for opened_day, mask in days.items():
                for interval, (count, flagged, weight) in risk_for(mask).items():
                    values = risk[opened_day + interval]
                    values[0] += count
                    values[1] += flagged
                    values[2] += weight * criticalities[deployment_id]
        checkpoint = {
            "openings": {
                deployment_id: tuple(openings[deployment_id].items())
                for deployment_id in changed
            },
            "risk": [(deadline, *values) for deadline, values in risk.items()],
        }
        put_record(database, "history_day", str(day), checkpoint)
        history.append_checkpoint(day, checkpoint)
        changed.clear()

    # The retry sequence records the accepted order even within a single day.
    # Keep the original replies in place and point history at their row IDs.
    rows = database.execute(
        "SELECT sequence, path, request FROM retries "
        "WHERE status IN (200, 201) AND (path = '/advisories' "
        "OR path GLOB '/advisories/*/exploited' OR path GLOB '/deployments/*') "
        "ORDER BY sequence"
    )
    previous_day = 0
    for sequence, path, request in rows:
        body = json.loads(unpack(request))
        day = body["day"]
        if day > previous_day:
            save_checkpoint(previous_day)
            previous_day = day
        if path == "/advisories":
            advisory_id = body["advisory_id"]
            bit = state.advisory_bits[advisory_id]
            published |= bit
            for deployment_id in publications.get(advisory_id, ()):
                replace_openings(deployment_id, current_masks[deployment_id] | bit, day)
        else:
            _, resource, record_id, action = path.split("/")
            if resource == "advisories":
                exploited |= state.advisory_bits[record_id]
                mask_risk.clear()
                continue
            if action == "scans":
                mask = 0
                for row in body["packages"]:
                    mask |= affected(row["package"], row["version"])
                replace_openings(record_id, mask & published, day)
            elif "criticality" in body:
                criticalities[record_id] = body["criticality"]
            history.add_revision(record_id, day, sequence)
    if previous_day < state.day:
        save_checkpoint(previous_day)
    for deployment_id, revisions in history.revisions.items():
        for day, sequence in revisions:
            put_record(database, "history_revision", f"{deployment_id}/{day}", sequence)
