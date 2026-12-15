"""Validation and canonical ordering keys for the four version grammars."""

import re
from functools import lru_cache


_NUMBER = r"(?:0|[1-9][0-9]{0,8})"
_CORE = rf"{_NUMBER}\.{_NUMBER}\.{_NUMBER}"
_IDENTIFIERS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
_CRANE_CHARS = r"[0-9A-Za-z.+~]"
_CRANE_RUNS = re.compile(r"([^0-9]*)([0-9]*)")
_CRANE_CHAR_ORDER = str.maketrans({"~": "\x00", ".": "{", "+": "|"})
_CRANE_RUN_END = "\x01"
_CRANE_PART_END = (_CRANE_RUN_END, 0)
_HERON_SUFFIX_ORDER = {".dev": 0, "a": 1, "b": 2, "rc": 3, None: 4, ".post": 5}


def _components(text):
    return tuple(int(component) for component in text.split("."))


def _plain_key(match):
    return _components(match[0])


def _wren_key(match):
    release = _components(match["release"])
    prerelease = match["prerelease"]
    if prerelease is None:
        return release, True, ()

    identifiers = []
    for identifier in prerelease.split("."):
        if identifier.isdigit():
            if re.fullmatch(_NUMBER, identifier) is None:
                raise ValueError("invalid numeric wren pre-release identifier")
            identifiers.append((True, int(identifier)))
        else:
            identifiers.append((False, identifier))
    return release, False, tuple(identifiers)


def _heron_key(match):
    release = _components(match["release"])
    return (
        int(match["epoch"] or "0"),
        release + (0,) * (5 - len(release)),
        _HERON_SUFFIX_ORDER[match["suffix"]],
        int(match["suffix_number"] or "0"),
    )


def _crane_part_key(part):
    runs = []
    for match in _CRANE_RUNS.finditer(part):
        if not match[0]:
            break
        non_digits, digits = match.groups()
        if len(digits) > 9:
            raise ValueError("crane digit run exceeds nine digits")
        # Represent the end of a non-digit run between '~' and every other character.
        non_digit_key = non_digits.translate(_CRANE_CHAR_ORDER) + _CRANE_RUN_END
        runs.append((non_digit_key, int(digits or "0")))
    # Compare a further run against an empty run, including when it starts with '~'.
    runs.append(_CRANE_PART_END)
    return tuple(runs)


def _crane_key(match):
    return (
        int(match["epoch"] or "0"),
        _crane_part_key(match["upstream"]),
        _crane_part_key(match["revision"] or "0"),
    )


_GRAMMARS = {
    "plain": (re.compile(_CORE), _plain_key),
    "wren": (
        re.compile(
            rf"(?P<release>{_CORE})(?:-(?P<prerelease>{_IDENTIFIERS}))?(?:\+{_IDENTIFIERS})?"
        ),
        _wren_key,
    ),
    "heron": (
        re.compile(
            rf"(?:(?P<epoch>{_NUMBER})!)?"
            rf"(?P<release>{_NUMBER}(?:\.{_NUMBER}){{0,4}})"
            rf"(?:(?P<suffix>a|b|rc|\.post|\.dev)(?P<suffix_number>{_NUMBER}))?"
        ),
        _heron_key,
    ),
    "crane": (
        re.compile(
            rf"(?:(?P<epoch>{_NUMBER}):)?(?P<upstream>[0-9]{_CRANE_CHARS}*)(?:-(?P<revision>{_CRANE_CHARS}+))?"
        ),
        _crane_key,
    ),
}


@lru_cache(maxsize=8192)
def _parse_version(ecosystem, text):
    grammar, make_key = _GRAMMARS[ecosystem]
    match = grammar.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid {ecosystem} version")
    return make_key(match)


def version_key(ecosystem, text):
    """Return a hashable key for comparing versions within one ecosystem."""
    if not isinstance(ecosystem, str) or ecosystem not in _GRAMMARS:
        raise ValueError("invalid version ecosystem")
    if not isinstance(text, str) or len(text) > 64:
        raise ValueError("version must be text of at most 64 characters")
    return _parse_version(ecosystem, text)
