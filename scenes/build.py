"""Builds the animated scenes of the profile README.

    uv run --with pillow --with fonttools --with brotli scenes/build.py ../Portfolio

GitHub shows an SVG as an image: no scripts and no outside files, but CSS animations run.
So the drawings travel inside each file, the letters are drawings too, and time is written as keyframes.
"""

import base64
import functools
import io
import json
import math
import random
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from PIL import Image, ImageEnhance

SITE = Path(sys.argv[1] if len(sys.argv) > 1 else "../Portfolio")
ART = SITE / "src/assets/art"
FONTS = SITE / "node_modules"
OUT = Path(__file__).parent
INK, OCHRE, ORANGE, COBALT, ROAD = "#17123a", "#ffbf2b", "#ff6a1f", "#1f45d8", "#2a2456"


def picture(path, height, dim=1.0, quality=80, box=None, shadow=False):
    """A drawing as a data URI, no bigger than it is shown. Returns it with its width / height."""
    image = Image.open(path)
    if box:
        image = image.crop(box)
    image = image.resize((round(image.width * height / image.height), round(height)), Image.LANCZOS)
    if shadow:  # the same shape, all ink: laid on top, it turns the lights off
        image = Image.merge("RGBA", [*Image.new("RGB", image.size, INK).split(), image.getchannel("A")])
    elif dim < 1:
        alpha = image.getchannel("A") if image.mode == "RGBA" else None
        image = ImageEnhance.Brightness(image.convert("RGB")).enhance(dim)
        if alpha:
            image.putalpha(alpha)
    file = io.BytesIO()
    image.save(file, "WEBP", quality=quality, method=6)
    return "data:image/webp;base64," + base64.b64encode(file.getvalue()).decode(), image.width / image.height


DELA = FONTS / "@fontsource/dela-gothic-one/files/dela-gothic-one-latin-400-normal.woff2"
ONEST = FONTS / "@fontsource-variable/onest/files/onest-latin-wght-normal.woff2"


@functools.cache
def face(name):
    font = TTFont(DELA if name == "D" else ONEST)
    if name == "O":  # it has every weight, and one is enough
        font = instancer.instantiateVariableFont(font, {"wght": 600})
    return font, font.getBestCmap(), font.getGlyphSet(), font["head"].unitsPerEm


def wide(text, size, name="D"):
    """How long a text is."""
    font, letters, _, units = face(name)
    return sum(font["hmtx"][letters[ord(c)]][0] for c in text) * size / units


class Scene:
    """One loop of `seconds`. Times are written in seconds and become keyframes."""

    def __init__(self, width, height, seconds, title):
        self.size, self.seconds, self.title = (width, height), seconds, title
        self.css, self.body, self.count = [], [], 0

    def add(self, *parts):
        self.body.extend(parts)

    def frames(self, steps, seconds=None, ease="ease-in-out", once=False, delay=0):
        """steps: [(second, css)]. Returns the class that plays them."""
        total = seconds or self.seconds
        self.count += 1
        name = f"a{self.count}"
        rules = "".join(f"{at / total * 100:.3f}%{{{css}}}" for at, css in steps)
        times = "1 both" if once else "infinite"
        self.css.append(f"@keyframes {name}{{{rules}}}.{name}{{animation:{name} {total}s {ease} {delay}s {times}}}")
        return name

    def shown(self, start, end, still=False):
        """Visible only between two moments. `still` is what is left without motion."""
        # What is there from the first moment doesn't fade in.
        steps = [(0, "opacity:1")] if not start else [(0, "opacity:0"), (start - 0.01, "opacity:0"), (start + 0.18, "opacity:1")]
        steps += [ (end - 0.18, "opacity:1"), (end, "opacity:0"), (self.seconds, "opacity:0")]
        name = self.frames(steps)
        self.css.append(f".{name}{{opacity:{int(still)}}}")
        return name

    def text(self, x, y, content, size, fill, name="D", middle=False, **more):
        """Letters as drawings. A font inside an image loads late, and the words would be missing for a while."""
        font, letters, glyphs, units = face(name)
        scale, pen = size / units, SVGPathPen(glyphs, lambda n: f"{n:.1f}".rstrip("0").rstrip("."))
        at = x - wide(content, size, name) / 2 if middle else x
        for c in content:
            glyphs[letters[ord(c)]].draw(TransformPen(pen, (scale, 0, 0, -scale, at, y)))
            at += font["hmtx"][letters[ord(c)]][0] * scale
        extra = "".join(f' {key.replace("_", "-")}="{value}"' for key, value in more.items())
        return f'<path d="{pen.getCommands()}" fill="{fill}"{extra}/>'

    def save(self, name):
        width, height = self.size
        # The page asks for "file.svg#still" when somebody wants less motion: an image can't know it by itself.
        css = "".join(self.css) + "#still:target *{animation:none!important}"
        style = ".foot{transform-box:fill-box;transform-origin:50% 100%}.mid{transform-box:fill-box;transform-origin:50% 50%}" + css
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" id="still" role="img">'
            f"<title>{self.title}</title><style>{style}</style>"
            f'<clipPath id="page"><rect width="{width}" height="{height}" rx="18"/></clipPath><g clip-path="url(#page)">'
            + "".join(self.body)
            + "</g></svg>"
        )
        (OUT / name).write_text(svg)
        print(f"{name:22} {len(svg) // 1024} KB")


def image(href, x, y, width, height, **more):
    extra = "".join(f' {key.rstrip("_").replace("_", "-")}="{value}"' for key, value in more.items())
    return f'<image href="{href}" x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}"{extra}/>'


