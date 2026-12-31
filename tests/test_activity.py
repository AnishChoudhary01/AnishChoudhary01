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
    return dict(login="Example", followers=dict(totalCount=4),
                repositories=dict(totalCount=3), contributionsCollection=dict(
                contributionCalendar=dict(totalContributions=sum(d["contributionCount"] for w in weeks for d in w["contributionDays"]),weeks=weeks)))


class ActivityTests(unittest.TestCase):
    def test_placeholders_no_fictional_statistics(self):
        for svg in activity.pending():
            ET.fromstring(svg)
            self.assertIn("AWAITING FIRST SYNC",svg)
            self.assertNotIn("0 contributions",svg)

    def test_real_values_from_input(self):
        data = fixture()
        stats, graph = activity.render(data,"2026-01-01")
        ET.fromstring(stats)
        parsed = ET.fromstring(graph)
        calendar = data["contributionsCollection"]["contributionCalendar"]
        total = calendar["totalContributions"]
        self.assertIn(f"{total:,} contributions",graph)
        self.assertIn("FOLLOWERS",stats)
        cells = parsed.findall(".//{*}rect[{*}title]")
        expected = [f"{day['date']}: {day['contributionCount']} contribution(s)"
                    for week in calendar["weeks"] for day in week["contributionDays"]]
        self.assertEqual(expected, [cell.find("{*}title").text for cell in cells])

        runs = parsed.findall(".//{*}animateTransform")
        self.assertEqual(2, len(runs))
        self.assertIn("prefers-reduced-motion: reduce", graph)
        for run, band in zip(runs, (cells[:27 * 7], cells[27 * 7:])):
            start_x, start_y = map(int, run.get("from").split())
            end_x, end_y = map(int, run.get("to").split())
            self.assertEqual(start_y, end_y)
            self.assertLess(start_y, min(int(cell.get("y")) for cell in band))
            self.assertEqual(start_x, int(band[0].get("x")) + 10)
            self.assertEqual(end_x, int(band[-1].get("x")) + 10)

    def test_single_week_has_stationary_courier(self):
        data = fixture()
        calendar = data["contributionsCollection"]["contributionCalendar"]
        calendar["weeks"] = calendar["weeks"][:1]
        calendar["totalContributions"] = sum(day["contributionCount"]
                                             for day in calendar["weeks"][0]["contributionDays"])
        _, graph = activity.render(data, "2026-01-01")
        parsed = ET.fromstring(graph)
        self.assertEqual(7, len(parsed.findall(".//{*}rect[{*}title]")))
        self.assertEqual(1, len(parsed.findall(".//{*}use[@href='#lunar-courier']")))
        self.assertIsNone(parsed.find(".//{*}animateTransform"))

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
        for name in ("moon-knight-hero","cyberrecon","flood","outreachos","stats","contributions","footer"):
            self.assertIn(f"assets/{name}.svg",readme)
            self.assertTrue((ROOT/"assets"/f"{name}.svg").is_file())


if __name__=="__main__":
    unittest.main()
