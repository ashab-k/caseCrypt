"""Who was where, and when: a conservative, rule-based check for conflicting accounts.

Two statements conflict only if they are about the same person, on the same date,
at a compatible time, and either place that person in different places or one
affirms and the other denies the same place. Anything unclear is left alone.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from services.nlp_service import _DATE_RE, _normalize_date

_SPEAKER = re.compile(
    r"\bI,\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2}),?\s+(?:do\s+)?(?:hereby\s+)?(?:state|say|depose|affirm|declare)")
_SUBJECT = re.compile(
    r"\b(?P<who>I|(?i:accused|applicant|petitioner|respondent|complainant)|[A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})"
    r"(?:\s+\([^)]*\))?(?=\s+(?:was|is|remained|stayed|did\s+not|never)\b)")
_PRESENCE = re.compile(
    r"\b(?:(?:was|is|remained|stayed)\s+(?P<neg>(?:not|never)\s+)?(?:physically\s+)?"
    r"(?:(?:present|seen)\s+)?(?:attending\s+[^.;]*?\s+)?(?:at|in)|did\s+(?P<neg2>not)\s+(?:go|visit)(?:\s+to)?)\s+"
    r"(?P<place>[^.;]+)", re.I)
# A place name ends where the time or the next clause begins.
_PLACE_END = re.compile(
    r"\s+(?:at|on|from|between|around|approximately|during|till|until|that|when|and|but|with|throughout)\b.*$", re.I)
_NOT_A_PLACE = re.compile(r"^(?:\d|approximately|around|about|possession|charge|touch|favou?r|response|the habit)", re.I)
_TIME = re.compile(r"\b(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?\s?m\b\.?", re.I)
_SAME_PARTY = {"applicant": "accused"}
_IGNORED_NAMES = {"he", "she", "it", "they", "the", "there", "this", "that", "who", "witness", "statement"}
_HOME = {"home", "house", "residence"}
_TIME_TOLERANCE_MINUTES = 30


@dataclass(frozen=True)
class Claim:
    who: str
    place: str
    denied: bool


def speaker_of(text: str) -> str | None:
    """The person speaking in a first-person statement, if the document names them."""
    match = _SPEAKER.search(text or "")
    return match[1].lower() if match else None


def _claims(sentence: str, speaker: str | None) -> list[Claim]:
    subjects = []
    for match in _SUBJECT.finditer(sentence):
        who = match["who"]
        who = speaker if who == "I" else who.lower()
        if who and who.split()[0] in {"the", "but", "and"}:
            who = who.split(maxsplit=1)[-1]
        if who and who not in _IGNORED_NAMES:
            subjects.append((match.start(), _SAME_PARTY.get(who, who)))
    claims = []
    position = 0
    while match := _PRESENCE.search(sentence, position):
        place = _PLACE_END.sub("", match["place"]).strip(" ,")
        # Continue after the place itself, so a second clause in the sentence is also read.
        position = match.start("place") + max(len(place), 1)
        before = [who for start, who in subjects if start < match.start()]
        if before and place and not _NOT_A_PLACE.match(place):
            claims.append(Claim(before[-1], place, bool(match["neg"] or match["neg2"])))
    return claims


def _dates(sentence: str) -> list[tuple[date, date]]:
    found = [(m, _normalize_date(m[0])) for m in _DATE_RE.finditer(sentence)]
    found = [(m, date.fromisoformat(iso)) for m, iso in found if iso]
    spans, index = [], 0
    while index < len(found):
        match, start = found[index]
        if index + 1 < len(found):
            between = sentence[match.end():found[index + 1][0].start()]
            if re.fullmatch(r"\s*(?:to|till|until|-|–)\s*", between, re.I):
                spans.append((start, found[index + 1][1]))
                index += 2
                continue
        spans.append((start, start))
        index += 1
    return spans


def _minutes(sentence: str) -> list[int]:
    return [(int(h) % 12 + (12 if ap.lower() == "p" else 0)) * 60 + int(m or 0)
            for h, m, ap in _TIME.findall(sentence) if int(h) <= 12]


def _words(place: str) -> set[str]:
    words = set(re.findall(r"[a-z0-9]+", place.lower())) - {"the", "a", "an", "my", "his", "her", "their", "own"}
    return {"home" if word in _HOME else word for word in words}


def same_place(a: str, b: str) -> bool:
    head_a, head_b = (_words(re.split(r",|\bin\b", p)[0]) for p in (a, b))
    all_a, all_b = _words(a), _words(b)
    return bool(head_a and head_b) and (
        head_a <= head_b or head_b <= head_a or all_a <= all_b or all_b <= all_a)


def _same_person(a: str, b: str) -> bool:
    words_a, words_b = set(a.split()), set(b.split())
    return words_a <= words_b or words_b <= words_a


def presence_conflict(a: str, b: str, speaker_a: str | None = None, speaker_b: str | None = None) -> bool:
    dates_a, dates_b = _dates(a), _dates(b)
    if not any(s1 <= e2 and s2 <= e1 for s1, e1 in dates_a for s2, e2 in dates_b):
        return False
    times_a, times_b = _minutes(a), _minutes(b)
    if times_a and times_b and all(abs(x - y) > _TIME_TOLERANCE_MINUTES for x in times_a for y in times_b):
        return False
    for first in _claims(a, speaker_a or speaker_of(a)):
        for second in _claims(b, speaker_b or speaker_of(b)):
            if not _same_person(first.who, second.who):
                continue
            together = same_place(first.place, second.place)
            if first.denied != second.denied and together:
                return True
            if not first.denied and not second.denied and not together:
                return True
    return False


def describes_presence(a: str, b: str, speaker_a: str | None = None, speaker_b: str | None = None) -> bool:
    """Both statements say where someone was, so presence_conflict() alone should decide."""
    return bool(_claims(a, speaker_a or speaker_of(a)) and _claims(b, speaker_b or speaker_of(b)))
