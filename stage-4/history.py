from bisect import bisect_right
from collections import defaultdict
from heapq import merge
from operator import itemgetter

from storage import put_record, read_records
from temporal import OpeningDays, contains
from versions import parse_version


class History:
    def __init__(self, floor=0, known_floor=0, scan_floor=0):
        self.floor = floor
        self.known_floor = known_floor
        self.scan_floor = scan_floor
        self.openings: dict[str, list[tuple[int, tuple]]] = defaultdict(list)
        self.patches: dict[str, dict[int, dict[int, tuple]]] = defaultdict(dict)

    @classmethod
    def load(cls, database, metadata):
        history = cls(
            metadata.get("history_floor", 0),
            metadata.get("known_floor", 0),
            metadata.get("scan_floor", 0),
        )
        checkpoints = read_records(database, "history_day")
        for day in sorted(checkpoints, key=int):
            history.append_checkpoint(int(day), checkpoints[day])
        for key, patch in read_records(database, "history_patch").items():
            deployment_id, watermark = key.split("/")
            history.patches[deployment_id][int(watermark)] = {
                int(day): rows for day, rows in patch.items()
            }
        return history

    def append_checkpoint(self, day, checkpoint):
        for deployment_id, openings in checkpoint["openings"].items():
            self.openings[deployment_id].append((day, openings))

    def save_patch(self, database, deployment_id, watermark, patch):
        corrections = self.patches[deployment_id].setdefault(watermark, {})
        corrections.update(patch)
        put_record(
            database, "history_patch", f"{deployment_id}/{watermark}", corrections
        )

    def masks_at(self, deployment_id, day, known):
        patches = self.patches.get(deployment_id)
        if patches:
            # Only an observation accepted within the 14-day window can revise
            # the day's state after that day was sealed.
            for watermark in range(min(known, day + 14), day, -1):
                patch = patches.get(watermark)
                if patch is not None and day in patch:
                    return patch[day]
        timeline = self.openings.get(deployment_id, ())
        index = bisect_right(timeline, day, key=itemgetter(0)) - 1
        return timeline[index][1] if index >= 0 else ()


def decode_openings(rows, advisory_order, ecosystem_mask=None):
    result = {}
    for opened_day, mask in rows:
        if ecosystem_mask is not None:
            mask &= ecosystem_mask
        while mask:
            bit = mask & -mask
            result[advisory_order[bit.bit_length() - 1]] = opened_day
            mask ^= bit
    return result


def restore_legacy_history(database, state):
    """Reconstruct event-day openings from a Stage 1 or Stage 2 export."""
    history = state.history
    publications = read_records(database, "publication_openings")
    openings: dict[str, OpeningDays] = defaultdict(OpeningDays)
    changed: set[str] = set()
    coverage: dict[tuple, int] = {}
    published = 0

    def affected(package, version):
        key = package, version
        if key not in coverage:
            parsed = parse_version(package[0], version)
            coverage[key] = sum(
                state.advisory_bits[advisory_id]
                for advisory_id in state.advisories_by_package[package]
                if contains(state.ranges[advisory_id], parsed)
            )
        return coverage[key]

    def save_checkpoint(day):
        if changed:
            checkpoint = {
                "openings": {key: tuple(openings[key].days.items()) for key in changed}
            }
            put_record(database, "history_day", str(day), checkpoint)
            history.append_checkpoint(day, checkpoint)
            changed.clear()

    def scans_of(deployment_id, scans):
        return ((scan.day, scan.sequence, deployment_id, scan) for scan in scans)

    publications_in_order = (
        (revision.day, revision.sequence, None, revision)
        for revision in state.timeline.advisory_events
    )
    observations = merge(
        publications_in_order,
        *(
            scans_of(deployment_id, scans)
            for deployment_id, scans in state.timeline.scans.items()
        ),
        key=itemgetter(0, 1),
    )
    previous_day = 0
    for day, _, deployment_id, event in observations:
        if day > previous_day:
            save_checkpoint(previous_day)
            previous_day = day
        if deployment_id is None:
            bit = state.advisory_bits[event.advisory_id]
            published |= bit
            for exposed_id in publications.get(event.advisory_id, ()):
                opening = openings[exposed_id]
                if opening.replace(opening.mask | bit, day):
                    changed.add(exposed_id)
        else:
            mask = 0
            for package, version in event.inventory:
                mask |= affected(package, version)
            if openings[deployment_id].replace(mask & published, day):
                changed.add(deployment_id)
    if previous_day < state.day:
        save_checkpoint(previous_day)
