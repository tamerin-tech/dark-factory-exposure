import json
from bisect import bisect_right
from collections import defaultdict
from operator import itemgetter

from storage import read_records, unpack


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