ENVELOPE = (
    f'<rect x="-31" y="-21" width="62" height="42" rx="6" fill="#fff" stroke="{INK}" stroke-width="5"/>'
    f'<path d="M-28-17 0 5 28-17" fill="none" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
)


def tiles(scene, y, size, dim, seconds):
    """A curb of painted tiles that goes by: bulb, key, envelope and bike."""
    row, _ = picture(ART / "azulejos.webp", size * 1.6, dim, box=(0, 256, 1024, 512))
    width, across = size * 4, scene.size[0]
    move = scene.frames([(0, "transform:translateX(0)"), (seconds, f"transform:translateX(-{width}px)")], seconds, "linear")
    copies = "".join(image(row, i * width, y, width, size) for i in range(math.ceil(across / width) + 1))
    return f'<rect y="{y - 4}" width="{across}" height="{size + 8}" fill="{INK}"/><g class="{move}">{copies}</g>'


def hero(night):
    """Somebody books a flat. The second time a piece is broken, and nothing gets lost."""
    scene = Scene(1000, 880, 27, "You press a button. I build what happens behind it.")
    sky, sun, dim, words, wall = ("#2c2474", "#fff0c2", 0.72, "#fff", "#b9b3e6") if night else (OCHRE, ORANGE, 1, INK, "#fff")
    scene.add(f'<rect width="1000" height="880" fill="{sky}"/><circle cx="{878 if night else 886}" cy="{216 if night else 350}" r="{44 if night else 190}" fill="{sun}"/>')
    tower, ratio = picture(ART / "giralda.webp", 1000, dim, 76)
    scene.add(image(tower, 856, 164, 562 * ratio, 562))
    street, ratio = picture(ART / "street.webp", 300, dim, 74)
    scene.add(*(image(street, i * 150 * ratio, 574, 150 * ratio + 0.5, 150) for i in range(math.ceil(1000 / 150 / ratio))))
    row, _ = picture(ART / "azulejos.webp", 80, dim, box=(0, 256, 1024, 512))
    scene.add(f'<rect y="722" width="1000" height="60" fill="{INK}"/>', *(image(row, i * 200, 726, 200.5, 50) for i in range(5)))
    scene.add(f'<rect y="780" width="1000" height="100" fill="{ROAD}"/>')
    for i, line in enumerate(("You press a button.", "I build what happens behind it.")):
        scene.add(scene.text(38, 64 + i * 58, line, 54, words))

    def on(*windows, still=False, level=1.0, other=0.0):
        """Only visible in some windows of the loop."""
        inside = [any(a <= 0 for a, _ in windows)]
        steps = [(0, f"opacity:{level if inside[0] else other}")]
        for a, b in windows:
            if a > 0:
                steps += [(a - 0.01, f"opacity:{other}"), (a + 0.12, f"opacity:{level}")]
            if b < scene.seconds:
                steps += [(b - 0.01, f"opacity:{level}"), (b + 0.12, f"opacity:{other}")]
        steps.append((scene.seconds, f"opacity:{level if windows[-1][1] >= scene.seconds else other}"))
        name = scene.frames(steps, ease="linear")
        scene.css.append(f".{name}{{opacity:{level if still else other}}}")
        return name

    def bump(*moments):
        steps = [(0, "transform:none")]
        for at in moments:
            steps += [(at, "transform:none"), (at + 0.13, "transform:scale(1.16,.9)"), (at + 0.26, "transform:scale(.95,1.08)"), (at + 0.4, "transform:none")]
        return scene.frames(steps + [(scene.seconds, "transform:none")])

    # The same units as the drawing of the site, a little bigger: a house open at the front.
    big = 1.2
    scene.add(f'<g transform="translate(64 170) scale({big})" stroke-linejoin="round" stroke-linecap="round">')
    tiled, _ = picture(ART / "roof.webp", 150)
    scene.add(
        f'<g stroke="{INK}"><path d="M576-14V20M552-6l48-10M558-14l6 12M580-19l6 12M594-22l6 12" fill="none" stroke-width="4"/>'
        f'<g fill="{wall}" stroke-width="5"><path d="M494 30v-34h34v34z"/><path d="M487-14h48v11h-48z"/><rect x="250" y="66" width="380" height="430" stroke-width="6"/></g>'
        f'<rect x="247" y="476" width="386" height="30" fill="{COBALT}" stroke-width="6"/></g>',
        image(tiled, 234, 4, 412, 68),
    )

    # The lights are on until somebody presses. Then each room waits for the booking.
    ROOMS = {
        "code": ((262, 80, 356, 218), "#a9d3ff", [(0, 1.9), (2.6, 12), (13.9, 27)]),
        "data": ((506, 312, 112, 156), ORANGE, [(0, 1.9), (4.3, 12), (15.4, 27)]),
        "queue": ((384, 312, 112, 156), "#58c98f", [(0, 1.9), (6, 12), (16.9, 27)]),
        "notices": ((262, 312, 112, 156), OCHRE, [(0, 1.9), (7.7, 12), (21.4, 27)]),
    }
    dark = lambda lights: [(a[1], b[0]) for a, b in zip(lights, lights[1:])]
    for (x, y, width, height), light, lights in ROOMS.values():
        box = f'x="{x}" y="{y}" width="{width}" height="{height}"'
        scene.add(f'<rect {box} fill="{ROAD}"/><rect {box} fill="{light}" class="{on(*lights, still=True)}"/>')
        if x == 262 and y == 312:
            scene.add(f'<rect {box} fill="#7d1b2c" class="{on((12, 21.4))}"/>')
        scene.add(f'<rect {box} fill="none" stroke="{INK}" stroke-width="5"/>')
    scene.add(f'<path d="M222 206H602V404H222" fill="none" stroke="{INK}" stroke-width="20"/><path d="M222 206H602V404H222" fill="none" stroke="#8f87d6" stroke-width="10"/>')

    def part(x, y, height, name, label, at, room, moments):
        """What is in a room. It is in the dark until the booking gets there."""
        lights = ROOMS[room][2]
        if name:
            href, ratio = picture(ART / f"things/{name}.webp", height * 2.1)
            black, _ = picture(ART / f"things/{name}.webp", height * 1.2, shadow=True)
            box = (x - height * ratio / 2, y - height / 2, height * ratio, height)
            drawn, shade = image(href, *box), image(black, *box)
            word = lambda fill: scene.text(ROOMS[room][0][0] + (43 if room == "data" else 56), at, label, 20, fill, middle=True)
        else:
            place = 'transform="translate(-24 68) scale(1.13)"'
            drawn = (
                f'<g stroke="{INK}" stroke-width="6" {place}><path d="M312 160h28l6 18h-40z" fill="#fff"/><rect x="270" y="80" width="112" height="82" rx="10" fill="{ORANGE}"/>'
                f'<rect x="281" y="91" width="90" height="60" rx="4" fill="{INK}"/><path d="M307 108l-14 13 14 13M345 108l14 13-14 13M332 105l-12 32" fill="none" stroke="#7ff0b8"/></g>'
            )
            shade = f'<path {place} d="M267 77h118v88h-39l6 16h-52l6-16h-39z" fill="{INK}"/>'
            word = lambda fill: scene.text(276, at, label, 25, fill)
        scene.add(f'<g class="mid {bump(*moments)}">', drawn, f'<g class="{on(*dark(lights), level=0.5)}">{shade}</g></g>')
        scene.add(f'<g class="{on(*lights, still=True)}">{word(INK)}</g><g class="{on(*dark(lights))}">{word("#fff")}</g>')

    part(344, 206, 0, None, "My code", 118, "code", (2.6, 13.9))
    part(548, 404, 92, "database", "Data", 338, "data", (4.3, 15.4))
    part(440, 403, 100, "queue", "Queue", 338, "queue", (6, 16.9))
    part(318, 405, 94, "broadcast", "Notices", 338, "notices", (7.7, 12.1, 21.4, 22.7))
    scene.add(f'<g class="{on((12, 21.4))}"><circle cx="352" cy="382" r="21" fill="#e5342c" stroke="{INK}" stroke-width="5"/><path d="M344 374l16 16m0-16-16 16" stroke="#fff" stroke-width="6"/></g>')

    # He types only while something is broken.
    him, ratio = picture(ART / "laptop.webp", 460)
    shake, blink = [(0, "transform:none"), (19.2, "transform:none")], [(0, "opacity:0"), (19.2, "opacity:0")]
    for k in range(1, 18):
        shake.append((19.2 + k * 0.12, "transform:translateY(-3px) rotate(.8deg)" if k % 2 else "transform:none"))
        blink.append((19.2 + k * 0.12, f"opacity:{int(k % 4 < 2)}"))
    keys = scene.frames(blink + [(21.4, "opacity:0"), (27, "opacity:0")], ease="step-end")
    scene.css.append(f".{keys}{{opacity:0}}")
    scene.add(image(him, 498 - 104 * ratio, 88, 208 * ratio, 208, class_="foot " + scene.frames(shake + [(21.4, "transform:none"), (27, "transform:none")], ease="linear")))
    scene.add(f'<path class="{keys}" d="M424 120l-10 10 10 10M574 120l10 10-10 10" fill="none" stroke="{INK}" stroke-width="7"/>')

    # The phone.
    scene.add(
        f'<rect x="10" y="16" width="220" height="482" rx="34" fill="{INK}" stroke="{INK}" stroke-width="5"/><rect x="21" y="29" width="198" height="456" rx="23" fill="#fff"/><rect x="92" y="36" width="56" height="11" rx="5.5" fill="{INK}"/>'
        f'<rect x="33" y="60" width="174" height="138" rx="13" fill="#a9d3ff"/><path d="M70 180v-46l50-36 50 36v46z" fill="{ORANGE}" stroke="{INK}" stroke-width="6"/><rect x="106" y="146" width="28" height="34" fill="#fff" stroke="{INK}" stroke-width="5"/>',
        scene.text(34, 232, "Flat in Seville", 20, INK),
        '<path d="M37 255h104" stroke="#c9c6dd" stroke-width="10"/>',
    )
    press = scene.frames([(0, "transform:none"), (1.6, "transform:none"), (1.75, "transform:scale(.93)"), (1.95, "transform:none"), (12.9, "transform:none"), (13.05, "transform:scale(.93)"), (13.25, "transform:none"), (27, "transform:none")])
    button = lambda fill, label: f'<rect x="31" y="284" width="178" height="86" rx="18" fill="{fill}" stroke="{INK}" stroke-width="6"/>' + scene.text(120, 336, label, 25, "#fff", middle=True)
    scene.add(f'<g class="mid {press}">', button("#6a6396", "Book"))
    scene.add(f'<g class="{on((0, 1.9), (12, 13.2))}">', button("#0f7d4d", "Book"), "</g>")
    scene.add(f'<g class="{on((4.3, 12), (15.4, 27), still=True)}">', button(COBALT, "Booked"), "</g></g>")
    scene.add(f'<g class="{on((9.4, 12), (24.2, 27), still=True)}"><rect x="31" y="392" width="178" height="72" rx="14" fill="#a9d3ff" stroke="{INK}" stroke-width="5"/>', scene.text(120, 435, "See you soon", 19, INK, middle=True), "</g>")

    # The booking goes round the machine: (when it leaves, where from, where to).
    button_, code, data, queue, notices, phone = (120, 327), (344, 206), (548, 404), (440, 404), (318, 404), (130, 428)
    at = lambda spot, seen=1, size=1: f"opacity:{seen};transform:translate({spot[0]}px,{spot[1]}px) scale({size})"
    trip = [(0, at(button_, 0))]
    for leaves in ((1.9, 3.6, 5.3, 7.0, 8.7), (13.2, 14.7, 16.2, 22.0, 23.5)):
        for k, (when, a, b) in enumerate(zip(leaves, (button_, code, data, queue, notices), (code, data, queue, notices, phone))):
            if k == 0:  # out of the phone by the pipe
                trip += [(when - 0.02, at(a, 0)), (when, at(a)), (when + 0.45, at((238, 206)))]
            else:
                trip.append((when, at(a)))
            if k == 1:  # behind him, and down to the ground floor
                trip += [(when + 0.4, at((602, 206))), (when + 0.63, at((602, 404)))]
            trip.append((when + 0.7, at(b, 0, 0.4) if b == phone else at(b)))
        trip.append((leaves[-1] + 0.72, at(button_, 0)))
    note = scene.frames(trip + [(27, at(button_, 0))])
    scene.css.append(f".{note}{{opacity:0}}")
    scene.add(f'<g class="{note}"><rect x="-25" y="-20" width="50" height="40" rx="7" fill="{OCHRE}" stroke="{INK}" stroke-width="6"/><path d="M-14-6H14M-14 6H4" stroke="{INK}" stroke-width="5"/></g>')
    away, near = "opacity:0;transform:translate(190px,470px)", "opacity:1;transform:translate(128px,342px)"
    taps = [(0, away)]
    for tap in (1.75, 13.05):
        taps += [(tap - 1, away), (tap - 0.25, near), (tap, near + " scale(.88)"), (tap + 0.2, near), (tap + 0.6, away)]
    finger = scene.frames(taps + [(27, away)])
    scene.css.append(f".{finger}{{opacity:0}}")
    scene.add(f'<path class="{finger}" d="M0 0c4-3 9-1 11 3l10 22 4-2c6-2 12 0 15 5l9 20c3 7 0 15-7 18l-12 6c-6 3-13 1-18-4L-8 44c-6-8 3-15 10-10l6 5L-4 9c-2-4 0-8 4-9z" fill="#ffc9a3" stroke="{INK}" stroke-width="5"/></g>')

    says = [
        (0, 1.9, "Somebody presses it.", "Now look behind it."),
        (1.9, 3.6, "My code gets the booking.", ""),
        (3.6, 5.3, "It saves it.", "Now it's booked."),
        (5.3, 7.0, "It leaves the message", "in the queue."),
        (7.0, 8.7, "And the message goes out.", ""),
        (8.7, 12, "Done.", "You only saw a button."),
        (12, 13.2, "Again, with a broken piece.", ""),
        (13.2, 14.7, "My code gets the booking.", ""),
        (14.7, 16.2, "It saves it.", "Now it's booked."),
        (16.2, 19.2, "The notices broke.", "The message waits in the queue."),
        (19.2, 21.9, "I find the fault", "and fix it."),
        (21.9, 23.5, "The message goes on", "from where it was."),
        (23.5, 27, "It arrived.", "The customer noticed nothing."),
    ]
    for start, end, first, second in says:
        rows = [(first, 822), (second, 862)] if second else [(first, 842)]
        # One sentence leaves before the next one comes.
        window = (start and start + 0.12, end if end == 27 else end - 0.14)
        scene.add(f'<g class="{on(window, still=end == 27)}">', *(scene.text(38, y, line, 34, "#fff") for line, y in rows), "</g>")
    scene.save(f"hero-{'night' if night else 'day'}.svg")


