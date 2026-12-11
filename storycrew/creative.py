"""Deterministic creative constraints: gives every story a distinctive shape.

The pair (narrative device, sensory focus) is chosen by hashing the request, so the
output is reproducible for one input yet varies across children and requests.
"""
import hashlib

DEVICES = [
    "a short rhyming refrain (3-5 words) that returns three times and changes meaning at the very end",
    "a seemingly useless object found early that turns out to be the key to the solution",
    "a funny misunderstanding that is cleared up by someone asking a simple question",
    "a tiny kind act at the start that comes back as help at the end (setup and pay-off)",
    "a rule-of-three structure: two attempts fail alone, the third succeeds by cooperating",
    "a message or note passed between characters that moves the plot forward",
    "a map or path that the characters draw together while solving the problem",
    "a shy character who discovers a surprising talent that the group needs",
    "a gentle countdown (time running out) that creates soft suspense and ends in relief",
    "a nickname the child invents for a new friend, which becomes meaningful at the end",
]
SENSORY = [
    "sounds (each scene has its own sound word)",
    "colours (the story travels through three colours)",
    "textures and touch (soft, rough, cool, warm)",
    "light and shadow (glow, sparkle, twilight)",
    "smells and tastes (child-friendly and appetising)",
]


def creative_hint(*parts) -> str:
    h = int(hashlib.sha256("|".join(map(str, parts)).encode("utf-8")).hexdigest(), 16)
    device = DEVICES[h % len(DEVICES)]
    sensory = SENSORY[(h // len(DEVICES)) % len(SENSORY)]
    return (f"Use this narrative device: {device}. Sensory focus: {sensory}. "
            "Invent ORIGINAL, short, playful character names and at least one fresh imaginative detail; "
            "avoid generic clichés.")
