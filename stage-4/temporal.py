"""Pure event-time projections over accepted history."""

from bisect import bisect_right
from collections.abc import Iterable, Iterator, Sequence
from operator import itemgetter
from typing import TypeVar


_DAY = itemgetter(0)
_Version = tuple
_Ranges = tuple[tuple[_Version | None, _Version | None], ...]
_Value = TypeVar("_Value")


def knowledge_cutoff(day_advances: Sequence[tuple[int, int]], known: int) -> int | None:
    """Return the exclusive acceptance sequence ending the known view."""
    following = bisect_right(day_advances, known, key=_DAY)
    return day_advances[following][1] if following < len(day_advances) else None


def _visible_reverse(
    moments: Sequence[tuple[int, int, _Value]], day: int, stop_before: int | None
) -> Iterator[tuple[int, int, _Value]]:
    end = bisect_right(moments, day, key=_DAY)
    if stop_before is None:
        for index in range(end - 1, -1, -1):
            yield moments[index]
    else:
        for index in range(end - 1, -1, -1):
            row = moments[index]
            if row[1] < stop_before:
                yield row


def _covers(version: _Version | None, ranges: _Ranges | None) -> bool:
    if version is None or ranges is None:
        return False
    for introduced, fixed in ranges:
        if (introduced is None or introduced <= version) and (
            fixed is None or version < fixed
        ):
            return True
    return False


def exposure_start(
    scan_moments: Sequence[tuple[int, int, _Version | None]],
    advisory_moments: Sequence[tuple[int, int, _Ranges | None]],
    *,
    day: int,
    stop_before: int | None = None,
) -> int | None:
    """Return the opening day of the exposure active at the end of day."""
    scans = _visible_reverse(scan_moments, day, stop_before)
    revisions = _visible_reverse(advisory_moments, day, stop_before)
    scan = next(scans, None)
    advisory = next(revisions, None)
    if scan is None or advisory is None or not _covers(scan[2], advisory[2]):
        return None

    # Undo the most recent visible moment until the current episode closes.
    while True:
        scan_moment, advisory_moment = scan[:2], advisory[:2]
        version, ranges = scan[2], advisory[2]
        if scan_moment >= advisory_moment:
            opened = scan_moment[0]
            scan = next(scans, None)
        else:
            opened = advisory_moment[0]
        if advisory_moment >= scan_moment:
            advisory = next(revisions, None)
        if scan is None or advisory is None:
            return opened
        if (scan[2] != version or advisory[2] != ranges) and not _covers(
            scan[2], advisory[2]
        ):
            return opened


def accepted_until(
    acceptances: Iterable[tuple[int, int, int]],
    *,
    day: int,
    stop_before: int | None = None,
) -> int | None:
    """Return the greatest visible acceptance end covering day, inclusive."""
    return max(
        (
            until
            for start, until, sequence in acceptances
            if start <= day <= until and (stop_before is None or sequence < stop_before)
        ),
        default=None,
    )