def canal(night):
    scene = Scene(1000, 620, 17, "Seven services on one canal")
    sky, dim = ("#1b2a7a", 0.8) if night else ("#a9d3ff", 1)
    names = ["bookings", "checkin", "locks", "finance", "users", "messages", "operations"]
    labels = ["Bookings", "Check-in", "Locks", "Finance", "Users", "Messages", "Operations"]
    wide, gap, ground = 124, 13, 442
    door = [31 + i * (wide + gap) + wide / 2 for i in range(7)]
    roof, hops = {}, {1: [3.1, 14.0], 2: [11.0]}  # when an envelope goes in
    scene.add(f'<rect width="1000" height="620" fill="{sky}"/>')
    if night:
        scene.add('<circle cx="930" cy="52" r="26" fill="#fff0c2"/>')
    for i, name in enumerate(names):
        href, ratio = picture(ART / f"houses/{name}.webp", 640, dim, 78)
        height = wide / ratio
        roof[i] = ground - height
        steps = [(0, "transform:none")]
        for at in hops.get(i, []):
            steps += [(at, "transform:none"), (at + 0.13, "transform:scale(1.07,.93)"), (at + 0.28, "transform:scale(.97,1.04)"), (at + 0.42, "transform:none")]
        play = scene.frames(steps + [(17, "transform:none")]) if len(steps) > 1 else ""
        scene.add(f'<g class="foot {play}">', image(href, door[i] - wide / 2, roof[i], wide, height))
        if name == "locks":
            dark, _ = picture(ART / "houses/locks.webp", 640, shadow=True)
            off = scene.frames([(0, "opacity:0"), (3.9, "opacity:0"), (4.0, "opacity:.8"), (4.1, "opacity:.2"), (4.25, "opacity:.8"), (9.6, "opacity:.8"), (9.7, "opacity:.1"), (9.85, "opacity:.7"), (10, "opacity:0"), (17, "opacity:0")], ease="linear")
            scene.css.append(f".{off}{{opacity:0}}")
            scene.add(image(dark, door[i] - wide / 2, roof[i], wide, height, class_=off))
        scene.add("</g>")
    # Asleep.
    for k in range(3):
        z = scene.frames([(0, "opacity:0;transform:translate(0,0)"), (0.5, "opacity:1"), (1.7, "opacity:0;transform:translate(20px,-34px)"), (1.8, "opacity:0;transform:translate(20px,-34px)")], 1.8, "linear", delay=-0.6 * k)
        scene.css.append(f".{z}{{opacity:0}}")
        nap = scene.shown(4.4, 9.7)
        scene.add(f'<g class="{nap}"><g class="{z}">', scene.text(door[2] + 22, roof[2] + 26, "z", 30 + k * 5, "#fff", stroke=INK, stroke_width=9, paint_order="stroke", stroke_linejoin="round"), "</g></g>")

    def flight(a, b, start, stays=0.0):
        """From door to door, over the roofs. `stays`: how long it waits outside."""
        low, high = ground - 62, min(roof[a], roof[b]) - 46
        steps = [(0, f"opacity:0;transform:translate({door[a]}px,{low}px) scale(.3)")]
        steps.append((start, steps[0][1]))
        for k in range(1, 21):
            p, q = k / 20, 1 - k / 20
            across = door[a] * (q**3 + 3 * q * q * p) + door[b] * (3 * q * p * p + p**3)
            down = low * q**3 + high * 3 * q * p + low * p**3
            size = min(1, 0.3 + math.sin(math.pi * p) * 2) if not stays or p < 0.5 else 1
            ease = 0.5 - math.cos(math.pi * p) / 2
            steps.append((start + 1.6 * ease, f"opacity:1;transform:translate({across:.1f}px,{down:.1f}px) rotate({math.sin(p * 9) * 7 * (1 - (p == 1)):.1f}deg) scale({size:.2f})"))
        end = start + 1.6
        rest = f"translate({door[b]}px,{low}px)"
        while stays > 0.9:  # a little jump at the door, now and then
            steps += [(end + 0.6, f"transform:{rest}"), (end + 0.75, f"transform:{rest} translateY(-12px)"), (end + 0.9, f"transform:{rest}")]
            end, stays = end + 0.9, stays - 0.9
        steps += [(end + 0.1, f"opacity:1;transform:{rest}"), (end + 0.3, f"opacity:0;transform:{rest} scale(.2)"), (17, f"opacity:0;transform:{rest} scale(.2)")]
        play = scene.frames(steps, ease="linear")
        return f'<g class="letter {play}">{ENVELOPE}</g>'

    scene.add(flight(0, 1, 1.5), flight(1, 2, 4.4, stays=4.5), flight(2, 1, 12.4))
    # Without motion, one envelope hangs between two houses.
    scene.css.append(".alone,#still:target .letter{opacity:0}#still:target .alone{opacity:1}")
    scene.add(f'<g class="alone" transform="translate({(door[0] + door[1]) / 2} {roof[0] - 6}) rotate(6)"><g>{ENVELOPE}</g></g>')

    scene.add(f'<rect y="{ground - 3}" width="1000" height="54" fill="{INK}"/><rect y="{ground + 4}" width="1000" height="42" fill="{ROAD}"/>')
    for i, label in enumerate(labels):
        scene.add(scene.text(door[i], ground + 33, label, 22, "#fff", "O", middle=True))
    scene.add(f'<rect y="{ground + 50}" width="1000" height="180" fill="{COBALT}"/>')
    says = [
        (0, 3.1, "A new booking leaves for Check-in.", ""),
        (3.1, 6.1, "The guests are registered.", "Locks has to prepare the door code."),
        (6.1, 9.8, "Locks is off, so the message waits.", "It is not lost."),
        (9.8, 12.2, "Locks is back.", "It opens what was waiting."),
        (12.2, 16.8, "The door code is sent.", "It was late, but it arrived."),
    ]
    for start, end, first, second in says:
        scene.add(f'<g class="{scene.shown(start, end, still=end > 16)}">', scene.text(40, 548, first, 38, "#fff"), scene.text(40, 592, second, 29, "#d5e2ff", "O"), "</g>")
    scene.save(f"canal-{'night' if night else 'day'}.svg")


