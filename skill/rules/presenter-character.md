---
name: Presenter Character
description: The robot arm presenter - speech bubbles, laser pointer, when to use which, layout and pacing
tags: [manim, character, presenter, robot arm, speech bubble, pointing]
---

# Presenter Character: the Robot Arm

A small robot arm with two rotary joints and a laser pointer explains things on screen. It has no face: it **speaks**
through a bubble at the end of its arm, and **points** with a red dot. It can do either, both or neither.

Use it when the brief, a sketch or the user asks for a presenter, a character or the robot arm. Don't add it uninvited.

## Getting it

- **Sketch Animator jobs**: `characters.py`, `armpose.py`, `arm.json` and the bubble's font are already in the job folder.
  Use those and don't edit them; they match what the user saw in the sketch editor.
- **Anywhere else**: copy the four files from [../templates/robot_arm/](../templates/robot_arm/) next to your scene file.

```python
import pathlib
import sys

from manim import *

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from characters import Arm


class Demo(Scene):
    def construct(self):
        arm = Arm(height=2.8).stand_at([-5.5, -3.7, 0])   # the middle of its base plate
        eq = MathTex(r"a^2 + b^2 = c^2").shift(RIGHT)
        self.play(FadeIn(arm, shift=UP * .3), Write(eq))
        self.play(arm.speak("A right triangle."))         # opens a bubble; it stays up
        self.play(arm.speak("This is the long side.", at=eq[0][-2:].get_bottom() + DOWN * .2))  # speak and point
        self.play(arm.point_at(eq.get_left() + LEFT * .2))   # the dot glides over, the words stay
        self.play(arm.rest())                             # laser off, back to the resting pose
        self.play(arm.hush())                             # close the bubble
```

| Call | What it does |
|---|---|
| `speak(text)` | New words in the bubble, with a small gesture |
| `speak(text, at=x)` | The same, with the laser on `x` (`laser=False`: only turn towards it) |
| `point_at(x)` / `look_at(x)` | Turn to a mobject or point with the laser on / off |
| `follow(f)` / `unfollow()` | Track something that moves while other things animate (`laser=False` to only look) |
| `hush()`, `rest()`, `nod()` | Close the bubble; back to rest; a nod |

The shoulder leans by itself. If the arm was posed by hand (the brief gives `shoulder=-120`), pass `shoulder=-120` to
`speak(at=)`, `point_at`, `look_at` or `follow` to keep that pose; -90 is straight up.

All but `follow`/`unfollow` return animations. Play **one per arm** in each `play()`; other mobjects can animate alongside.

## Speak or point?

- **Speaking is the default.** The arm turns towards what it is talking about with `look_at` or `speak(..., at=x, laser=False)`.
- **Switch the laser on only to single something out** among several things, or when the sketch or notes ask for it.
- The laser is **a dot, never a beam**: a beam crosses the figure and hides what it passes over. Don't draw one.
- Put the dot **beside or just under** text, not on it.

## Layout and pacing

- Stand it in a bottom corner, 2.4 to 3.3 units tall. It faces the middle of the frame by itself.
- Leave room above it for the bubble. The bubble wraps, stays in the frame and keeps off the dot, but it does not know
  about your other mobjects: look at a frame of each line it says.
- One short sentence per bubble (under about 50 characters). Hold it for at least 1.5 s, longer for two lines.
- The bubble has its own lively font, Playpen Sans (`PlaypenSans.ttf`, SIL Open Font License). Other text doesn't use it.
- Don't repeat its words in a caption. The bubble **is** the caption.
- Let it be still while the main thing moves, or only follow it. A gesture competes with the animation.
- Don't `follow()` things that pass low and close over its base: the elbow has to flip sides.
