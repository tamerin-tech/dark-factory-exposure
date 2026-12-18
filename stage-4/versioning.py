"""Version identity and ordering for the four Exposure ecosystems."""

import re
from functools import lru_cache


_NUMBER = r"(?:0|[1-9][0-9]{0,8})"
_CORE = rf"({_NUMBER})\.({_NUMBER})\.({_NUMBER})"
_IDENTIFIERS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
_PLAIN = re.compile(_CORE)
_WREN = re.compile(rf"{_CORE}(?:-({_IDENTIFIERS}))?(?:\+{_IDENTIFIERS})?")
_HERON = re.compile(
    rf"(?:({_NUMBER})!)?({_NUMBER}(?:\.{_NUMBER}){{0,4}})"
    rf"(?:(\.dev|a|b|rc|\.post)({_NUMBER}))?"
)
_CRANE = re.compile(rf"(?:({_NUMBER}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?")
_CRANE_RUN = re.compile(r"([^0-9]*)([0-9]*)")
_SUFFIX = {".dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, ".post": 5}
_CRANE_ORDER = {
    "~": 0,
    ".": ord("z") + 3,
    "+": ord("z") + 4,
}
_CRANE_END = ((1,), 0)
_PATTERNS = {"plain": _PLAIN, "wren": _WREN, "heron": _HERON, "crane": _CRANE}


def _wren_identifiers(text: str) -> tuple:
    identifiers: list[tuple[int, str | int]] = []
    for value in text.split("."):
        if value.isdigit():
            if len(value) > 9 or (len(value) > 1 and value.startswith("0")):
                raise ValueError("invalid numeric wren pre-release identifier")
            identifiers.append((1, int(value)))
        else:
            identifiers.append((0, value))
    return tuple(identifiers)


def _crane_part(text: str) -> tuple:
    parts: list[tuple[tuple[int, ...], int]] = []
    for letters, digits in _CRANE_RUN.findall(text):
        if len(digits) > 9:
            raise ValueError("crane digit run exceeds nine characters")
        order = tuple(_CRANE_ORDER.get(char, ord(char) + 2) for char in letters)
        parts.append((order + (1,), int(digits or "0")))
    # A missing next run compares as an empty non-digit run followed by zero.
    # Keeping one explicit end makes an appended tilde sort before that end.
    while parts and parts[-1] == _CRANE_END:
        parts.pop()
    return tuple(parts + [_CRANE_END])


@lru_cache(maxsize=32768)
def _parsed(ecosystem: str, text: str) -> tuple:
    match = _PATTERNS[ecosystem].fullmatch(text)
    if match is None:
        raise ValueError(f"invalid {ecosystem} version")
    if ecosystem == "plain":
        return tuple(map(int, match.groups()))
    if ecosystem == "wren":
        major, minor, patch, pre_release = match.groups()
        core = int(major), int(minor), int(patch)
        identifiers = _wren_identifiers(pre_release) if pre_release is not None else ()
        return core, pre_release is None, identifiers
    if ecosystem == "heron":
        epoch, release, suffix, number = match.groups()
        values = tuple(map(int, release.split(".")))
        return (
            int(epoch or "0"),
            values + (0,) * (5 - len(values)),
            _SUFFIX[suffix],
            int(number or "0"),
        )
    epoch, upstream, revision = match.groups()
    return int(epoch or "0"), _crane_part(upstream), _crane_part(revision or "0")


def version_key(ecosystem: str, text: str) -> tuple:
    """Return a hashable, ordered version key within the given ecosystem."""
    if not isinstance(ecosystem, str) or ecosystem not in _PATTERNS:
        raise ValueError("unknown package ecosystem")
    if not isinstance(text, str) or len(text) > 64:
        raise ValueError("version must be text of at most 64 characters")
    return _parsed(ecosystem, text)