def poster(name, file, label, order, look=0):
    """A drawing that turns round and shows the real site. `look`: which part of it, from top (0) to bottom (1)."""
    scene = Scene(320, 520, 12, label)
    front, shot = Image.open(ART / f"deck-{file}.webp"), Image.open(SITE / f"src/assets/{file}.jpg")

    def fit(path, size, top):
        width, height = size
        wanted, tall = width * 420 / 280, height
        cut = (tall - wanted) * top
        return picture(path, 640, box=(0, round(cut), width, round(cut + wanted)), quality=78)[0]

    faces = [fit(ART / f"deck-{file}.webp", front.size, 0.5), fit(SITE / f"src/assets/{file}.jpg", shot.size, look)]
    begin = 1.2 + order * 0.9
    turn = {0: "scaleX(1)", 1: "scaleX(0)"}
    hidden, seen = f"transform:{turn[1]}", f"transform:{turn[0]}"
    fronts = scene.frames([(0, seen), (begin, seen), (begin + 0.25, hidden), (begin + 5, hidden), (begin + 5.25, seen), (12, seen)])
    backs = scene.frames([(0, hidden), (begin + 0.25, hidden), (begin + 0.5, seen), (begin + 4.75, seen), (begin + 5, hidden), (12, hidden)])
    scene.css.append(f".{backs}{{transform:scaleX(0)}}")
    lean = 1.6 if order % 2 else -1.6
    swing = scene.frames([(0, f"transform:rotate({lean}deg)"), (3, f"transform:rotate({-lean / 2}deg)"), (6, f"transform:rotate({lean}deg)")], 6)
    scene.css.append(f".{swing}{{transform-origin:160px 20px;transform:rotate({lean}deg)}}")
    scene.add(f'<g class="{swing}">', f'<rect x="12" y="24" width="296" height="484" rx="8" fill="#fff" stroke="{INK}" stroke-width="5"/>')
    for href, play in zip(faces, (fronts, backs)):
        scene.add(f'<g class="mid {play}">', image(href, 22, 34, 276, 414, preserveAspectRatio="xMidYMin slice"), f'<rect x="22" y="34" width="276" height="414" fill="none" stroke="{INK}" stroke-width="3"/></g>')
    size = min(30, 400 / len(label))
    scene.add(scene.text(160, 488, label, round(size, 1), INK, middle=True))
    tape = ORANGE if order % 2 else OCHRE
    scene.add(f'<path d="M108 8 212 14 210 44 106 38z" fill="{tape}" fill-opacity=".9"/></g>')
    scene.save(f"poster-{name}.svg")


