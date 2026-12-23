import difflib
import json
import re
from functools import lru_cache
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parent.parent / "teachers.json"
MIN_QUERY = 3


def normalize(text: str) -> str:
    text = text.lower().replace("ё", "е")
    text = re.sub(r"[^\w\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@lru_cache(maxsize=1)
def _load_cached(mtime: float) -> tuple[dict, ...]:
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    return tuple(
        person
        for person in raw
        if isinstance(person, dict) and person.get("name")
    )


def _load() -> tuple[dict, ...]:
    try:
        mtime = DATA_PATH.stat().st_mtime
    except OSError:
        return ()
    try:
        return _load_cached(mtime)
    except (OSError, json.JSONDecodeError):
        return ()


def people_count() -> int:
    return len(_load())


def names_by_initials() -> dict[str, str]:
    matches = {}
    for person in _load():
        parts = normalize(person["name"]).split()
        if len(parts) != 3:
            continue
        key = f"{parts[0]} {parts[1][0]} {parts[2][0]}"
        matches[key] = person["name"] if key not in matches else ""
    return matches


def _score(query: str, name: str) -> float:
    parts = name.split()
    surname = parts[0]
    tokens = query.split()

    if len(tokens) > 1:
        if len(tokens) > len(parts):
            return 0.0
        straight = all(
            parts[index].startswith(token) for index, token in enumerate(tokens)
        )
        reversed_order = (
            len(tokens) == 2
            and parts[1].startswith(tokens[0])
            and parts[0].startswith(tokens[1])
        )
        if straight:
            return 0.95 if tokens[0] == surname else 0.9
        if reversed_order:
            return 0.88
        return 0.0

    token = tokens[0]

    if token == surname:
        return 1.0
    if surname.startswith(token) and len(token) >= 3:
        return 0.92

    if token in parts:
        return 0.85

    surname = parts[0]
    ratio = difflib.SequenceMatcher(None, token, surname).ratio()
    return ratio if ratio >= 0.75 else 0.0


def search(query: str, limit: int = 5) -> list[dict]:
    prepared = normalize(query)
    if len(prepared) < MIN_QUERY:
        return []

    scored: list[tuple[float, dict]] = []
    for person in _load():
        name = normalize(person["name"])
        score = _score(prepared, name)
        if score >= 0.55:
            scored.append((score, person))

    scored.sort(key=lambda item: (-item[0], item[1]["name"]))
    return [person for _, person in scored[:limit]]
