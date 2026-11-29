"""שליחת עמודי האתר ל-IndexNow (Bing, Yandex ועוד) כדי שייסרקו מהר.

שימוש, מתיקיית האתר:
    python3 tools/indexnow.py                 # שולח את כל העמודים שבמפת האתר
    python3 tools/indexnow.py /madrich/x/     # שולח רק עמודים מסוימים
"""
import json
import pathlib
import re
import sys
import urllib.request

HOST = "meshakemhabayit.com"
KEY = "18186b6170a76c16f3fc83ef144b2385"
ROOT = pathlib.Path(__file__).resolve().parent.parent


def sitemap_urls():
    xml = (ROOT / "sitemap.xml").read_text(encoding="utf-8")
    return re.findall(r"<loc>(.*?)</loc>", xml)


def main(args):
    if args:
        urls = [a if a.startswith("http") else f"https://{HOST}{a}" for a in args]
    else:
        urls = sitemap_urls()
    body = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"https://{HOST}/{KEY}.txt",
        "urlList": urls,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    with urllib.request.urlopen(req) as resp:
        print(f"נשלחו {len(urls)} עמודים, תשובה: {resp.status}")


if __name__ == "__main__":
    main(sys.argv[1:])
