"""Refresh the Socialmania99 profile with live values. Python 3.10+, standard library only."""
from __future__ import annotations
import re
import json
import time
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

from dashboard import draw

ROOT = Path(__file__).resolve().parents[1]
OVERVIEW = "https://github-readme-stats.vercel.app/api?username=Socialmania99&show_icons=true&hide=issues,contribs&number_format=long"
LANGUAGES = "https://github-readme-stats.vercel.app/api/top-langs/?username=Socialmania99&layout=compact&langs_count=6"
STREAK = "https://streak-stats.demolab.com/?user=Socialmania99&mode=daily&type=json"
START = "<!-- profile-stats:start -->"
END = "<!-- profile-stats:end -->"
COLORS = {"JavaScript":"F7D54C","HTML":"F16941","Python":"4399EF","TypeScript":"4262CB","CSS":"A47BF3","Shell":"5FC6B5"}
EXTRA_COLORS = ["FE87C7","7ABEDD","C7CB79","FFBB66","AF9CEC","57D2C6"]


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def get(url):
    req = Request(url, headers={"User-Agent":"Socialmania99-profile-dashboard/1.0",
                                "Accept":"application/json" if url == STREAK else "image/svg+xml"})
    with urlopen(req, timeout=25) as r:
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


def languages(raw):
    rows = []
    for el in svg(raw).iter():
        if el.get("data-testid") != "lang-name":
            continue
        match = re.fullmatch(r"(.{1,48}?)\s+([0-9]{1,3}(?:\.[0-9]{1,2})?)\s*%", words(el))
        require(match is not None, "Malformed language row")
        name, amount = match.groups()
        require(len(rows)<6 and 0<=float(amount)<=100 and not any(item[0]==name for item in rows), "Invalid language percentage")
        rows.append((name, float(amount), COLORS.get(name, EXTRA_COLORS[len(rows)])))
    require(rows and abs(sum(r[1] for r in rows)-100) <= .04, "Language rows incomplete")
    return sorted(rows, key=lambda x: -x[1])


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
  <sub>Snapshot · {stamp} &nbsp;·&nbsp; <a href="https://github.com/Socialmania99?tab=repositories&amp;sort=updated">Recently updated repositories</a></sub>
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
<summary><strong>View the numbers as text</strong></summary>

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

<sub>Commits cover the past year. DemoLab counts contributions across all years. The services refresh independently, so the figures can differ from the GitHub calendar.</sub>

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
    # A daily run with identical counts should not add empty commits.
    date_pattern = r"\b\d{1,2} [A-Z][a-z]{2} \d{4}\b"
    if (re.sub(date_pattern,"",old_block)==re.sub(date_pattern,"",new_block)
            and all(p.exists() and p.read_text(encoding="utf-8")==v for p,v in cards.items())):
        return False
    for path, content in cards.items():
        path.write_text(content, encoding="utf-8")
    readme.write_text(prefix + START + new_block + END + suffix, encoding="utf-8")
    return True


def refresh():
    overview_data = get_parsed(OVERVIEW,overview)
    language_data = get_parsed(LANGUAGES,languages)
    streak_data = get_parsed(STREAK,streak)
    today = datetime.now(timezone.utc).date()
    data = Data(*overview_data, language_data, *streak_data, today)
    require(data.current.end<=today+timedelta(days=1) and data.longest.end<=today+timedelta(days=1), "Future streak dates")
    print(data.description)
    print("Dashboard refreshed." if update(data) else "No changes.")


if __name__=="__main__":
    refresh()
