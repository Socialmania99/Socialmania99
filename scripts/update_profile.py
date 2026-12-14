"""Refresh the Socialmania99 profile with live values. Python 3.10+, standard library only."""
from __future__ import annotations
import re
import json
import time
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor
import os
import github_stats
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from dashboard import draw

RUNS = "https://github.com/Socialmania99/Socialmania99/actions/workflows/profile-stats.yml"

ROOT = Path(__file__).resolve().parents[1]
OVERVIEW = "https://github-readme-stats.vercel.app/api?username=Socialmania99&show_icons=true&hide=issues,contribs&number_format=long"
LANGUAGES = "https://github-readme-stats.vercel.app/api/top-langs/?username=Socialmania99&layout=compact&langs_count=6"
STREAK = "https://streak-stats.demolab.com/?user=Socialmania99&mode=daily&type=json"
START = "<!-- profile-stats:start -->"
END = "<!-- profile-stats:end -->"
COLORS = {"JavaScript":"F7D54C","HTML":"F16941","Python":"4399EF","TypeScript":"4262CB","CSS":"A47BF3","Shell":"5FC6B5","Kotlin":"5FC6B5"}
EXTRA_COLORS = ["FE87C7","7ABEDD","C7CB79","FFBB66","AF9CEC","57D2C6"]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def get(url):
    req = Request(url, headers={"User-Agent":"Socialmania99-profile-dashboard/1.0",
                                "Accept":"application/json" if url == STREAK else "image/svg+xml"})
    with urlopen(req, timeout=18) as r:
        require(r.status == 200 and r.geturl().startswith("https://"), "Unexpected service response")
        raw = r.read(1_000_001)
        require(0 < len(raw) <= 1_000_000, "Empty or oversized card")
        return raw


def get_parsed(url, parse):
    for attempt in range(3):
        try:
            return parse(get(url))
        except (URLError, OSError, ValueError, KeyError, TypeError, ET.ParseError) as ex:
            if attempt == 2:
                raise RuntimeError("No valid data from " + url.split("?")[0] + ". Previous dashboard kept.") from ex
            time.sleep(4 * (attempt + 1))


def svg(raw):
    require(b"<!DOCTYPE" not in raw.upper() and b"<!ENTITY" not in raw.upper(), "Unexpected XML declarations")
    root = ET.fromstring(raw)
    require(root.tag.split("}")[-1] == "svg", "Expected a stats SVG")
    return root


def words(node):
    return " ".join(" ".join(node.itertext()).split())


def overview(raw):
    root = svg(raw)
    fields = {e.get("data-testid"): words(e) for e in root.iter() if e.get("data-testid") in {"stars","commits","prs"}}
    nums = []
    for key in ("stars", "commits", "prs"):
        value = fields[key].replace(",", "").replace(" ", "")
        require(re.fullmatch(r"[0-9]{1,10}",value), "Invalid full count for " + key)
        nums.append(int(value))
    grades = [words(e) for e in root.iter() if e.tag.split("}")[-1]=="text" and re.fullmatch(r"[A-FS][+-]?", words(e))]
    require(len(grades)==1, "Missing or ambiguous account rank")
    return (*nums, grades[0])


def language_rows(pairs):
    rows = []
    for name, percent in pairs:
        require(re.fullmatch(r"[\w .#()+/\-]{1,48}", name), "Invalid language name")
        require(len(rows) < 6 and 0 <= percent <= 100 and not any(x[0]==name for x in rows), "Invalid language distribution")
        color = COLORS.get(name, EXTRA_COLORS[len(rows)])
        rows.append((name,percent,color))
    require(rows and abs(sum(x[1] for x in rows)-100) <= .04, "Language rows incomplete")
    return sorted(rows, key=lambda x: -x[1])


def languages(raw):
    rows = []
    for el in svg(raw).iter():
        if el.get("data-testid") != "lang-name":
            continue
        match = re.fullmatch(r"(.{1,48}?)\s+([0-9]{1,3}(?:\.[0-9]{1,2})?)\s*%", words(el))
        require(match is not None, "Malformed language row")
        name, amount = match.groups()
        rows.append((name,float(amount)))
    return language_rows(rows)


