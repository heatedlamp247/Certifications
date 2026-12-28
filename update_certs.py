"""Copies the public badges on my Credly profile into certs.json, README.md and certs.svg.

GitHub runs this once a day (.github/workflows/update-certs.yml).
To run it by hand:   py update_certs.py

certs.json is also what the portfolio website reads. certs.svg is one picture of
every badge, shown in the README of the heatedlamp247 repo.
To reword a description, edit that cert's "summary" in certs.json; it's kept on
later runs. The table in README.md is rebuilt from it, so don't edit the table.
To rename a cert, add its Credly ID and the new name to NAMES below.

If anything looks wrong with Credly's answer, this stops without changing a file.
"""
import base64
import html
import json
import re
import sys
import urllib.request
from datetime import date
from pathlib import Path

PROFILE = "https://www.credly.com/users/jared-nacionales.c98c2061"
ROOT = Path(__file__).resolve().parent
DATA = ROOT / "certs.json"
README = ROOT / "README.md"
PICTURE = ROOT / "certs.svg"
FONT = ROOT / "assets" / "sora.woff2"  # Sora, the same font as the website
VERIFY = "https://img.shields.io/badge/Verify-FF6B00?style=for-the-badge&logo=credly&logoColor=white&logoSize=auto"
NAMES = {  # my own names, used instead of Credly's
    "8857a789-29fe-41c8-b915-14f4f40463b1": "CompTIA Security+ (SY0-701)",
}
START, END = "<!-- CERTS:START -->", "<!-- CERTS:END -->"
MONTHS = ("January February March April May June July August September "
          "October November December").split()