def walk():
    """He carries the letter from one scene to the next."""
    scene = Scene(1000, 150, 22, "He walks on with the letter")
    href, ratio = picture(ART / "viajero.webp", 190)
    row, _ = picture(ART / "azulejos.webp", 60, box=(0, 256, 1024, 512))
    scene.add(f'<rect y="108" width="1000" height="42" fill="{INK}"/>', *(image(row, i * 152, 110, 152, 38) for i in range(7)))
    go = scene.frames([(0, "transform:translateX(-130px)"), (22, "transform:translateX(1010px)")], ease="linear")
    scene.css.append(f".{go}{{transform:translateX(440px)}}")
    step = scene.frames([(0, "transform:rotate(-2.5deg)"), (0.3, "transform:translateY(-4px)"), (0.6, "transform:rotate(2.5deg)"), (0.9, "transform:translateY(-4px)"), (1.2, "transform:rotate(-2.5deg)")], 1.2)
    scene.add(f'<g class="{go}">', image(href, 0, 16, 98 * ratio, 98, class_=f"foot {step}"), "</g>")
    scene.save("walk.svg")


def laptop():
    """The stickers of the site, one by one. When the lid is full they fall, and it starts again."""
    scene = Scene(1000, 556, 17, "What I use, as stickers on a laptop")
    line = f'stroke="{INK}" stroke-width="6"'
    scene.add(
        f'<path d="M50 516V38Q50 6 82 6H918Q950 6 950 38V516Z" fill="#c3cdf0" {line}/>',
        f'<path d="M14 514H986V528Q986 550 964 550H36Q14 550 14 528Z" fill="#9fabda" {line}/><path d="M420 514H580V521H420Z" fill="{INK}"/>',
    )
    size, dice = 92, random.Random(5)
    slogans = {"need": "Do we need it?", "proof": "A 200 is not proof"}

    def draw(one):
        """The sticker around 0,0, with its width."""
        back, ink = one.get("back"), one.get("ink")
        logo = lambda x, side: f'<g transform="translate({x - side / 2:.1f} {-side / 2:.1f}) scale({side / one["box"]:.4f})">' + "".join(f'<path fill="{fill}" d="{d}"/>' for fill, d in one["paths"]) + "</g>"
        paper = lambda width, height, round_: (
            f'<rect x="{-width / 2:.1f}" y="{-height / 2:.1f}" width="{width:.1f}" height="{height:.1f}" rx="{round_:.1f}" fill="#fff" stroke="{INK}" stroke-width="6" paint-order="stroke"/>'
            f'<rect x="{-width / 2 + 5:.1f}" y="{-height / 2 + 5:.1f}" width="{width - 10:.1f}" height="{height - 10:.1f}" rx="{max(round_ - 5, 0):.1f}" fill="{back}"/>'
        )
        shape = one["shape"]
        if shape == "round":
            return paper(size, size, size / 2) + logo(0, size * 0.58), size
        if shape == "square":
            return paper(size * 0.92, size * 0.92, size * 0.22) + logo(0, size * 0.6), size * 0.92
        if shape == "pill":
            long, side = wide(one["name"], 20), size * 0.32 if "paths" in one else 0
            width = long + side + (10 if side else 0) + 38
            color = ink or one["paths"][0][0]
            return paper(width, size * 0.66, size * 0.33) + (logo(-width / 2 + 17 + side / 2, side) if side else "") + scene.text(width / 2 - 20 - long, 7, one["name"], 20, color), width
        if shape in ("word", "say"):
            words, letters = (one["word"], 38) if shape == "word" else (slogans[one["id"]], 23)
            width = wide(words, letters) + 38
            return paper(width, letters + 32, 14) + scene.text(0, letters * 0.36, words, letters, ink, middle=True), width
        if shape == "hexagon":
            hexagon = "M50 5 89 27.5v45L50 95 11 72.5v-45z"
            inside = f'<path d="M50 32 66 41v18L50 68 34 59V41z" fill="{ink}"/><path d="M50 32V17M66 59l13 7.5M34 59l-13 7.5" stroke="{ink}" stroke-width="6"/>'
            return f'<g transform="translate(-50 -50)" stroke-linejoin="round" stroke-linecap="round"><path d="{hexagon}" fill="#fff" stroke="{INK}" stroke-width="16"/><path d="{hexagon}" fill="{back}" stroke="#fff" stroke-width="9"/>{inside}</g>', 100
        href, ratio = picture(ART / f"things/{one['art']}.webp", size * 1.7)
        return image(href, -size * ratio / 2, -size / 2, size * ratio, size), size * ratio

    rows, row, used = [], [], 0
    for one in json.loads((SITE / "src/data/stickers.json").read_text()):
        body, width = draw(one)
        if used + width > 850:
            rows, row, used = [*rows, row], [], 0
        row.append((body, width))
        used += width + 11
    rows.append(row)
    step, count = 490 / len(rows), 0
    for i, row in enumerate(rows):
        x = 500 - (sum(width for _, width in row) + 11 * (len(row) - 1)) / 2
        for body, width in row:
            at, falls = 0.2 + count * 0.24, 14.6 + dice.random() * 0.9
            turn, spin = dice.uniform(-10, 10), dice.choice((-1, 1)) * dice.uniform(60, 200)
            on, off = f"opacity:1;transform:rotate({turn:.1f}deg)", f"opacity:0;transform:rotate({turn + 22:.1f}deg) scale(2)"
            play = scene.frames([(0, off), (at, off), (at + 0.2, f"opacity:1;transform:rotate({turn:.1f}deg) scale(.93)"), (at + 0.32, on), (falls, on + ";animation-timing-function:cubic-bezier(.5,0,.9,.6)"), (falls + 0.9, f"opacity:1;transform:translateY(620px) rotate({spin:.0f}deg)"), (falls + 0.91, off), (17, off)], ease="ease-out")
            scene.css.append(f".{play}{{transform:rotate({turn:.1f}deg)}}")
            scene.add(f'<g transform="translate({x + width / 2:.1f} {17 + step * (i + 0.5) + dice.uniform(-5, 5):.1f})"><g class="{play}">{body}</g></g>')
            x, count = x + width + 11, count + 1
    scene.save("laptop.svg")


