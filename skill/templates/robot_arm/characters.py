"""The Sketch Animator presenter: a small robot arm with two rotary joints and a laser pointer. It has no face; it
speaks through a bubble at the laser's end, and points with a small red dot (there is no beam to draw).

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
    from characters import Arm

    arm = Arm(height=2.4).stand_at([-5.5, -3.6, 0])     # the middle of its base plate goes there
    self.play(FadeIn(arm, shift=UP * .3))
    self.play(arm.speak("Follow the arrows."))          # its bubble opens and it gestures; the bubble stays up
    self.play(arm.speak("This one.", at=dot))           # new words, and the laser on a mobject or a point
    self.play(arm.point_at(eq.get_bottom() + DOWN * .15), run_time=.7)   # the dot glides there; the words stay
    self.play(arm.look_at(panel))                       # turn towards something, laser off
    arm.follow(lambda: arrow.get_end())                 # keep the dot on something that moves (laser=False: just look)
    self.play(arrow.animate.shift(RIGHT * 2))
    arm.unfollow()
    self.play(arm.hush())                               # close the bubble
    self.play(arm.nod())                                # "yes, that one"
    self.play(arm.rest())                               # back to its resting pose, laser off

speak / point_at / look_at / rest / nod / hush return animations. Play at most one of them per arm in a play() call (use
speak(..., at=...) to do both), and not together with moving the arm itself; other mobjects can animate alongside.
The bubble wraps its text, keeps inside the frame and off the dot, and moves with the arm: keep words short, leave room
above the arm, and don't put your own text there. Aim the dot beside or just under text, not on it.
The shoulder leans by itself. When the brief gives a shoulder angle, someone posed the arm by hand: pass shoulder=... to
speak(at=), point_at, look_at, aim or follow to hold it there (degrees, -90 is straight up).
Things that pass low and close over its base make the elbow flip sides, so don't follow() those. To place or resize it
use stand_at(), shift(), scale() and set_z_index(); arm.aim(target) changes it at once, without animating. arm.tip is
where the laser comes out. The drawing mirrors web/js/canvas/characters.js and shares its measurements (arm.json).
"""
from __future__ import annotations

import math
import textwrap
from pathlib import Path

import manimpango
import numpy as np
from armpose import RIG, bubble_at, joints, pose, unit, wrap  # the file next to this one in the job folder
from manim import Animation, Mobject, RoundedRectangle, Text, VGroup, VMobject, config, smooth

# What the arm says is in Playpen Sans, a light, lively hand: the font file is next to this one.
_FONT_FILE = Path(__file__).resolve().parent / "PlaypenSans.ttf"
FONT = "Playpen Sans" if _FONT_FILE.exists() and manimpango.register_font(str(_FONT_FILE)) else "DejaVu Sans"


def _mix(a: dict, b: dict, t: float) -> dict:
    out = {k: a[k] + (b[k] - a[k]) * t for k in a}
    for k in ("a1", "a2"):  # joints turn the short way round
        out[k] = a[k] + wrap(b[k] - a[k]) * t
    return out


def _open(t: float) -> float:
    return smooth(min(1.0, max(0.0, t)))


class _To(Animation):
    """Move the arm from the state it is in when the animation starts to another one."""

    def __init__(self, arm: Arm, change, **kw):
        self._change = change
        kw.setdefault("run_time", 0.7)
        super().__init__(arm, **kw)

    def begin(self):
        self.a = dict(self.mobject.state)
        self.b = self._change(dict(self.a))
        super().begin()

    def interpolate_mobject(self, alpha):
        self.mobject._draw(_mix(self.a, self.b, self.rate_func(alpha)))


class _Nod(_To):
    def interpolate_mobject(self, alpha):
        dip = math.sin(math.pi * 2 * alpha) ** 2 if alpha < 1 else 0.0
        self.mobject._draw(dict(self.a), tilt=RIG["nod"] * dip)


