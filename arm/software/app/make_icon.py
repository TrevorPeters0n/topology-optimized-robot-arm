"""Draws the app icon (robot_arm.ico) in the colours of the CAD: blue base, orange upper arm, green forearm, yellow gripper."""
from pathlib import Path
from PIL import Image, ImageDraw
S = 1024; BLUE, ORANGE, GREEN, YELLOW, DARK, WHITE = "#2a78d6", "#e0602a", "#1b9e68", "#eda100", "#2b3440", "#ffffff"

def draw(small):
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); k = 1.25 if small else 1.0
    d.rounded_rectangle((20, 20, S - 20, S - 20), 200, fill=WHITE, outline="#c3cad4", width=14)
    def bar(a, b, w, c): w = int(w * k); d.line((a, b), fill=c, width=w); [d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=c) for x, y in (a, b)]
    def dot(p, r): r *= k; d.ellipse((p[0] - r, p[1] - r, p[0] + r, p[1] + r), fill=WHITE)
    sh, el, wr = (330, 640), (470, 270), (745, 430)
    d.rounded_rectangle((150, 790, 510, 890), 30, fill=DARK); bar((330, 790), sh, 170, BLUE); bar(sh, el, 130, ORANGE); bar(el, wr, 110, GREEN)
    w = int(52 * k); d.line(((745, 430), (745, 560)), fill=YELLOW, width=w); d.line(((655, 575), (835, 575)), fill=YELLOW, width=w)
    for x in (655, 835): d.line(((x, 552), (x, 710)), fill=YELLOW, width=w)
    for p, r in ((sh, 42), (el, 34), (wr, 28)): dot(p, r)
    return im

if __name__ == "__main__":
    sizes = [256, 128, 64, 48, 32, 24, 16]; ims = [draw(s <= 48).resize((s, s), Image.LANCZOS) for s in sizes]
    ims[0].save(Path(__file__).with_name("robot_arm.ico"), sizes=[(s, s) for s in sizes], append_images=ims[1:]); print("robot_arm.ico written")