def fetch_badges():
    badges, page, pages = [], 1, 1
    while page <= pages:
        request = urllib.request.Request(
            f"{PROFILE}/badges.json?page={page}",
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            answer = json.load(response)
        badges += answer["data"]
        pages = answer["metadata"]["total_pages"]
        page += 1
    return badges


def to_cert(badge, summaries):
    template = badge["badge_template"]
    skills = [skill["name"] for skill in template.get("skills") or []]
    return {
        "id": badge["id"],
        "name": NAMES.get(badge["id"]) or template["name"],
        "issuer": badge["issuer"]["entities"][0]["entity"]["name"],
        "issued": date.fromisoformat(badge["issued_at_date"]).isoformat(),
        "expires": badge.get("expires_at_date"),
        "summary": summaries.get(badge["id"]) or ", ".join(skills[:5]),
        "image": badge["image_url"],
        "url": f"https://www.credly.com/badges/{badge['id']}",
    }


def cell(text):
    """Make text safe to put inside a Markdown table."""
    return html.escape(" ".join(text.split())).replace("|", "&#124;")


def table(certs):
    rows = [
        "| Badge | Certification | Issuer | Earned | Verify |",
        "| :---: | :--- | :--- | :--- | :--- |",
    ]
    for cert in certs:
        issued = date.fromisoformat(cert["issued"])
        name = f"**{cell(cert['name'])}**"
        if cert["summary"]:
            name += f"<br>{cell(cert['summary'])}"
        rows.append(
            f'| <img src="{cell(cert["image"])}" width="100" alt="{cell(cert["name"])} badge"> '
            f"| {name} | {cell(cert['issuer'])} | {MONTHS[issued.month - 1]} {issued.year} "
            f"| [![Verify on Credly]({VERIFY})]({cert['url']}) |"
        )
    return "\n".join(rows)


def picture(certs, size=140, gap=36, per_row=5):
    """An animated window showing every badge, styled like the website.

    The badges and font are stored inside it, since GitHub blocks outside files in an SVG.
    """
    rows = -(-len(certs) // per_row)
    width, height = 1000, 150 + rows * (size + gap)
    badges, dots = [], []
    for i, cert in enumerate(certs):
        small = cert["image"].replace(".com/images/", ".com/size/340x340/images/")
        request = urllib.request.Request(small, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            kind = response.headers.get_content_type()
            data = base64.b64encode(response.read()).decode()
        if not kind.startswith("image/"):
            sys.exit(f"Couldn't get the picture for {cert['name']}, so nothing was changed.")
        row, col = divmod(i, per_row)
        in_row = min(per_row, len(certs) - row * per_row)
        x = (width - in_row * (size + gap) + gap) // 2 + col * (size + gap)
        y = 100 + row * (size + gap)
        badges.append(
            f'<g class="badge" style="animation-delay:{-i * 0.7:.1f}s">'
            f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:{kind};base64,{data}"/></g>'
        )
    for i in range(30):  # floating particles
        x, radius = (i * 197 + 31) % width, 2 + i * 7 % 5
        color = "#E8102F" if i % 3 == 0 else "#fff"
        dots.append(
            f'<circle class="dot" style="animation-duration:{8 + i * 5 % 9}s;animation-delay:-{i * 37 % 17}s" '
            f'cx="{x}" cy="{height + 10}" r="{radius}" fill="{color}"/>'
        )
    font = base64.b64encode(FONT.read_bytes()).decode()
    w, h = width - 120, height - 70
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<style>
@font-face {{ font-family: Sora; font-weight: 600; src: url(data:font/woff2;base64,{font}) format("woff2"); }}
text {{ font: 600 15px Sora, system-ui, sans-serif; fill: #fff; }}
.badge {{ animation: float 4s ease-in-out infinite; }}
@keyframes float {{ 0%, 100% {{ transform: translateY(5px); }} 50% {{ transform: translateY(-7px); }} }}
.dot {{ animation: rise linear infinite; }}
@keyframes rise {{ 0% {{ transform: none; opacity: 0; }} 15%, 75% {{ opacity: .85; }} 100% {{ transform: translateY(-{height}px); opacity: 0; }} }}
.shine {{ animation: shine 6s ease-in-out infinite; }}
@keyframes shine {{ 0%, 35% {{ transform: translateX(-300px); }} 75%, 100% {{ transform: translateX({width + 300}px); }} }}
@media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} .shine {{ display: none; }} }}
</style>
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1E3FE0"/><stop offset="1" stop-color="#3A1FA8"/></linearGradient>
<linearGradient id="light"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".45"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<clipPath id="card"><rect width="{width}" height="{height}" rx="16"/></clipPath>
<clipPath id="win"><rect x="60" y="32" width="{w}" height="{h}" rx="10"/></clipPath>
</defs>
<g clip-path="url(#card)">
<rect width="{width}" height="{height}" fill="url(#bg)"/>
{"".join(dots)}
<rect x="66" y="38" width="{w}" height="{h}" rx="10" opacity=".35"/>
<g clip-path="url(#win)">
<rect x="60" y="32" width="{w}" height="{h}" fill="#fff" fill-opacity=".72"/>
<rect x="60" y="32" width="{w}" height="36" fill="#6A5ACD"/>
<path d="M60 68H{60 + w}" stroke="#000" stroke-width="2"/>
{"".join(badges)}
<g class="shine"><rect y="70" width="160" height="{h}" fill="url(#light)" transform="skewX(-18)"/></g>
</g>
<rect x="60" y="32" width="{w}" height="{h}" rx="10" fill="none" stroke="#000" stroke-width="2"/>
<text x="76" y="55">Certifications</text>
<text x="{44 + w}" y="55" text-anchor="end">{len(certs)} earned</text>
</g>
</svg>
'''


def main():
    old =json.loads(DATA.read_text(encoding="utf-8")) if DATA.exists() else []
    summaries = {cert["id"]: cert.get("summary") for cert in old}

    certs = [
        to_cert(badge, summaries)
        for badge in fetch_badges()
        if badge["public"] and badge["state"] == "accepted"
    ]
    if not certs:
        sys.exit("Credly returned no public badges, so nothing was changed.")
    certs.sort(key=lambda cert: (cert["issued"], cert["name"]), reverse=True)  # newest first

    readme = README.read_text(encoding="utf-8")
    if readme.count(START) != 1 or readme.count(END) != 1:
        sys.exit(f"README.md needs one {START} and one {END}, so nothing was changed.")
    block = f"{START}\n{table(certs)}\n{END}"
    readme = re.sub(f"{re.escape(START)}.*?{re.escape(END)}", lambda _: block, readme, flags=re.S)

    svg = picture(certs)
    data = json.dumps(certs, indent=2, ensure_ascii=False) + "\n"
    DATA.write_text(data, encoding="utf-8", newline="\n")
    README.write_text(readme, encoding="utf-8", newline="\n")
    PICTURE.write_text(svg, encoding="utf-8", newline="\n")
    print(f"{len(certs)} certifications: " + ", ".join(cert["name"] for cert in certs))


if __name__ == "__main__":
    main()
