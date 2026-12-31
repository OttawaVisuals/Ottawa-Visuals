#!/usr/bin/env python3
"""Link previews, page descriptions and sitemap.xml for the public pages.

    python assets/build_previews.py            # tags, pictures and sitemap
    python assets/build_previews.py --check    # report what is out of date, change nothing

For every page in PAGES this writes a block of preview tags into the page's
<head> (between the "link preview" comments) and one 1200 x 630 picture per
card in assets/previews/. The title and description come from the page itself;
DESCRIPTIONS fills in pages that had none. Edit the page or the tables here and
run it again. Needs Pillow, and Georgia (Windows) to redraw the pictures.

Run it after Promises/scripts/build_property_tax.py, which rewrites its page.
"""
import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://ottawavisuals.github.io/Ottawa-Visuals/"
ORIGINALS = ROOT / "assets" / "originals"
OUT = ROOT / "assets" / "previews"
START, END = "<!-- link preview: assets/build_previews.py -->", "<!-- /link preview -->"

# card -> (artwork in originals/, words on the picture)
CARDS = {
    "home": (["report-art/traffic", "report-art/cityhall", "report-art/weather"], "Open data, charted simply"),
    "education": (["previews/school"], "Ontario school funding and class sizes"),
    "healthcare": (["report-art/healthcare"], "Ontario health care: money, staff and room to care"),
    "member-spending": (["report-art/member-spending"], "MP and MPP spending"),
    "wealth": (["wealth/households-assets"], "Who owns Canada’s wealth?"),
    "promises": (["report-art/promises"], "Sutcliffe’s 2022 promises"),
    "budget": (["report-art/budget"], "Where Ottawa’s budget goes"),
    "courts": (["report-art/courts"], "How Ottawa court cases end"),
    "police": (["report-art/police"], "Ottawa Police: complaints and discipline"),
    "cityhall": (["report-art/cityhall"], "What did council decide?"),
    "council-votes": (["report-art/cityhall"], "Who stood behind each council vote?"),
    "mpp-votes": (["report-art/ontario-elections"], "Who stood behind each Ontario vote?"),
    "govcontracts": (["report-art/govcontracts"], "Federal consulting contracts"),
    "traffic": (["report-art/traffic"], "How Ottawa really moves"),
    "rto": (["report-art/traffic"], "Ottawa RTO Watch"),
    "octranspo": (["report-art/traffic"], "OC Transpo performance"),
    "ottawa-elections": (["report-art/ottawa-elections"], "Ottawa municipal elections, ward by ward"),
    "federal-elections": (["report-art/ottawa-elections"], "Vote-splitting in Canada’s 2025 election"),
    "ontario-elections": (["report-art/ontario-elections"], "Vote-splitting in Ontario’s 2025 election"),
    "alberta-elections": (["report-art/alberta-elections"], "Vote-splitting in Alberta’s 2023 election"),
    "bc-elections": (["report-art/bc-elections"], "Vote-splitting in B.C. elections"),
    "road-safety": (["report-art/road-safety"], "Vehicle–pedestrian impact calculator"),
    "mortgage": (["report-art/mortgage"], "Can we afford it?"),
    "hockey": (["report-art/hockey"], "PWHL stats, teams and players"),
    "weather": (["report-art/weather"], "Ottawa’s changing climate"),
    "tax": (["wealth/households-assets"], "Taxing the top in Canada"),
    "oilgas": (["report-art/budget"], "Oil and gas profits in Canada"),
    "ontario-costs": (["report-art/budget"], "Ontario’s costly decisions"),
}

