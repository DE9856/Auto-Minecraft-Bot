"""Turns what you type ("go mine diamonds", "make me 2 iron pickaxes") into an agent task: (item, count).

The agent only does "obtain N item" tasks (agent/main.py --task), so a command is read as "what should the bot end
up holding?". Plain phrasings are read by the rules below at no cost; anything else goes to the model, held to a
JSON schema. Either way the item must be in the game data, so nothing typed here reaches the agent unchecked.
"""

from __future__ import annotations

import json
import re

NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
                "eight": 8, "nine": 9, "ten": 10, "a few": 3, "some": None, "a stack of": 64, "a couple of": 2}

FILLER = {"go", "and", "please", "pls", "can", "you", "could", "would", "me", "for", "us", "the", "some", "get", "got",
          "grab", "find", "collect", "gather", "obtain", "bring", "fetch", "make", "craft", "build", "mine", "dig",
          "chop", "cut", "hunt", "kill", "smelt", "cook", "try", "to", "of", "a", "an", "few", "couple", "stack",
          "bot", "hey", "now", "up", "down", "out", "more"}

# Words people use for things whose item name differs. Keyed by (word, verb) first, then word alone.
ALIASES = {
    ("iron", "mine"): "raw_iron", ("gold", "mine"): "raw_gold", ("copper", "mine"): "raw_copper",
    "iron": "iron_ingot", "gold": "gold_ingot", "copper": "copper_ingot",
    "wood": "oak_log", "log": "oak_log", "logs": "oak_log", "tree": "oak_log", "trees": "oak_log",
    "plank": "oak_planks", "planks": "oak_planks",
    "stone": "cobblestone", "rock": "cobblestone", "cobble": "cobblestone",
    "table": "crafting_table", "workbench": "crafting_table", "crafting table": "crafting_table",
    "food": "cooked_beef", "meat": "beef", "steak": "cooked_beef", "cow": "beef", "cows": "beef",
    "pig": "porkchop", "pigs": "porkchop", "pork": "porkchop", "sheep": "mutton", "chickens": "chicken",
    "wool": "white_wool", "bed": "white_bed", "boat": "oak_boat", "door": "oak_door",
    "pick": "wooden_pickaxe", "pickaxe": "wooden_pickaxe", "sword": "wooden_sword", "axe": "wooden_axe",
    "torches": "torch", "sticks": "stick",
}

# Ore blocks drop something else (mining diamond_ore gives diamond); the agent wants what you end up holding.
ORE_DROPS = {"coal_ore": "coal", "iron_ore": "raw_iron", "gold_ore": "raw_gold", "copper_ore": "raw_copper",
             "diamond_ore": "diamond", "emerald_ore": "emerald", "lapis_ore": "lapis_lazuli", "redstone_ore": "redstone"}

MAX_COUNT = 64

SCHEMA = {
    "type": "object", "required": ["item", "count"],
    "properties": {"item": {"type": "string", "maxLength": 40}, "count": {"type": "integer", "minimum": 1, "maximum": MAX_COUNT},
                   "why": {"type": "string", "maxLength": 120}},
}

SYSTEM = """You turn a player's request to a Minecraft 1.21.1 bot into one item the bot should end up holding.
Reply with JSON only: {"item": "<exact Minecraft item name>", "count": <1-64>, "why": "<a few words>"}
- Use exact names like diamond, raw_iron, iron_ingot, oak_log, cooked_beef, iron_pickaxe, crafting_table.
- "mine/find X ore" means the item it drops (diamond, raw_iron, coal), not the ore block.
- With no number given, count is 1 (3 for food, 8 for wood or stone)."""


def _singular(word: str) -> list[str]:
    forms = [word]
    if word.endswith("ies"):
        forms.append(word[:-3] + "y")
    if word.endswith("es"):
        forms.append(word[:-2])
    if word.endswith("s"):
        forms.append(word[:-1])
    return forms


def _resolve(words: list[str], verb: str | None, items) -> str | None:
    """The item named by `words` (already stripped of filler), or None."""
    if not words:
        return None
    phrase = " ".join(words)
    if (phrase, verb) in ALIASES:
        return ALIASES[(phrase, verb)]
    if phrase in ALIASES:
        return ALIASES[phrase]
    # "iron pickaxes" -> iron_pickaxe; try the whole phrase first, then shorter tails ("shiny diamonds" -> diamond).
    for start in range(len(words)):
        tail = words[start:]
        for last in _singular(tail[-1]):
            name = "_".join(tail[:-1] + [last])
            name = ORE_DROPS.get(name, name)
            if (name, verb) in ALIASES:
                return ALIASES[(name, verb)]
            if name in items:
                return name
            if name in ALIASES:
                return ALIASES[name]
    return None


def parse_rules(text: str, items) -> dict | None:
    """{item, count} from the rules, or None if they can't tell."""
    t = re.sub(r"[^a-z0-9 _]", " ", text.lower()).strip()
    t = re.sub(r"\s+", " ", t)
    if not t:
        return None
    verb = next((v for v in ("mine", "dig", "smelt", "craft", "make", "hunt", "kill") if re.search(rf"\b{v}\b", t)), None)
    verb = "mine" if verb == "dig" else verb
    count = None
    m = re.search(r"\b(\d{1,3})\b", t)
    if m:
        count = int(m.group(1))
        t = t[:m.start()] + t[m.end():]
    else:
        for phrase in sorted(NUMBER_WORDS, key=len, reverse=True):
            if re.search(rf"\b{phrase}\b", t):
                count = NUMBER_WORDS[phrase]
                break
    words = [w for w in t.split() if w not in FILLER and not w.isdigit()]
    if len(words) > 4:
        return None  # a sentence, not a name: let the model read it
    item = _resolve(words, verb, items)
    if not item or item not in items:
        return None
    if count is None:
        count = 8 if item in ("oak_log", "cobblestone", "oak_planks") else 3 if item in ("beef", "cooked_beef", "porkchop") else 1
    return {"item": item, "count": max(1, min(MAX_COUNT, count)), "how": "rules"}


