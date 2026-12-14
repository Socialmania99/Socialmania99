"""Offline regression checks. These synthetic values are never used on the profile."""
import json
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

import update_profile as app


def fixture():
    return json.dumps({
        "mode": "daily", "excludedDays": [], "firstContribution":"2019-01-02",
        "totalContributions": 410,
        "currentStreak":{"start":"2025-12-31","end":"2026-01-02","length":3},
        "longestStreak":{"start":"2024-05-01","end":"2024-05-11","length":11}
    }).encode()


class ProfileTests(unittest.TestCase):
    def test_stats(self):
        sample = b'''<svg xmlns="http://www.w3.org/2000/svg">
          <text data-testid="stars">1,254</text><text data-testid="commits">677</text>
          <text data-testid="prs">22</text><g><text> B+ </text></g></svg>'''
        self.assertEqual(app.overview(sample),(1254,677,22,"B+"))
        with self.assertRaises(ValueError):
            app.overview(sample.replace(b'1,254',b'1.2k'))

    def test_languages(self):
        sample = b'''<svg><text data-testid="lang-name">C++ 9.90%</text>
            <text data-testid="lang-name">Python 90.10%</text></svg>'''
        self.assertEqual(app.languages(sample)[0][0],"Python")
        with self.assertRaises(ValueError):
            app.languages(sample.replace(b"9.90%",b"0.00%"))

    def test_streak_and_dates(self):
        _,_,now,best=app.streak(fixture())
        self.assertEqual(now.dates(2026),"Dec 31, 2025 – Jan 2, 2026")
        self.assertEqual(best.length,11)
        obj=json.loads(fixture())
        obj["currentStreak"]["length"]=0
        self.assertEqual(app.streak(json.dumps(obj))[2].dates(2026),"No active streak")
        obj["mode"]="weekly"
        with self.assertRaises(ValueError):
            app.streak(json.dumps(obj))

    def test_error_response(self):
        with self.assertRaises((ValueError,KeyError)):
            app.overview(b'<svg><text>Rate limit</text></svg>')
        with self.assertRaises(ValueError):
            app.streak(b'{"error":"rate limit"}')
        with patch.dict(app.os.environ,{"PROFILE_GITHUB_TOKEN":""}),patch.object(app,"get",return_value=b"not json"),patch.object(app.time,"sleep"),patch.object(app,"update") as write:
            with self.assertRaises(RuntimeError):
                app.refresh()
            write.assert_not_called()

    def test_all_layouts_and_preservation(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            art=root/"profile-art"
            art.mkdir()
            page=root/"README.md"
            page.write_text("header\n"+app.START+app.END+"\nfooter")
            data=app.Data(16,677,22,"B+",[("Python",100,"4388FE")],*app.streak(fixture()),date(2026,1,2))
            self.assertTrue(app.update(data,root))
            self.assertEqual(len(list(art.glob("dashboard*.svg"))),4)
            self.assertFalse(app.update(data,root))
            self.assertTrue(app.update(replace(data,today=data.today+timedelta(days=1)),root))
            self.assertTrue(app.update(replace(data,commits=678),root))
            self.assertIn("678",page.read_text())
            self.assertTrue(page.read_text().startswith("header\n"))
            self.assertTrue(page.read_text().endswith("\nfooter"))
            for f in art.glob("*.svg"):
                tree=ET.parse(f)
                content=" ".join(tree.getroot().itertext())
                self.assertIn("678",content)
                self.assertIn("410",content)
                self.assertIn("11",content)
            page.write_text("no markers")
            with self.assertRaises(ValueError):
                app.update(data,root)
            self.assertEqual(page.read_text(),"no markers")



class FallbackTests(unittest.TestCase):
    def test_calendar_credits_creation_and_keeps_first_tie(self):
        day=date(2025,12,29)
        days={day+timedelta(days=i):n for i,n in enumerate([1,4,0,1,1,0])}
        raw=app.github_stats.daily_stats(days,max(days))
        total,first,active,best=app.streak(json.dumps(raw))
        self.assertEqual((total,first,active.length,best.length),(7,day,2,2))
        self.assertEqual(best.start,day)
        self.assertEqual(active.start,date(2026,1,1))
        days[date(2026,1,4)]=0
        self.assertEqual(app.github_stats.daily_stats(days,max(days))["currentStreak"]["length"],0)
        del days[day+timedelta(days=2)]
        with self.assertRaises(KeyError):
            app.github_stats.daily_stats(days,max(days))

    def test_github_repo_statistics(self):
        queries=[]
        def mock(query):
            queries.append(query)
            if "contributionsCollection" in query:
                return {"contributionsCollection":{"totalCommitContributions":86,"totalPullRequestReviewContributions":2},
                        "pullRequests":{"totalCount":9},"issues":{"totalCount":5},"followers":{"totalCount":35}}
            if "languages(" in query:
                languages={"edges":[{"size":120,"node":{"name":"Kotlin"}},{"size":80,"node":{"name":"Python"}}]}
                return {"repositories":{"pageInfo":{"hasNextPage":False},"nodes":[{"languages":languages}]}}
            return {"repositories":{"pageInfo":{"hasNextPage":"after:" not in query,"endCursor":"next"},
                                    "nodes":[{"stargazerCount":7}]}}
        with patch.object(app.github_stats,"query",side_effect=mock):
            self.assertEqual(app.github_stats.overview()[:3],(14,86,9))
            self.assertEqual(app.github_stats.languages(),[("Kotlin",60.0),("Python",40.0)])
        self.assertTrue(any("after:" in q for q in queries))

    def test_individual_backup(self):
        today=date(2026,1,2)
        def feed(url,parse):
            if url==app.LANGUAGES:
                raise RuntimeError("example outage")
            if url==app.STREAK:
                return parse(fixture())
            return (21,98,8,"B")
        with patch.object(app,"get_parsed",side_effect=feed),patch.object(app.github_stats,"languages",return_value=[("Kotlin",100)]):
            d=app.collect(today)
        self.assertEqual(d.sources,("GitHub Readme Stats","GitHub API","DemoLab"))
        self.assertEqual(d.total,410)
        self.assertEqual(d.commits,98)
        self.assertEqual(d.languages[0][0],"Kotlin")

    def test_reject_stale_nonzero_streak(self):
        with self.assertRaises(ValueError):
            app.checked_streak(app.streak(fixture()),date(2026,1,4))
        self.assertTrue(app.checked_streak(app.streak(fixture()),date(2026,1,3)))

    def test_github_year_boundaries(self):
        def fake(q):
            if q=="createdAt":
                return {"createdAt":"2025-12-31T08:00:00Z"}
            d="2025-12-31" if "2025-01-01" in q else "2026-01-01"
            return {"contributionsCollection":{"contributionCalendar":{"weeks":[{"contributionDays":[{"date":d,"contributionCount":1}]}]}}}
        with patch.object(app.github_stats,"query",side_effect=fake):
            stats=app.github_stats.streak(date(2026,1,1))
        self.assertEqual(stats["currentStreak"]["length"],2)
        self.assertEqual(stats["totalContributions"],2)


if __name__=="__main__":
    import io
    import contextlib
    # Simulated API failures should not create annotations on real GitHub runs.
    with contextlib.redirect_stdout(io.StringIO()):
        unittest.main()