def likes():
    """What he does when he closes the laptop, all on the same beat."""
    scene = Scene(1000, 330, 4, "When I close the laptop")
    beat, floor = 60 / 148, 262
    scene.add(f'<rect width="1000" height="330" fill="{OCHRE}"/>')
    waves = [scene.frames([(0, "transform:scaleY(.25)"), (beat * a, "transform:scaleY(1)"), (beat * b, "transform:scaleY(.45)"), (beat * c, "transform:scaleY(.85)"), (beat * 4, "transform:scaleY(.25)")], beat * 4) for a, b, c in ((1, 2, 3), (0.5, 1.5, 3), (1.5, 2.5, 3.5), (0.7, 2, 2.7), (1, 1.7, 3.2))]
    for i in range(32):
        tall = 90 + (i * 53) % 120
        scene.add(f'<rect class="foot {waves[i * 3 % 5]}" x="{8 + i * 31}" y="{floor - tall}" width="22" height="{tall}" rx="4" fill="{ORANGE}" fill-opacity=".45"/>')
    scene.add(f'<rect y="{floor}" width="1000" height="68" fill="{INK}"/>')
    people = [("gym", "The gym"), ("games", "Video games"), ("films", "Films"), ("books", "Philosophy"), ("travel", "Travelling"), ("boards", "Building things")]
    hop = [scene.frames([(0, "transform:translateY(0) scale(1.03,.96)"), (beat * 0.45, f"transform:translateY(-{high}px) scale(.98,1.02)"), (beat, "transform:translateY(0) scale(1.03,.96)")], beat, "ease-in-out", delay=-beat * late) for high, late in ((13, 0), (9, 0.5))]
    for i, (name, label) in enumerate(people):
        middle = 86 + i * 165.6
        # The site shows this one in another way, so the drawing lives here.
        file = OUT / "art/books.webp" if name == "books" else ART / f"likes/{name}.webp"
        height = {"gym": 206, "games": 160, "films": 176, "books": 222, "travel": 178, "boards": 184}[name]
        href, ratio = picture(file, height * 1.7)
        if height * ratio > 158:
            height = 158 / ratio
        scene.add(image(href, middle - height * ratio / 2, floor + 5 - height, height * ratio, height, class_=f"foot {hop[i % 2]}"))
        scene.add(scene.text(middle, floor + 42, label, 22, "#fff", "O", middle=True))
    scene.save("likes.svg")


