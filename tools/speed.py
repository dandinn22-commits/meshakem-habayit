# -*- coding: utf-8 -*-
"""האצת האתר בטלפון. רץ אוטומטית בסוף gtag.py (אחרי כל בנייה), ואפשר גם לבד:
    python3 tools/speed.py .

מה הוא עושה בכל עמוד HTML:
1. מחליף את הגופנים של גוגל בגופנים שמאוחסנים באתר עצמו (assets/fonts), בלי בקשה לשרת חיצוני.
2. נותן לכל תמונה גרסאות WebP קטנות (srcset), כדי שהטלפון יוריד תמונה בגודל שהוא צריך.
3. בעמודים עם תמונת פתיחה – טוען אותה ראשונה (preload).
אם מוסיפים תמונה חדשה ל-img/, מריצים: python3 tools/speed.py . --images
"""
import sys, os, re, glob

# רוחבים לכל תמונה. תמונה שלא ברשימה מקבלת 480 ו-900.
WIDTHS = {
    "hero": [640, 960, 1280, 1920],
    "building": [800, 1200, 1600],
}
DEFAULT_WIDTHS = [480, 640, 900]
SIZES = {
    "hero": "100vw",
    "building": "(max-width:900px) 100vw, 66vw",
}
DEFAULT_SIZES = "(max-width:700px) 92vw, 450px"

FONT_FACES = [
    # (משפחה, משקל, קובץ, טווח תווים)
    ("Secular One", 400, "secular-one-hebrew-400-normal", "heb"),
    ("Secular One", 400, "secular-one-latin-400-normal", "lat"),
    ("Assistant", 400, "assistant-hebrew-400-normal", "heb"),
    ("Assistant", 400, "assistant-latin-400-normal", "lat"),
    ("Assistant", 600, "assistant-hebrew-600-normal", "heb"),
    ("Assistant", 600, "assistant-latin-600-normal", "lat"),
    ("Assistant", 700, "assistant-hebrew-700-normal", "heb"),
    ("Assistant", 700, "assistant-latin-700-normal", "lat"),
    ("Assistant", 800, "assistant-hebrew-800-normal", "heb"),
    ("Assistant", 800, "assistant-latin-800-normal", "lat"),
]
RANGES = {
    "heb": "U+0307-0308,U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F",
    "lat": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD",
}
MARK = "<!-- fonts:local -->"
FONTS = (MARK + "\n"
    '<link rel="preload" href="/assets/fonts/secular-one-hebrew-400-normal.woff2" as="font" type="font/woff2" crossorigin>\n'
    '<link rel="preload" href="/assets/fonts/assistant-hebrew-400-normal.woff2" as="font" type="font/woff2" crossorigin>\n'
    "<style>" + "".join(
        "@font-face{font-family:'%s';font-style:normal;font-weight:%d;font-display:swap;"
        "src:url(/assets/fonts/%s.woff2) format('woff2');unicode-range:%s}" % (fam, w, f, RANGES[r])
        for fam, w, f, r in FONT_FACES) + "</style>")

GOOGLE_FONT_LINES = re.compile(
    r'[ \t]*<link rel="(?:preconnect|stylesheet)" href="https://fonts\.(?:googleapis|gstatic)\.com[^>]*>\n?')


def widths(stem):
    return WIDTHS.get(stem, DEFAULT_WIDTHS)


def make_images(root):
    from PIL import Image
    n = 0
    for src in glob.glob(os.path.join(root, "img", "*.jpg")):
        stem = os.path.basename(src)[:-4]
        if stem.endswith("-2x"):
            continue
        im = Image.open(src).convert("RGB")
        for w in widths(stem):
            out = os.path.join(root, "img", "%s-%d.webp" % (stem, w))
            if os.path.exists(out) or w > im.width:
                continue
            h = round(im.height * w / im.width)
            im.resize((w, h), Image.LANCZOS).save(out, "WEBP", quality=72, method=6)
            n += 1
    print("webp images created:", n)


def srcset_for(prefix, stem, root):
    ws = [w for w in widths(stem) if os.path.exists(os.path.join(root, "img", "%s-%d.webp" % (stem, w)))]
    if not ws:
        return None
    return ", ".join("%simg/%s-%d.webp %dw" % (prefix, stem, w, w) for w in ws)


IMG = re.compile(r'<img\b[^>]*>')


def fix_img(tag, root, preload):
    m = re.search(r'\ssrc="(/?)img/([a-z0-9-]+)\.jpg"', tag)
    if not m:
        return tag
    prefix, stem = m.group(1), m.group(2)
    ss = srcset_for(prefix, stem, root)
    if not ss:
        return tag
    tag = re.sub(r'\s(srcset|sizes)="[^"]*"', "", tag)
    sizes = SIZES.get(stem, DEFAULT_SIZES)
    tag = tag.replace(m.group(0), '%s srcset="%s" sizes="%s"' % (m.group(0), ss, sizes), 1)
    if 'class="hx-bg"' in tag:
        preload.append('<link rel="preload" as="image" href="%simg/%s-%d.webp" imagesrcset="%s" imagesizes="%s" fetchpriority="high">'
                       % (prefix, stem, widths(stem)[1], ss, sizes))
    return tag


def run(root, images=False):
    if images or not glob.glob(os.path.join(root, "img", "*.webp")):
        make_images(root)
    n = 0
    for f in glob.glob(os.path.join(root, "**", "*.html"), recursive=True):
        if os.sep + "tools" + os.sep in f or os.sep + "node_modules" + os.sep in f:
            continue
        h = open(f, encoding="utf-8").read()
        orig = h
        # 1. גופנים
        if "fonts.googleapis.com" in h:
            h = GOOGLE_FONT_LINES.sub("", h)
            if MARK not in h:
                h = h.replace("</title>", "</title>\n" + FONTS, 1) if "</title>" in h else h.replace("</head>", FONTS + "\n</head>", 1)
        # 2. תמונות
        preload = []
        h = IMG.sub(lambda m: fix_img(m.group(0), root, preload), h)
        # 3. טעינה מוקדמת של תמונת הפתיחה
        h = re.sub(r'<link rel="preload" as="image"[^>]*>\n?', "", h)
        if preload:
            h = h.replace(MARK, preload[0] + "\n" + MARK, 1) if MARK in h else h.replace("</head>", preload[0] + "\n</head>", 1)
        if h != orig:
            open(f, "w", encoding="utf-8").write(h)
            n += 1
    print("speed: updated", n, "pages")


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else ".", "--images" in sys.argv)
