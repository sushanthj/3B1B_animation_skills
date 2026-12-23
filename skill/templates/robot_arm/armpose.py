"""Where the robot arm's joints go. Plain maths, no Manim: mirrors pose() in web/js/canvas/characters.js."""
from __future__ import annotations

import json
import math
from pathlib import Path

RIG = json.loads((Path(__file__).resolve().parent / "arm.json").read_text())


def wrap(a: float) -> float:
    return (a + 180) % 360 - 180


def unit(a: float) -> tuple[float, float]:
    return math.cos(math.radians(a)), math.sin(math.radians(a))


def pose(target: tuple[float, float] | None, face_left: bool = False, shoulder: float | None = None) -> tuple[float, float]:
    """Directions of the two links in degrees (0 = right, -90 = up; y grows downwards) for a target in the arm's own
    coordinates. Without a target the arm rests. With one, the shoulder leans part of the way towards it and the
    forearm, and so the laser, points straight at it. `shoulder` (degrees) holds the first link at an angle of your own."""
    R = RIG
    if target is None:
        a, b = R["rest"]
        return (wrap(180 - a), wrap(180 - b)) if face_left else (a, b)
    bx, by = R["base"]
    dx, dy = target[0] - bx, target[1] - by
    d = math.hypot(dx, dy) or 1e-6
    ang = math.degrees(math.atan2(dy, dx))
    a1 = -90 + max(-R["lean"]["max"], min(R["lean"]["max"], wrap(ang + 90))) * R["lean"]["share"] if shoulder is None else shoulder
    # Keep the elbow far enough from the target for the forearm and the laser to fit in between.
    need = R["l2"] + R["laser"]["len"] + R["clear"]
    c = (R["l1"] ** 2 + d * d - need * need) / (2 * R["l1"] * d)
    if c < 1:
        least = math.degrees(math.acos(max(-1.0, c)))
        off = wrap(a1 - ang)
        if abs(off) < least:
            a1 = max(-175.0, min(-5.0, wrap(ang + (least if off > 0 else -least))))
    ex, ey = bx + R["l1"] * unit(a1)[0], by + R["l1"] * unit(a1)[1]
    return a1, math.degrees(math.atan2(target[1] - ey, target[0] - ex))


def joints(a1: float, a2: float) -> dict[str, tuple[float, float]]:
    R = RIG
    u1, u2 = unit(a1), unit(a2)
    elbow = (R["base"][0] + R["l1"] * u1[0], R["base"][1] + R["l1"] * u1[1])
    wrist = (elbow[0] + R["l2"] * u2[0], elbow[1] + R["l2"] * u2[1])
    lens = (wrist[0] + R["laser"]["len"] * u2[0], wrist[1] + R["laser"]["len"] * u2[1])
    return {"elbow": elbow, "wrist": wrist, "lens": lens}


def bubble_at(a1: float, a2: float, w: float, h: float, target: tuple[float, float] | None = None,
              page: tuple[float, float, float, float] | None = None) -> tuple[float, float]:
    """Centre of a w x h speech bubble: above the arm, a little behind the laser, clear of what it points at, on the page.
    Mirrors bubbleAt() in characters.js."""
    B = RIG["bubble"]
    g, u = joints(a1, a2), unit(a2)
    x = g["lens"][0] - u[0] * w * B["back"]
    y = min(g["elbow"][1], g["lens"][1]) - B["gap"] - h / 2

    def on_page(x: float, y: float) -> tuple[float, float]:
        if not page:
            return x, y
        return max(page[0] + w / 2, min(page[2] - w / 2, x)), max(page[1] + h / 2, min(page[3] - h / 2, y))

    x, y = on_page(x, y)
    if target:
        dx, dy = w / 2 + B["clear"], h / 2 + B["clear"]
        if abs(target[0] - x) < dx and abs(target[1] - y) < dy:
            # Step aside, to the nearer side of the target that has room.
            sides = sorted((target[0] - dx, target[0] + dx), key=lambda v: abs(v - x))
            x = next((v for v in sides if on_page(v, y)[0] == v), x)
    return x, y
