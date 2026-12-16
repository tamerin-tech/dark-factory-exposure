import re
from functools import lru_cache


ECOSYSTEMS = frozenset(("plain", "wren", "heron", "crane"))
NUMBER = r"(?:0|[1-9][0-9]{0,8})"
NUMBERS = re.compile(NUMBER)
TRIPLE = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
IDENTIFIERS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
PLAIN = re.compile(TRIPLE)
WREN = re.compile(rf"({TRIPLE})(?:-({IDENTIFIERS}))?(?:\+{IDENTIFIERS})?")
HERON = re.compile(
    rf"(?:({NUMBER})!)?({NUMBER}(?:\.{NUMBER}){{0,4}})"
    rf"(?:(a|b|rc|\.post|\.dev)({NUMBER}))?"
)
HERON_SUFFIX = {".dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, ".post": 5}
CRANE = re.compile(rf"(?:({NUMBER}):)?([0-9][0-9A-Za-z.+~]*)(?:-([0-9A-Za-z.+~]+))?")
CRANE_RUN = re.compile(r"([^0-9]*)([0-9]*)")
CRANE_CHARACTER = {"~": -1, ".": ord("z") + 1, "+": ord("z") + 2}


def numbers(text):
    return tuple(int(part) for part in text.split("."))


def prerelease(text):
    identifiers: list[tuple[int, int | str]] = []
    for identifier in text.split("."):
        if identifier.isdecimal():
            if not NUMBERS.fullmatch(identifier):
                raise ValueError("Invalid numeric pre-release identifier.")
            identifiers.append((1, int(identifier)))
        else:
            identifiers.append((0, identifier))
    return tuple(identifiers)


def crane_part(text):
    key: list[int] = []
    for match in CRANE_RUN.finditer(text):
        letters, digits = match.groups()
        if not letters and not digits:
            break
        if len(digits) > 9:
            raise ValueError("A crane digit run is longer than nine digits.")
        key.extend(
            CRANE_CHARACTER.get(character, ord(character)) for character in letters
        )
        key.extend((0, int(digits or "0")))
    # A part that has ended compares like an empty character run followed by
    # zero. The explicit end lets a following tilde sort before it.
    key.extend((0, 0))
    return tuple(key)


@lru_cache(maxsize=32_768)
def parse_text(ecosystem: str, text: str) -> tuple:
    if ecosystem == "plain":
        if PLAIN.fullmatch(text):
            return numbers(text)
    elif ecosystem == "wren":
        match = WREN.fullmatch(text)
        if match:
            release, pre = match.groups()
            return numbers(release), pre is None, () if pre is None else prerelease(pre)
    elif ecosystem == "heron":
        match = HERON.fullmatch(text)
        if match:
            epoch, release, suffix, suffix_number = match.groups()
            components = numbers(release)
            return (
                int(epoch or "0"),
                components + (0,) * (5 - len(components)),
                HERON_SUFFIX[suffix],
                int(suffix_number or "0"),
            )
    elif ecosystem == "crane":
        match = CRANE.fullmatch(text)
        if match:
            epoch, upstream, revision = match.groups()
            return int(epoch or "0"), crane_part(upstream), crane_part(revision or "0")
    raise ValueError("The version does not match its ecosystem.")


def parse_version(ecosystem: str, text: str) -> tuple:
    """Return the canonical equality and ordering key for one version."""
    if not isinstance(ecosystem, str) or not isinstance(text, str) or len(text) > 64:
        raise ValueError(
            "Expected an ecosystem and a version of at most 64 characters."
        )
    return parse_text(ecosystem, text)