# page -> (card, in the sitemap?). Pages kept off the homepage on purpose, and
# working pages, get a preview but stay out of the sitemap.
PAGES = {
    "index.html": ("home", True),
    "Education/education.html": ("education", True),
    "Healthcare/healthcare.html": ("healthcare", True),
    "Member_Spending/spending.html": ("member-spending", True),
    "Wealth/wealth.html": ("wealth", True),
    "Promises/promises.html": ("promises", True),
    "Budget/budget.html": ("budget", True),
    "Ontario_Trials/courts.html": ("courts", True),
    "OPS/ops.html": ("police", True),
    "cityhall.html": ("cityhall", True),
    "council_mandates.html": ("council-votes", True),
    "mpp_mandates.html": ("mpp-votes", True),
    "govcontracts.html": ("govcontracts", True),
    "Traffic/stops.html": ("traffic", True),
    "Ottawa_Elections/ottawa_ward_elections.html": ("ottawa-elections", True),
    "Federal_Elections/FedElections.html": ("federal-elections", True),
    "Ontario_Elections/ONelections.html": ("ontario-elections", True),
    "Alberta_Elections/ABelections.html": ("alberta-elections", True),
    "BC_Elections/BCelections.html": ("bc-elections", True),
    "BC_Elections/BCelections-2024.html": ("bc-elections", True),
    "Vehicles/road-safety.html": ("road-safety", True),
    "Mortgage/mortgage.html": ("mortgage", True),
    "Weather/weather.html": ("weather", True),
    "PWHL/pwhl.html": ("hockey", True),
    "PWHL/quiz.html": ("hockey", True),
    "PWHL/guide.html": ("hockey", True),
    "PWHL/teams.html": ("hockey", True),
    "PWHL/players.html": ("hockey", True),
    "PWHL/superlatives.html": ("hockey", True),
    "PWHL/recap.html": ("hockey", True),
    "PWHL/movement.html": ("hockey", True),
    "PWHL/origins.html": ("hockey", True),
    "PWHL/travel.html": ("hockey", True),
    "PWHL/methodology.html": ("hockey", True),
    "PWHL/team.html": ("hockey", False),      # needs ?code=
    "PWHL/player.html": ("hockey", False),    # needs ?id=
    "rto.html": ("rto", False),
    "OC_Transpo/octranspo_kpis.html": ("octranspo", False),
    "Tax/tax.html": ("tax", False),
    "OilGas/oilgas.html": ("oilgas", False),
    "Ontario_Costs/ontario_costs.html": ("ontario-costs", False),
    "Comparator.html": ("home", False),
    "ghg_calculator.html": ("home", False),
    "dataset_prospector.html": ("home", False),
    "progress.html": ("home", False),
    "tracker.html": ("home", False),
}

DESCRIPTIONS = {
    "Ottawa_Elections/ottawa_ward_elections.html": "Ottawa municipal elections from 2010 to 2026, ward by ward: turnout and vote shares for mayor and council, from City of Ottawa results.",
    "Federal_Elections/FedElections.html": "Canada’s April 2025 federal election across all 343 ridings: the actual result, true majorities, and a what-if model that combines parties’ votes behind one candidate.",
    "Ontario_Elections/ONelections.html": "Ontario’s 2025 election district by district: the actual result, true majorities, and a what-if model that combines Liberal, NDP and Green votes behind one candidate.",
    "Alberta_Elections/ABelections.html": "Alberta’s May 2023 election across all 87 ridings: the actual result, true majorities, and a what-if model that combines Liberal, NDP and Green votes behind one candidate.",
    "BC_Elections/BCelections.html": "British Columbia’s October 2026 election across all 93 ridings: the final count, true majorities, and a what-if model that combines NDP and Green votes behind one candidate.",
    "BC_Elections/BCelections-2024.html": "British Columbia’s October 2024 election across all 93 ridings: the actual result, true majorities, and a what-if model that combines NDP and Green votes behind one candidate.",
    "Vehicles/road-safety.html": "Pick a vehicle and an impact speed to see a pedestrian’s estimated risk of injury and death, based on IIHS crash data.",
    "Comparator.html": "Compare your income, age and net worth with your postal area, your province and all of Canada, using CRA and Statistics Canada data.",
    "ghg_calculator.html": "Turn tonnes of greenhouse gas emissions into everyday equivalents: car trips, flights, barrels of oil, forest and propane cylinders.",
    "dataset_prospector.html": "Open datasets and APIs that are rich, machine-readable and rarely visualized, as ideas for future Ottawa Visuals reports.",
    "progress.html": "Roadmap for the Ottawa Visuals data projects: what is live, in progress and planned.",
    "tracker.html": "Status, sources, methods and known limits of every Ottawa Visuals project.",
}