def parse_model(text: str, items, llm) -> dict | None:
    """{item, count} from the model (llm: agent.llm.client.LLMClient), or None."""
    from agent.llm.client import extract_json
    reply = llm.chat([{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:300]}],
                     purpose="ui:command", schema=SCHEMA)
    try:
        raw = extract_json(reply)
        item = str(raw["item"]).strip().lower().replace("minecraft:", "").replace(" ", "_")
        count = int(raw.get("count") or 1)
    except (ValueError, KeyError, TypeError):
        return None
    item = ORE_DROPS.get(item, item)
    if item not in items:
        return None
    return {"item": item, "count": max(1, min(MAX_COUNT, count)), "how": "model", "why": str(raw.get("why") or "")[:120]}


def parse(text: str, items, llm=None) -> dict:
    """{item, count, how} or {error}. Tries the rules first, then the model if one is given."""
    found = parse_rules(text, items)
    if found:
        return found
    if llm is not None:
        try:
            found = parse_model(text, items, llm)
        except Exception as e:  # the model being down shouldn't break the page
            return {"error": f"couldn't ask the model: {e}"}
        if found:
            return found
    return {"error": "couldn't tell which item you mean; try e.g. '3 iron_ingot' or 'mine diamonds'"}


# ---- movement: "go to 120 64 -30", "return to base", "go to the forest", "go to <saved place>" ------------------
MOVE = re.compile(r"^(?:please\s+)?(?:go|walk|move|head|travel|navigate|return|come|run)\b")
UNSUPPORTED = re.compile(r"\b(explore|biome|look around|wander|dungeon|structure)\b")
# Structures the server can locate from the seed (ui/server.py STRUCTURES): words -> kind
STRUCTURE_WORDS = [("village", r"villages?"), ("mineshaft", r"mine ?shafts?"), ("ruined_portal", r"(?:ruined )?portals?"),
                   ("shipwreck", r"ship ?wrecks?"), ("ocean_ruin", r"ocean ruins?"), ("desert_pyramid", r"desert (?:temple|pyramid)s?|pyramids?"),
                   ("jungle_pyramid", r"jungle (?:temple|pyramid)s?"), ("igloo", r"igloos?"), ("swamp_hut", r"(?:witch|swamp) huts?"),
                   ("pillager_outpost", r"(?:pillager )?outposts?"), ("trial_chambers", r"trial chambers?"), ("stronghold", r"strongholds?")]
KIND_WORDS = {"forest": r"forest|woods|trees|jungle", "water": r"water|river|lake|ocean|sea|pond",
              "sand": r"sand|beach|desert", "snow": r"snow|ice|frozen"}
# "gather 16 oak logs and return to base" -> two parts, split only where a movement starts
SPLIT = re.compile(r"\s*,?\s*(?:and then|then|and)\s+(?=(?:go|walk|move|head|travel|navigate|return|come)\b)")


def split_parts(text: str) -> list[str]:
    return [p.strip() for p in SPLIT.split(text.strip()) if p.strip()]


def parse_move(text: str, waypoints: list[str] = ()) -> dict | None:
    """A movement command as {place: "home"} / {coords: [x, y|None, z]} / {kind: "forest"} / {waypoint: name},
    {error} for movement CraftMind can't do, or None if it isn't about moving."""
    t = text.lower().strip(" .!?")
    if re.match(r"^(?:please\s+)?(?:go|walk|head|travel|navigate|find|locate|take me|where)\b", t):
        for kind, words in STRUCTURE_WORDS:
            if re.search(rf"\b(?:{words})\b", t):
                return {"structure": kind}
    if UNSUPPORTED.search(t):
        return {"error": "I can't explore on my own yet. I can get items, find structures the server knows about "
                         "('find a village'), and walk to a spot: click one on the map, or say 'go to 120 64 -30' or 'return to base'."}
    if not MOVE.match(t):
        return None
    if re.search(r"\b(home|base)\b", t):
        return {"place": "home"}
    nums = re.findall(r"-?\d+", t)
    if len(nums) in (2, 3) and re.search(r"\bto\b|\bgo\b", t):
        n = [int(v) for v in nums]
        return {"coords": [n[0], None, n[1]] if len(n) == 2 else n}
    for kind, words in KIND_WORDS.items():
        if re.search(rf"\bto (?:the |a )?(?:nearest |closest )?(?:{words})\b", t):
            return {"kind": kind}
    m = re.search(r"\bto (?:the )?(.+)$", t)
    if m:
        for name in waypoints:
            if m.group(1).strip() == name.lower():
                return {"waypoint": name}
    return None


if __name__ == "__main__":  # quick try: python -m ui.commands "go mine diamonds"
    import sys
    from agent.mcdata import game_data
    print(json.dumps(parse(" ".join(sys.argv[1:]), game_data().items)))