class _Speak(_To):
    """Open the bubble, or let the one that is up change to fit the new words, and gesture a little while talking."""

    def __init__(self, arm: Arm, text: str, change, **kw):
        self.text = text
        kw.setdefault("run_time", 1.2)
        super().__init__(arm, change, **kw)

    def begin(self):
        arm = self.mobject
        self.old = arm.bubble if arm.state["voice"] > 0 else None
        self.new = arm._bubble(self.text)
        self.sizes = [(b[0].width, b[0].height) for b in (self.old or self.new, self.new)]
        self.a = dict(arm.state)
        arm._use(self.new)
        self.b = {**self._change(dict(self.a)), "voice": 1.0}
        if self.old is None:  # it opens where it belongs, rather than sliding in
            self.a.update(bx=self.b["bx"], by=self.b["by"])
        arm._use(self.old)
        Animation.begin(self)

    def interpolate_mobject(self, alpha):
        arm, swap = self.mobject, 0.0 if self.old is None else 0.15
        t = _open(alpha / 0.6)
        s = _mix(self.a, self.b, t)
        s["voice"] = max(self.a["voice"], _open(alpha / 0.25))
        talk = 4 * math.sin(2 * math.pi * 3 * alpha) * math.sin(math.pi * alpha)
        size = tuple(p + (q - p) * t for p, q in zip(*self.sizes, strict=True))
        if alpha < swap:
            arm._use(self.old)
            arm._draw(s, talk, size, words=1 - alpha / swap)
        else:
            if self.old is not None:
                self.old.set_opacity(0)  # the scene may go on drawing it until this animation ends
            arm._use(self.new)
            arm._draw(s, talk, size if alpha < 1 else self.sizes[1], words=_open((alpha - swap) / 0.35))