def draw_card(card, path):
    from PIL import Image, ImageDraw, ImageFont
    arts, text = CARDS[card]
    im = Image.new("RGB", (1200, 630), "#f7f4ee")
    font = lambda name, size: ImageFont.truetype(f"C:/Windows/Fonts/{name}.ttf", size)
    slot = 1080 // len(arts)
    for i, name in enumerate(arts):
        src = next(ORIGINALS.glob(name + ".*"))
        a = Image.open(src).convert("RGBA")
        a = a.crop(a.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
        k = min((slot - 40) / a.width, 330 / a.height)
        a = a.resize((round(a.width * k), round(a.height * k)), Image.Resampling.LANCZOS)
        im.paste(a, (60 + slot * i + (slot - a.width) // 2, 50 + (330 - a.height) // 2), a)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 618, 1200, 630), fill="#0ba5a4")
    title = font("georgiab", 58)
    lines, words = [text], text.split()
    if d.textlength(text, font=title) > 1060:   # two lines of similar length
        lines = min(([" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))),
                    key=lambda pair: max(d.textlength(t, font=title) for t in pair))
    assert all(d.textlength(t, font=title) <= 1060 for t in lines), text
    y = 455 if len(lines) == 1 else 415
    for line in lines:
        d.text((600, y), line, font=title, fill="#0b2341", anchor="ma")
        y += 70
    d.text((600, 566), "Ottawa Visuals", font=font("segoeui", 30), fill="#4e586a", anchor="ma")
    im.save(path, quality=88, optimize=True, progressive=True)


def tags(page, title, description):
    card = PAGES[page][0]
    e = lambda s: html.escape(s, quote=True)
    alt = "Illustration with the words: " + CARDS[card][1]
    # No og:url: some networks would then drop ?code=, ?season= or ?section= from
    # a shared link and open the plain page instead.
    return "\n".join([
        START,
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Ottawa Visuals">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(description)}">',
        f'<meta property="og:image" content="{SITE}assets/previews/{card}.jpg">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{e(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        END])


def update_page(page, source):
    """Return the page with its description and preview block in place."""
    crlf = "\r\n" in source
    s = source.replace("\r\n", "\n")
    s = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n", "", s, flags=re.S)
    head_end = s.index("</head>")
    head, rest = s[:head_end], s[head_end:]
    head = re.sub(r'<meta (?:property="og:|name="twitter:)[^>]*>\n?', "", head)
    title = html.unescape(re.search(r"<title>(.*?)</title>", head, re.S)[1]).strip()
    found = re.search(r'<meta name="description" content="([^"]*)"\s*/?>', head)
    if page in DESCRIPTIONS:
        line = f'<meta name="description" content="{html.escape(DESCRIPTIONS[page], quote=True)}">'
        if found:
            head = head[:found.start()] + line + head[found.end():]
        else:
            head = head.replace("</title>", "</title>\n" + line, 1)
        found = re.search(r'<meta name="description" content="([^"]*)"\s*/?>', head)
    assert found, f"{page}: no description"
    head = head[:found.end()] + "\n" + tags(page, title, html.unescape(found[1])) + head[found.end():]
    s = head + rest
    return s.replace("\n", "\r\n") if crlf else s


def sitemap():
    urls = [SITE + ("" if p == "index.html" else p) for p, (_, listed) in PAGES.items() if listed]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n")


def main():
    check = "--check" in sys.argv[1:]
    stale = []
    for page in PAGES:
        path = ROOT / page
        old = path.read_bytes().decode("utf-8")
        new = update_page(page, old)
        if new != old:
            stale.append(page)
            if not check:
                path.write_bytes(new.encode("utf-8"))
    path = ROOT / "sitemap.xml"
    if not path.exists() or path.read_text(encoding="utf-8") != sitemap():
        stale.append("sitemap.xml")
        if not check:
            path.write_text(sitemap(), encoding="utf-8", newline="\n")
    for card in CARDS:
        path = OUT / f"{card}.jpg"
        if check:
            if not path.exists():
                stale.append(str(path.relative_to(ROOT)))
        else:
            OUT.mkdir(exist_ok=True)
            draw_card(card, path)
    print(("out of date: " if check else "updated: ") + (", ".join(stale) or "nothing"))
    return 1 if check and stale else 0


if __name__ == "__main__":
    raise SystemExit(main())