def count(value):
    require(type(value) is int and 0<=value<=10**10, "Invalid service count")
    return value


@dataclass(frozen=True)
class Run:
    length: int
    start: date
    end: date

    @classmethod
    def parse(cls, obj):
        n = count(obj["length"])
        first, last = date.fromisoformat(obj["start"]), date.fromisoformat(obj["end"])
        require(n == 0 or (last-first).days+1 == n, "Inconsistent daily streak")
        return cls(n, first, last)

    def dates(self, year):
        a,b = self.start,self.end
        if not self.length:
            return "No active streak"
        if a.year!=b.year:
            return f"{a:%b} {a.day}, {a.year} – {b:%b} {b.day}, {b.year}"
        result = f"{a:%b} {a.day}"
        if a!=b:
            result += " – " + (f"{b:%b} " if a.month!=b.month else "") + str(b.day)
        return result if b.year==year else result + f", {b.year}"

    def label(self):
        return f"{self.length} day" + ("" if self.length==1 else "s")


def streak(raw):
    info = json.loads(raw)
    require(isinstance(info,dict) and info.get("mode")=="daily" and not info.get("excludedDays"), "Expected unfiltered daily stats")
    total = count(info["totalContributions"])
    first = date.fromisoformat(info["firstContribution"])
    current, longest = Run.parse(info["currentStreak"]), Run.parse(info["longestStreak"])
    require(total>0 and current.length<=longest.length<=total and longest.length>0, "Inconsistent contribution totals")
    require(first<=longest.start and (current.length==0 or first<=current.start), "Invalid first contribution")
    return total, first, current, longest


@dataclass(frozen=True)
class Data:
    stars: int
    commits: int
    prs: int
    rank: str
    languages: list
    total: int
    first: date
    current: Run
    longest: Run
    today: date
    sources: tuple = ("GitHub Readme Stats", "GitHub Readme Stats", "DemoLab")

    @property
    def since(self):
        return f"Since {self.first:%b} {self.first.day}, {self.first.year}"

    @property
    def description(self):
        return (f"Social Mania · GitHub overview. Stars {self.stars}, commits in the past year {self.commits}, "
                f"pull requests {self.prs}, rank {self.rank}. {self.total} contributions. "
                f"Current streak {self.current.label()}, longest streak {self.longest.label()}.")

    def section(self):
        stamp = f"{self.today.day} {self.today:%b %Y}"
        langs = " · ".join(f"{escape(k).replace('|','&#124;')} {v:.2f}%" for k,v,_ in self.languages)
        def summary(r):
            return r.label()+(", "+r.dates(self.today.year).replace(" – ","–") if r.length else "")
        return f'''<p align="center">
  <sub>Checked {stamp} UTC &nbsp;·&nbsp; <a href="{RUNS}">Refresh history</a> &nbsp;·&nbsp; <a href="https://github.com/Socialmania99?tab=repositories&amp;sort=updated">Recently updated repositories</a></sub>
</p>

<p align="center">
  <picture>
    <source media="(max-width: 560px) and (prefers-color-scheme: dark)" srcset="profile-art/dashboard-small-dark.svg">
    <source media="(max-width: 560px)" srcset="profile-art/dashboard-small-light.svg">
    <source media="(prefers-color-scheme: dark)" srcset="profile-art/dashboard-dark.svg">
    <img src="profile-art/dashboard-light.svg" width="806" alt="{escape(self.description)}">
  </picture>
</p>

<details>
<summary><strong>View the numbers and their sources</strong></summary>

| GitHub activity | {stamp} |
| --- | --- |
| Stars earned | {self.stars} |
| Commits in the past year | {self.commits} |
| Pull requests | {self.prs} |
| Stats card rank | {self.rank} |
| Total contributions | {self.total} since {self.first.day} {self.first:%b %Y} |
| Current streak | {summary(self.current)} |
| Longest streak | {summary(self.longest)} |

**Most used languages** &nbsp; {langs}

[GitHub Readme Stats]({OVERVIEW}) · [Languages]({LANGUAGES}) · [DemoLab daily streak data]({STREAK})

<sub>Overview from {self.sources[0]} · Languages from {self.sources[1]} · Streaks from {self.sources[2]}</sub>

Commits cover the past year. Contributions cover the entire public calendar, including activity such as issues and pull requests. A day with several contributions adds one day to a streak. The language chart shows the share of bytes among the six largest languages in public repositories.

The [refresh workflow](https://github.com/Socialmania99/Socialmania99/actions/workflows/profile-stats.yml) checks for changes four times a day. Each data source has its own cache, so a new contribution can take time to appear.

</details>'''