class Arm(VGroup):
    def __init__(self, height: float = 2.4, **kw):
        super().__init__(**kw)
        w, h = RIG["box"]
        # An invisible frame remembers where the arm stands and how big it is, whatever is done to the group.
        self.frame = VMobject(stroke_width=0, stroke_opacity=0, fill_opacity=0).set_points_as_corners(
            [[-w / 2, h / 2, 0], [w / 2, h / 2, 0], [w / 2, -h / 2, 0], [-w / 2, -h / 2, 0], [-w / 2, h / 2, 0]])
        self.frame.scale(height / h)
        self.aimed = False
        self.bubble = None
        self._follow = None
        self.state = {"a1": 0.0, "a2": 0.0, "light": 0.0, "dx": 0.0, "dy": 0.0, "bx": 0.0, "by": 0.0, "voice": 0.0}
        self.state = self._posed(self.state)
        self.parts = VGroup(*(VMobject(stroke_width=0) for _ in self._shapes(self.state)))
        self.add(self.frame, self.parts)
        self._draw(self.state)

    # ---- places
    @property
    def unit_size(self) -> float:
        """Scene units per unit of the drawing."""
        return float(np.linalg.norm(self.frame.points[4] - self.frame.points[0])) / RIG["box"][0]

    def spot(self, x: float, y: float) -> np.ndarray:
        """A point of the drawing (in its own 260 x 300 box, y downwards) as a point of the scene."""
        p = self.frame.points
        return p[0] + (p[4] - p[0]) * (x / RIG["box"][0]) + (p[8] - p[4]) * (y / RIG["box"][1])

    def _local(self, target) -> tuple[float, float]:
        target = target() if callable(target) and not isinstance(target, Mobject) else target
        point = target.get_center() if isinstance(target, Mobject) else np.asarray(target, float)
        p = self.frame.points
        right, down = p[4] - p[0], p[8] - p[4]
        v = point - p[0]
        return float(v @ right / (right @ right) * RIG["box"][0]), float(v @ down / (down @ down) * RIG["box"][1])

    @property
    def tip(self) -> np.ndarray:
        return self.spot(*joints(self.state["a1"], self.state["a2"])["lens"])

    def stand_at(self, point) -> Arm:
        """Put the middle of the base plate at `point`."""
        self.shift(np.asarray(point, float) - self.spot(RIG["base"][0], RIG["box"][1]))
        if not self.aimed:
            self._draw(self._posed(self.state))
        return self

    # ---- states: link directions, laser (0..1) and where its dot is, bubble (0..1) and where its centre is
    def _posed(self, s: dict, target=None, laser: bool = False, shoulder: float | None = None) -> dict:
        t = None if target is None else self._local(target)
        a1, a2 = pose(t, bool(self.frame.get_center()[0] > 0), shoulder)
        dot = t if laser and t else joints(a1, a2)["lens"]
        return self._placed({**s, "a1": a1, "a2": a2, "light": float(laser and t is not None), "dx": dot[0], "dy": dot[1]})

    def _placed(self, s: dict) -> dict:
        """The same state with the bubble where it belongs for it."""
        if self.bubble is None:
            return s
        k, m = self.unit_size, 0.15
        x0, y0 = self._local([-config.frame_width / 2 + m, config.frame_height / 2 - m, 0])
        x1, y1 = self._local([config.frame_width / 2 - m, -config.frame_height / 2 + m, 0])
        w, h = self.bubble[0].width / k, self.bubble[0].height / k
        bx, by = bubble_at(s["a1"], s["a2"], w, h, (s["dx"], s["dy"]) if s["light"] else None, (x0, y0, x1, y1))
        return {**s, "bx": bx, "by": by}

    # ---- animations
    def speak(self, text: str, at=None, laser: bool = True, shoulder: float | None = None, **kw) -> Animation:
        """Say `text` in a bubble; with `at`, point the laser there as well (laser=False: only look there)."""
        def change(s):
            if at is None:
                return self._placed(s)
            self.aimed = True
            return self._posed(s, at, laser, shoulder)
        return _Speak(self, text, change, **kw)

    def hush(self, **kw) -> Animation:
        kw.setdefault("run_time", 0.3)
        return _To(self, lambda s: {**s, "voice": 0.0}, **kw)

    def point_at(self, target, shoulder: float | None = None, **kw) -> Animation:
        def change(s):
            self.aimed = True
            return self._posed(s, target, True, shoulder)
        return _To(self, change, **kw)

    def look_at(self, target, shoulder: float | None = None, **kw) -> Animation:
        def change(s):
            self.aimed = True
            return self._posed(s, target, False, shoulder)
        return _To(self, change, **kw)

    def rest(self, **kw) -> Animation:
        def change(s):
            self.aimed = False
            return self._posed(s)
        return _To(self, change, **kw)

    def nod(self, **kw) -> Animation:
        kw.setdefault("run_time", 0.8)
        return _Nod(self, lambda s: s, **kw)

    # ---- at once
    def aim(self, target=None, laser: bool = True, shoulder: float | None = None) -> Arm:
        """Point at `target` right away (None: rest)."""
        self.aimed = target is not None
        self._draw(self._posed(self.state, target, laser, shoulder))
        return self

    def follow(self, target, laser: bool = True, shoulder: float | None = None) -> Arm:
        """Keep the laser on a mobject, or on the point a function returns, while other things animate."""
        self.unfollow()
        self._follow = lambda m: m.aim(target, laser, shoulder)
        self.add_updater(self._follow)
        return self.aim(target, laser, shoulder)

    def unfollow(self) -> Arm:
        if self._follow:
            self.remove_updater(self._follow)
            self._follow = None
        return self

    # ---- drawing (mirrors drawCharacter in characters.js)
    def _bubble(self, text: str) -> VGroup:
        """A bubble's box, tail and words, at the size the arm is now."""
        B, C, k = RIG["bubble"], RIG["colors"], self.unit_size
        size = B["size"] * k * 0.764 / Text("H", font=FONT).height  # capitals as tall as in the sketch
        lines = []
        for para in (text.strip() or "…").split("\n"):
            wide = Text(para or " ", font=FONT).width * size / k
            lines += textwrap.wrap(para, max(4, int(len(para) * B["wrap"] / wide))) if wide > B["wrap"] else [para]
        words = Text("\n".join(lines), font=FONT, color=C["ink"], line_spacing=0.75).scale(size)
        w, h = max(words.width / k, B["size"] * 1.6) + 2 * B["padX"], len(lines) * B["size"] * B["line"] + 2 * B["padY"]
        box = RoundedRectangle(width=w * k, height=max(h * k, words.height + 1.4 * B["padY"] * k), corner_radius=B["radius"] * k,
                               stroke_width=0).set_fill(C["bubble"], 1)
        tail = VMobject(stroke_width=0).set_fill(C["bubble"], 1)
        return VGroup(box, tail, words).set_z_index(self.frame.z_index)

    def _use(self, bubble: VGroup | None) -> None:
        if bubble is self.bubble:
            return
        if self.bubble is not None:
            self.remove(self.bubble)
        self.bubble = bubble
        if bubble is not None:
            self.add(bubble)

    def _shapes(self, s: dict, tilt: float = 0.0) -> list[tuple[list, str, float]]:
        """[(corner points, colour, opacity)], back to front."""
        R, C, L, J, D = RIG, RIG["colors"], RIG["laser"], RIG["joints"], RIG["dot"]
        a2 = s["a2"] + tilt
        g = joints(s["a1"], a2)
        ux, uy = unit(a2)
        wrist, elbow, base = g["wrist"], g["elbow"], R["base"]

        def at(along, across):
            return wrist[0] + ux * along - uy * across, wrist[1] + uy * along + ux * across

        def disc(p, r):
            return [(p[0] + r * math.cos(t), p[1] + r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 41)[:-1]]

        def bar(p, q, w):
            a = math.atan2(q[1] - p[1], q[0] - p[0])

            def cap(c, start):
                return [(c[0] + w / 2 * math.cos(t), c[1] + w / 2 * math.sin(t)) for t in np.linspace(start, start + math.pi, 15)]
            return cap(q, a - math.pi / 2) + cap(p, a + math.pi / 2)

        # The end is one flat block in the arm's colour, with a notch where the laser comes out (red while it is on).
        h, z, n, start, end, dot = L["w"] / 2, L["notch"] / 2, L["len"] - L["deep"], L["len"] - L["block"], L["len"], (s["dx"], s["dy"])
        block = [at(start, -h), at(end, -h), at(end, -z), at(n, -z), at(n, z), at(end, z), at(end, h), at(start, h)]
        lit = [at(n - 1, -z - 1), at(end, -z - 1), at(end, z + 1), at(n - 1, z + 1)]
        return [
            (R["plate"], C["plate"], 1.0),
            (R["column"], C["column"], 1.0),
            (bar(base, elbow, R["w1"]), C["link"], 1.0),
            (bar(elbow, at(start, 0), R["w2"]), C["linkDark"], 1.0),
            (lit, C["dot"], s["light"]),
            (block, C["linkDark"], 1.0),
            (disc(elbow, J["elbow"]), C["joint"], 1.0),
            (disc(elbow, J["elbow"] * J["pin"]), C["pin"], 1.0),
            (disc(base, J["shoulder"]), C["joint"], 1.0),
            (disc(base, J["shoulder"] * J["pin"]), C["pin"], 1.0),
            *[(disc(dot, r), C["dot"], o * s["light"]) for r, o in D["glow"]],
            (disc(dot, D["core"]), C["core"], s["light"]),
        ]

    def _draw(self, s: dict, tilt: float = 0.0, size: tuple[float, float] | None = None, words: float = 1.0) -> None:
        self.state = s
        for m, (pts, colour, opacity) in zip(self.parts, self._shapes(s, tilt), strict=True):
            corners = [self.spot(x, y) for x, y in pts]
            m.set_points_as_corners([*corners, corners[0]])
            m.set_fill(colour, opacity)
        if self.bubble is None:
            return
        B, k = RIG["bubble"], self.unit_size
        box, tail, text = self.bubble
        if size:
            box.set_points(RoundedRectangle(width=size[0], height=size[1], corner_radius=B["radius"] * k).points)
        box.move_to(self.spot(s["bx"], s["by"]))
        text.move_to(box)
        g, u, w, h = joints(s["a1"], s["a2"] + tilt), unit(s["a2"] + tilt), box.width / k, box.height / k
        room = max(0.0, w / 2 - B["radius"] - B["tail"])
        foot = max(s["bx"] - room, min(s["bx"] + room, g["lens"][0]))
        below = g["lens"][1] > s["by"]  # the tail leaves the side facing the laser
        edge = s["by"] + (h / 2 - 1 if below else 1 - h / 2)
        end = (g["lens"][0] - u[0] * 8, g["lens"][1] - u[1] * 8 + (-26 if below else 26))
        corners = [self.spot(*p) for p in ((foot - B["tail"], edge), (foot + B["tail"], edge), end)]
        tail.set_points_as_corners([*corners, corners[0]])
        box.set_fill(opacity=s["voice"])
        tail.set_fill(opacity=s["voice"])
        text.set_fill(opacity=s["voice"] * words)
