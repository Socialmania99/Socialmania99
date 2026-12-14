"""Fallback for the original profile-card services, using GitHub's GraphQL API.

The GitHub Actions token is sent only to api.github.com. No redirects are followed.
Queries read public repository statistics and aggregate activity. No private
repository names, commit contents or credentials are saved.
"""
from collections import Counter
from datetime import date, timedelta
from http.client import HTTPSConnection
import json
import os

LOGIN = "Socialmania99"


def query(body):
    token = os.environ.get("PROFILE_GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GitHub fallback is available in Actions")
    conn = HTTPSConnection("api.github.com", timeout=18)
    payload = json.dumps({"query": 'query { user(login: "' + LOGIN + '") { ' + body + ' } }'})
    try:
        conn.request("POST", "/graphql", body=payload, headers={
            "User-Agent": "Socialmania99-profile-refresh",
            "Authorization": "Bearer " + token, "Content-Type": "application/json",
        })
        result = conn.getresponse()
        if result.status != 200:
            raise RuntimeError("GitHub response " + str(result.status))
        obj = json.loads(result.read(2_000_000))
    finally:
        conn.close()
    if obj.get("errors") or not obj.get("data", {}).get("user"):
        raise RuntimeError("GitHub returned incomplete statistics")
    return obj["data"]["user"]


def repositories(include_languages):
    # Follow owners with more than 100 repositories without double counting.
    cursor = None
    seen = set()
    while True:
        after = "" if cursor is None else ", after: " + json.dumps(cursor)
        fields = "languages(first:10, orderBy:{field:SIZE,direction:DESC}) { edges { size node { name } } }" if include_languages else "stargazerCount"
        repo_filter = ", isFork:false" if include_languages else ""
        r = query("repositories(first:100, privacy:PUBLIC, ownerAffiliations:[OWNER]" +
                  repo_filter + after + ") { pageInfo { hasNextPage endCursor } nodes { " + fields + " } }")["repositories"]
        yield from r["nodes"]
        if not r["pageInfo"]["hasNextPage"]:
            return
        cursor = r["pageInfo"]["endCursor"]
        if not cursor or cursor in seen:
            raise ValueError("Repository pagination stalled")
        seen.add(cursor)


def rank(commits, prs, issues, reviews, stars, followers):
    # Weighted rank used by anuraghazra/github-readme-stats, regular one-year mode.
    # See github-readme-stats-LICENSE.txt in this directory.
    factors = ((commits, 250, 2), (prs, 50, 3), (issues, 25, 1), (reviews, 2, 1))
    weight = sum(w * (1 - 2 ** (-n / median)) for n, median, w in factors)
    weight += 4 * stars / (stars + 50) + followers / (followers + 10)
    percentile = 100 * (1 - weight / 12)
    for cutoff, label in zip((1,12.5,25,37.5,50,62.5,75,87.5,100), ("S","A+","A","A-","B+","B","B-","C+","C")):
        if percentile <= cutoff:
            return label
    raise ValueError("Invalid rank")


def overview():
    r = query("""
      contributionsCollection { totalCommitContributions totalPullRequestReviewContributions }
      pullRequests(first:1) { totalCount }
      issues(first:1) { totalCount }
      followers(first:1) { totalCount }
    """)
    contributions = r["contributionsCollection"]
    commits = contributions["totalCommitContributions"]
    stars = sum(repo["stargazerCount"] for repo in repositories(False))
    prs = r["pullRequests"]["totalCount"]
    grade = rank(commits, prs, r["issues"]["totalCount"],
                 contributions["totalPullRequestReviewContributions"], stars,
                 r["followers"]["totalCount"])
    return (stars, commits, prs, grade)


def languages():
    sizes = Counter()
    for repo in repositories(True):
        for edge in repo["languages"]["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]
    selected = sizes.most_common(6)
    total = sum(size for _, size in selected)
    if total <= 0:
        raise ValueError("No language bytes returned")
    return [(name, round(size * 100 / total, 2)) for name,size in selected]


def daily_stats(days, today):
    """Use each activity date once. A pending day today does not break yesterday's run."""
    if not days:
        raise ValueError("Empty contribution calendar")
    first = min(days)
    if days.get(today + timedelta(days=1), 0):
        today += timedelta(days=1)
    best = current = 0
    current_start = current_end = today
    earliest = best_start = best_end = None
    total = 0
    for i in range((today - first).days + 1):
        day = first + timedelta(days=i)
        n = days[day]  # A missing day is an incomplete response, never a silent zero.
        if type(n) is not int or n < 0:
            raise ValueError("Invalid contribution count")
        total += n
        if n:
            earliest = earliest or day
            if not current:
                current_start = day
            current += 1
            current_end = day
            if current > best:
                best, best_start, best_end = current, current_start, day
        elif day != today:
            current = 0
            current_start = current_end = today
    if not total:
        raise ValueError("Contribution calendar was unexpectedly empty")
    def run(n, start, end):
        return {"length": n,"start": start.isoformat(),"end": end.isoformat()}
    return {"mode":"daily","excludedDays":[],"totalContributions":total,
            "firstContribution":earliest.isoformat(),
            "currentStreak":run(current,current_start,current_end),
            "longestStreak":run(best,best_start,best_end)}


def streak(today):
    joined = date.fromisoformat(query("createdAt")["createdAt"][:10])
    days = {}
    for year in range(joined.year, today.year+1):
        q = ('contributionsCollection(from:"%d-01-01T00:00:00Z", to:"%d-12-31T23:59:59Z")'
             ' { contributionCalendar { weeks { contributionDays { date contributionCount } } } }') % (year,year)
        weeks = query(q)["contributionsCollection"]["contributionCalendar"]["weeks"]
        for week in weeks:
            for row in week["contributionDays"]:
                dt = date.fromisoformat(row["date"])
                if dt.year == year:
                    days[dt] = row["contributionCount"]
    if joined not in days or today not in days:
        raise ValueError("Incomplete calendar boundaries")
    return daily_stats(days,today)
