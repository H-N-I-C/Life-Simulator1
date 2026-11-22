"""M8 family memory (A-owned, FROZEN §2 + ruling 6).

The LIMITED cross-generation memory: C-authored one-line texts,
recorded through C's resolver seam (never automatic). FIFO-capped;
numeric reputation carry-over is M14 (ruling 6).
"""

from src.game.features.legacy.state import (
    FAMILY_MEMORY_CAP, _turn, ensure_family_memory)


def record_family_memory(env, person, text):
    """Append one family memory line (content-authored text; typed
    400 on empty). FIFO-caps at FAMILY_MEMORY_CAP, dropping the
    OLDEST."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("a family memory needs text")
    st = ensure_family_memory(env)
    seq = len(st["entries"]) + 1
    st["entries"].append({
        "memory_id": f"fm_{seq}", "text": text.strip(),
        "origin_life_id": person.person_id,
        "generation": env.get("generation", 1),
        "turn": _turn(env)})
    del st["entries"][:-FAMILY_MEMORY_CAP]
    return st["entries"][-1]["memory_id"]