def update(data, root=ROOT):
    """Render and validate everything before changing the tracked files."""
    readme = root / "README.md"
    previous = readme.read_text(encoding="utf-8")
    require(previous.count(START)==previous.count(END)==1 and previous.index(START)<previous.index(END),
            "Keep both profile-stats markers in README.md")
    prefix, rest = previous.split(START)
    old_block, suffix = rest.split(END)
    new_block = "\n\n" + data.section() + "\n\n"
    cards = {}
    for dark in (True,False):
        for small in (True,False):
            name, content = draw(data,dark,small)
            ET.fromstring(content)
            cards[root/"profile-art"/name] = content
    # Include a fresh date after the first successful check of each UTC day.
    # Missing images are also repaired, even if the displayed numbers did not move.
    if old_block == new_block and all(p.exists() and p.read_text(encoding="utf-8")==v
                                      for p,v in cards.items()):
        return False
    for path, content in cards.items():
        if not path.exists() or path.read_text(encoding="utf-8") != content:
            path.write_text(content, encoding="utf-8")
    if new_block != old_block:
        readme.write_text(prefix + START + new_block + END + suffix, encoding="utf-8")
    return True


def checked_streak(values, today):
    total, first, current, best = values
    require(current.end <= today + timedelta(days=1) and best.end <= today + timedelta(days=1),
            "Future streak dates")
    # An active streak can end yesterday until the current day has finished.
    require(not current.length or current.end >= today - timedelta(days=1),
            "DemoLab returned an expired active streak")
    return values


def collect(today):
    """Try the original card feeds independently. Query GitHub for a missing panel."""
    checks = (
        ("Overview", OVERVIEW, overview, github_stats.overview, "GitHub Readme Stats"),
        ("Languages", LANGUAGES, languages, lambda:language_rows(github_stats.languages()), "GitHub Readme Stats"),
        ("Streaks", STREAK, streak, lambda:streak(json.dumps(github_stats.streak(today))), "DemoLab"),
    )

    def fetch_one(spec):
        label,url,parser,backup,source = spec
        def validate(values):
            if label == "Streaks":
                return checked_streak(values,today)
            if label == "Overview":
                for x in values[:3]:
                    count(x)
            return values
        try:
            value = validate(get_parsed(url,parser))
        except (RuntimeError, OSError, ValueError, KeyError, TypeError, ET.ParseError) as failure:
            print(f"::warning::{label} primary source unavailable ({type(failure).__name__}). Trying GitHub.")
            try:
                value = validate(backup())
                source = "GitHub API"
            except Exception as second:
                raise RuntimeError(f"{label} could not refresh ({type(second).__name__}). Previous dashboard kept.") from second
        print(f"{label} checked via {source}.")
        return value,source

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(fetch_one, checks))
    stats, langs, runs = [x[0] for x in results]
    return Data(*stats, langs, *runs, today,tuple(x[1] for x in results))


def refresh():
    today = datetime.now(timezone.utc).date()
    data = collect(today)
    changed = update(data)
    result = "Dashboard refreshed." if changed else "Checked successfully. No changes."
    print(data.description)
    print(result)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary,"a",encoding="utf-8") as out:
            out.write(f"## Profile check · {today} UTC\n\n{result}\n\n{data.description}\n\n")
            out.write(" | ".join(data.sources)+"\n")


if __name__=="__main__":
    refresh()
