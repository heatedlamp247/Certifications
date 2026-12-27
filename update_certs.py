"""Copies the public badges on my Credly profile into certs.json, README.md and certs.svg.

GitHub runs this once a day (.github/workflows/update-certs.yml).
To run it by hand:   py update_certs.py

certs.json is also what the portfolio website reads. certs.svg is one picture of
every badge, shown in the README of the heatedlamp247 repo.
To reword a description, edit that cert's "summary" in certs.json; it's kept on
later runs. The table in README.md is rebuilt from it, so don't edit the table.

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
        "name": template["name"],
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
            f"| [Verify on Credly]({cert['url']}) |"
        )
    return "\n".join(rows)


def picture(certs, size=110, gap=16, per_row=6):
    """One image of every badge. They're stored inside it, since GitHub blocks outside images in an SVG."""
    images = []
    for i, cert in enumerate(certs):
        small = cert["image"].replace(".com/images/", ".com/size/220x220/images/")
        request = urllib.request.Request(small, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=30) as response:
            kind = response.headers.get_content_type()
            data = base64.b64encode(response.read()).decode()
        if not kind.startswith("image/"):
            sys.exit(f"Couldn't get the picture for {cert['name']}, so nothing was changed.")
        x, y = (i % per_row) * (size + gap), (i // per_row) * (size + gap)
        images.append(f'<image x="{x}" y="{y}" width="{size}" height="{size}" href="data:{kind};base64,{data}"/>')
    width = min(len(certs), per_row) * (size + gap) - gap
    height = -(-len(certs) // per_row) * (size + gap) - gap
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">\n' + "\n".join(images) + "\n</svg>\n"
    )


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