def arrival():
    scene = Scene(1000, 560, 15, "Arrived. Write to me")
    scene.add('<rect width="1000" height="560" fill="#141037"/><circle cx="905" cy="84" r="46" fill="#fff0c2"/>')
    for i in range(26):
        x, y = (i * 197 + 61) % 980 + 10, (i * 83 + 17) % 230 + 12
        star = scene.frames([(0, "opacity:.9"), (1.6, "opacity:.15"), (3.2, "opacity:.9")], 3.2, delay=-(i * 0.7) % 3.2) if i < 5 else f"a{scene.count - i % 5}"
        scene.add(f'<circle cx="{x}" cy="{y}" r="{1.6 + i % 3 * 0.7}" fill="#fff" class="{star}"/>')
    city, ratio = picture(ART / "holanda.webp", 400, quality=74)
    tall = 1040 / ratio
    scene.add(image(city, -20, 440 - tall, 1040, tall), f'<rect y="436" width="1000" height="10" fill="{ORANGE}"/><rect y="446" width="1000" height="114" fill="#101f6b"/>')
    wave = scene.frames([(0, "transform:translateX(-7px)"), (2, "transform:translateX(7px)"), (4, "transform:translateX(-7px)")], 4)
    scene.add(f'<g opacity=".3" class="{wave}"><g transform="translate(0 892) scale(1 -1)">', image(city, -20, 446 - tall, 1040, tall), "</g></g>")
    for i in range(6):
        drift = scene.frames([(0, "transform:translateX(0)"), (3 + i * 0.4, "transform:translateX(46px)"), (6 + i * 0.8, "transform:translateX(0)")], 6 + i * 0.8)
        scene.add(f'<path class="{drift}" d="M{(i * 173 + 40) % 900} {466 + i * 15}h{60 + i % 3 * 34}" stroke="#a9d3ff" stroke-opacity=".45" stroke-width="4" stroke-linecap="round"/>')
    scene.add(scene.text(48, 112, "Arrived.", 84, "#fff"))

    # The letter: shut, until he gets there.
    opens, shuts = 4.6, 12.4
    up = scene.frames([(0, "transform:translateY(150px)"), (opens + 0.3, "transform:translateY(150px)"), (opens + 1, "transform:translateY(-10px)"), (opens + 1.25, "transform:translateY(0)"), (shuts, "transform:translateY(0)"), (shuts + 0.5, "transform:translateY(150px)"), (15, "transform:translateY(150px)")])
    flap = scene.frames([(0, "transform:scaleY(1)"), (opens, "transform:scaleY(1)"), (opens + 0.35, "transform:scaleY(-.66)"), (shuts + 0.45, "transform:scaleY(-.66)"), (shuts + 0.8, "transform:scaleY(1)"), (15, "transform:scaleY(1)")])
    behind = scene.frames([(0, "opacity:0"), (opens + 0.17, "opacity:0"), (opens + 0.18, "opacity:1"), (shuts + 0.62, "opacity:1"), (shuts + 0.63, "opacity:0"), (15, "opacity:0")], ease="step-end")
    ahead = scene.frames([(0, "opacity:1"), (opens + 0.18, "opacity:0"), (shuts + 0.63, "opacity:1"), (15, "opacity:1")], ease="step-end")
    scene.css.append(f".{flap}{{transform-origin:0 170px;transform:scaleY(-.66)}}.{behind}{{opacity:1}}.{ahead}{{opacity:0}}")
    hover = scene.frames([(0, "transform:translateY(0)"), (1.7, "transform:translateY(-8px)"), (3.4, "transform:translateY(0)")], 3.4)
    line = f'stroke="{INK}" stroke-width="6" stroke-linejoin="round"'
    lid = f'<g class="{flap}"><path d="M473 170H867L682 298Q670 306 658 298Z" fill="#fff" {line}/><circle cx="670" cy="288" r="19" fill="{ORANGE}" {line}/></g>'
    scene.add(
        f'<g class="{hover}"><rect x="470" y="170" width="400" height="222" rx="10" fill="#a9d3ff" {line}/>',
        f'<g class="{behind}">{lid}</g>',
        f'<clipPath id="slot"><path d="M440-40H900V170L670 318 440 170Z M470 170H870V392H470Z"/></clipPath><g clip-path="url(#slot)"><g class="{up}"><rect x="494" y="74" width="352" height="240" rx="8" fill="#fff" {line}/>',
        scene.text(670, 134, "Write to me", 40, INK, middle=True),
        scene.text(670, 172, "jesusdediossanchez@gmail.com", 21, INK, "O", middle=True),
        f'</g></g><path d="M470 170 670 312 870 170V382Q870 392 860 392H480Q470 392 470 382Z" fill="#fff" {line}/><path d="M476 386 622 280M864 386 718 280" {line} stroke-linecap="round"/>',
        f'<g class="{ahead}">{lid}</g></g>',
    )
    # He walks in, waits, and walks on.
    href, ratio = picture(ART / "viajero.webp", 380)
    path = scene.frames([(0, "transform:translateX(-240px)"), (4.4, "transform:translateX(180px)"), (12.9, "transform:translateX(180px)"), (15, "transform:translateX(1010px)")], ease="linear")
    scene.css.append(f".{path}{{transform:translateX(180px)}}")
    pace = [(t / 10, f"transform:translateY({-6 if t // 3 % 2 else 0}px) rotate({2 if t // 6 % 2 else -2}deg)") for t in range(0, 45, 3)]
    away = [(t / 10, f"transform:translateY({-6 if t // 3 % 2 else 0}px) rotate({2 if t // 6 % 2 else -2}deg)") for t in range(132, 150, 3)]
    legs = scene.frames([*pace, (4.6, "transform:none"), (12.9, "transform:none"), *away, (15, "transform:none")])
    scene.add(f'<g class="{path}">', image(href, 0, 250, 196 * ratio, 196, class_=f"foot {legs}"), "</g>")
    scene.save("arrival.svg")


if __name__ == "__main__":
    for night in (False, True):
        hero(night)
        canal(night)
    for order, (name, file, label) in enumerate([("pifmaker", "pifmaker", "PIFMAKER"), ("bigvape", "bigvape", "Big Vape"), ("directo", "directo", "Directo"), ("nazareno", "nazareno", "Nazareno FS")]):
        poster(name, file, label, order, look=1 if name == "directo" else 0)
    walk()
    laptop()
    likes()
    arrival()
