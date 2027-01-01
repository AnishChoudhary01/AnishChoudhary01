import datetime as dt
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("activity", ROOT/"scripts/update_activity.py")
activity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(activity)


class ActivityTests(unittest.TestCase):
    def test_placeholders_no_fictional_statistics(self):
        for svg in activity.pending():
            ET.fromstring(svg)
            self.assertIn("AWAITING FIRST SYNC",svg)
            self.assertNotIn("0 contributions",svg)

    def test_streaks_count_consecutive_dates_and_allow_the_open_day(self):
        first = dt.date(2027, 1, 1)
        dates = [first + dt.timedelta(days=i) for i in (0, 1, 3, 4, 5, 6)]
        counts = [8, 1, 1, 1, 1, 0]
        current, longest = activity.streaks(dates, counts, dates[-1])
        self.assertEqual((dates[2], dates[4]), current)
        self.assertEqual(current, longest)
        tomorrow = dates[-1] + dt.timedelta(days=1)
        self.assertEqual((None, longest), activity.streaks(dates, counts, tomorrow))
        self.assertEqual((None, None), activity.streaks(dates, [0] * len(dates), tomorrow))

    def test_overviews_are_transparent_compact_and_have_no_visible_dates(self):
        day = dt.date(2027, 1, 1)
        desktop, mobile = activity.render_overviews({day: 2}, day, day, {"Python": 9})
        for svg in (desktop, mobile):
            root = ET.fromstring(svg)
            self.assertIn("prefers-color-scheme: dark", root.findtext("{*}style"))
            self.assertTrue(all(rect.get("class") == "language-segment" for rect in root.findall(".//{*}rect")))
            for label in root.findall(".//{*}text"):
                self.assertLessEqual(int(label.get("font-size")), 24)
                self.assertLessEqual(int(label.get("font-weight")), 600)
                self.assertNotIn("2027", label.text)
                self.assertNotIn("member since", label.text.lower())
            self.assertNotIn("lunar-courier", svg)

    def test_history_deduplicates_annual_edges_and_keeps_cross_year_streak(self):
        created = dt.datetime(2026, 12, 30, 15, tzinfo=dt.timezone.utc)
        now = dt.datetime(2027, 1, 2, 11, tzinfo=dt.timezone.utc)

        def calendar(counts):
            days = [{"date": day, "contributionCount": count} for day, count in counts]
            return {"user": {"contributionsCollection": {"contributionCalendar": {
                "weeks": [{"contributionDays": days}],
            }}}}

        first = calendar([("2026-12-30", 1), ("2026-12-31", 2), ("2027-01-01", 3)])
        second = calendar([("2026-12-31", 2), ("2027-01-01", 3), ("2027-01-02", 4)])
        with patch.object(activity, "graphql", side_effect=[first, second]) as graphql:
            daily = activity.fetch_lifetime("Example", "token", created, now)
        self.assertEqual(2, graphql.call_count)
        self.assertEqual(created.isoformat(), graphql.call_args_list[0].args[1]["start"])
        self.assertEqual(now.isoformat(), graphql.call_args_list[1].args[1]["end"])
        self.assertEqual(10, sum(daily.values()))
        self.assertEqual((created.date(), now.date()), activity.streaks(daily.keys(), daily.values(), now.date())[0])
        overview, _ = activity.render_overviews(daily, created.date(), now.date(), {"Python": 1})
        summary = ET.fromstring(overview).findtext("{*}desc")
        self.assertIn("GitHub account created 2026-12-30", summary)
        self.assertIn("Total Contributions: 10", summary)
        self.assertIn("Current Streak: 4 days", summary)
        self.assertIn("Longest Streak: 4 days", summary)

    def test_leap_year_windows_have_no_gaps_and_never_exceed_365_dates(self):
        start = dt.datetime(2024, 1, 1, tzinfo=dt.timezone.utc)
        now = dt.datetime(2025, 1, 2, tzinfo=dt.timezone.utc)
        windows = list(activity.annual_windows(start, now))
        self.assertEqual([365, 1, 2], [(end.date() - start.date()).days + 1 for start, end in windows])
        for (_, previous_end), (next_start, _) in zip(windows, windows[1:]):
            self.assertEqual(next_start, previous_end + dt.timedelta(microseconds=1))

    def test_language_percentages_exclude_notebooks_from_the_denominator(self):
        label = activity.language_column({"Jupyter Notebook": 500, "Python": 75, "JavaScript": 25})[1]
        self.assertIn("Excludes Jupyter Notebook", label)
        self.assertIn("Python: 75.0%; JavaScript: 25.0%", label)
        shape, summary = activity.language_column({"Jupyter Notebook": 500})
        self.assertNotIn('class="language-segment"', shape)
        self.assertIn("No source-language bytes", summary)

    def test_failed_historical_request_preserves_existing_assets(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in activity.ACTIVITY_ASSETS:
                (folder / name).write_bytes(b"last successful snapshot")
            with patch("sys.argv", ["update_activity.py", "--assets", str(folder)]), \
                 patch.dict("os.environ", {"GITHUB_TOKEN": "test-token"}), \
                 patch.object(activity, "fetch", return_value={"createdAt": "2024-09-07T07:11:43Z"}), \
                 patch.object(activity, "fetch_lifetime", side_effect=RuntimeError("GitHub request failed")):
                with self.assertRaisesRegex(RuntimeError, "GitHub request failed"):
                    activity.main()
            self.assertEqual(set(activity.ACTIVITY_ASSETS), {path.name for path in folder.iterdir()})
            for name in activity.ACTIVITY_ASSETS:
                self.assertEqual(b"last successful snapshot", (folder / name).read_bytes())

    def test_static_svg_files(self):
        for path in (ROOT/"assets").glob("*.svg"):
            doc = ET.parse(path)
            self.assertTrue(doc.getroot().attrib["viewBox"])
            self.assertNotIn("<script",path.read_text())
        readme = (ROOT/"README.md").read_text()
        for name in ("violet-kaiju-banner.jpg", *activity.ACTIVITY_ASSETS):
            self.assertIn(f"assets/{name}", readme)
            self.assertTrue((ROOT / "assets" / name).is_file())


if __name__=="__main__":
    unittest.main()
