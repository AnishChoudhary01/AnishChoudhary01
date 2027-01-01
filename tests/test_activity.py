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


def fixture():
    # Synthetic input used for in-memory renderer tests only; never committed as a published statistic.
    start = dt.date(2025,1,5)
    weeks = []
    for w in range(53):
        days = []
        for r in range(7):
            day = start+dt.timedelta(days=w*7+r)
            days.append(dict(date=day.isoformat(),weekday=r,contributionCount=(w+r)%5))
        weeks.append(dict(contributionDays=days))
    return dict(login="Example", contributionsCollection=dict(
                contributionCalendar=dict(totalContributions=sum(d["contributionCount"] for w in weeks for d in w["contributionDays"]),weeks=weeks)))


class ActivityTests(unittest.TestCase):
    def test_placeholders_no_fictional_statistics(self):
        for svg in activity.pending():
            ET.fromstring(svg)
            self.assertIn("AWAITING FIRST SYNC",svg)
            self.assertNotIn("0 contributions",svg)

    def test_real_values_from_input(self):
        data = fixture()
        graph = activity.render_calendar(data)
        parsed = ET.fromstring(graph)
        calendar = data["contributionsCollection"]["contributionCalendar"]
        total = calendar["totalContributions"]
        self.assertIn(f"{total:,} contributions",graph)
        cells = parsed.findall(".//{*}rect[{*}title]")
        expected = [f"{day['date']}: {day['contributionCount']} contribution(s)"
                    for week in calendar["weeks"] for day in week["contributionDays"]]
        self.assertEqual(expected, [cell.find("{*}title").text for cell in cells])

        self.assertEqual(len(calendar["weeks"]), len({cell.get("x") for cell in cells}))
        self.assertEqual(7, len({cell.get("y") for cell in cells}))
        run = parsed.find(".//{*}g[@class='motion']/{*}animateTransform")
        self.assertIsNotNone(run)
        first_x, y = map(int, run.get("from").split())
        last_x, end_y = map(int, run.get("to").split())
        self.assertEqual(y, end_y)
        self.assertLess(y, min(int(cell.get("y")) for cell in cells))
        self.assertEqual(first_x, int(cells[0].get("x")) + 6)
        self.assertEqual(last_x, int(cells[-1].get("x")) + 6)
        self.assertIn("prefers-reduced-motion: reduce", graph)

    def test_single_week_has_stationary_courier(self):
        data = fixture()
        calendar = data["contributionsCollection"]["contributionCalendar"]
        calendar["weeks"] = calendar["weeks"][:1]
        calendar["totalContributions"] = sum(day["contributionCount"]
                                             for day in calendar["weeks"][0]["contributionDays"])
        graph = activity.render_calendar(data)
        parsed = ET.fromstring(graph)
        self.assertEqual(7, len(parsed.findall(".//{*}rect[{*}title]")))
        self.assertIsNotNone(parsed.find(".//{*}use[@href='#lunar-courier']"))
        self.assertIsNone(parsed.find(".//{*}animateTransform"))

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

    def test_panels_are_transparent_and_adapt_to_the_page_theme(self):
        day = dt.date(2027, 1, 1)
        desktop, mobile = activity.render_overviews({day: 2}, day, day, {"Python": 9})
        calendar = activity.render_calendar(fixture())
        for svg in (desktop, mobile, calendar):
            root = ET.fromstring(svg)
            self.assertIn("prefers-color-scheme: dark", root.findtext("{*}style"))
            self.assertFalse(any(int(rect.get("height")) >= 100 for rect in root.findall("{*}rect")))
        cells = ET.fromstring(calendar).findall(".//{*}rect[{*}title]")
        for cell in cells:
            zero = cell.findtext("{*}title").endswith(": 0 contribution(s)")
            self.assertEqual(zero, cell.get("fill") == "var(--empty)")

    def test_invalid_data_rejected(self):
        data = fixture()
        data["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"][0]["contributionCount"] = -1
        with self.assertRaises(ValueError):
            activity.render_calendar(data)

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
