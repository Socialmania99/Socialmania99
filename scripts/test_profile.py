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
        with patch.object(app,"get",return_value=b"not json"),patch.object(app.time,"sleep"),patch.object(app,"update") as write:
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
            self.assertFalse(app.update(replace(data,today=data.today+timedelta(days=1)),root))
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


if __name__=="__main__":
    unittest.main()
