import datetime as dt
import importlib.util
from pathlib import Path
import unittest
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
        streak, graph = activity.render(data, "2026-01-10")
        summary = ET.fromstring(streak).findtext("{*}desc")
        parsed = ET.fromstring(graph)
        calendar = data["contributionsCollection"]["contributionCalendar"]
        total = calendar["totalContributions"]
        self.assertIn(f"{total:,} contributions",graph)
        self.assertIn(f"Total Contributions: {total:,}", summary)
        self.assertIn("Current Streak:", summary)
        self.assertIn("Longest Streak:", summary)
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
        _, graph = activity.render(data, "2025-01-11")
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
        streak, calendar = activity.render(fixture(), "2026-01-10")
        for svg in (streak, calendar):
            root = ET.fromstring(svg)
            self.assertIn("prefers-color-scheme: dark", root.findtext("{*}style"))
            self.assertFalse(any(int(rect.get("width")) >= 100 for rect in root.findall("{*}rect")))
        cells = ET.fromstring(calendar).findall(".//{*}rect[{*}title]")
        for cell in cells:
            zero = cell.findtext("{*}title").endswith(": 0 contribution(s)")
            self.assertEqual(zero, cell.get("fill") == "var(--empty)")

    def test_invalid_data_rejected(self):
        data = fixture()
        data["contributionsCollection"]["contributionCalendar"]["weeks"][0]["contributionDays"][0]["contributionCount"] = -1
        with self.assertRaises(ValueError):
            activity.render(data,"2026-01-01")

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
