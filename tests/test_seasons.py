import datetime
import unittest

from test_study_tracker import Base, rec, st

d = datetime.date


class TestCalendarRules(unittest.TestCase):
    def test_semester_start_dates(self):
        for year, month, want in ((2025, 3, d(2025, 3, 4)), (2026, 3, d(2026, 3, 3)), (2027, 3, d(2027, 3, 2)),
                                  (2026, 9, d(2026, 9, 1)), (2024, 9, d(2024, 9, 2))):
            self.assertEqual(st.semester_start(year, month), want)

    def test_windows_are_contiguous(self):
        self.assertEqual(st.season_window(d(2026, 12, 21)), ("2026-2 학기", d(2026, 9, 1), d(2026, 12, 21)))
        self.assertEqual(st.season_window(d(2026, 12, 22)), ("2026 겨울방학", d(2026, 12, 22), d(2027, 3, 1)))
        self.assertEqual(st.season_window(d(2027, 1, 1))[0], "2026 겨울방학")
        self.assertEqual(st.season_window(d(2027, 3, 2))[0], "2027-1 학기")
        self.assertEqual(st.season_window(d(2027, 7, 1))[0], "2027 여름방학")


class TestRollover(Base):
    def test_old_season_is_archived_and_records_kept(self):
        st.season_window = self.real_window  # tearDown이 원래대로 되돌림
        today = d.today()
        old_start = st.season_window(today)[1] - datetime.timedelta(days=30)
        _, _, old_end = st.season_window(old_start)
        day = old_start.isoformat()
        app = self.boot({"season_start_date": day, "season_seconds": 3600, "records": {day: rec(3600)}})
        hist = app.data["season_history"]
        self.assertEqual((len(hist), hist[0]["ended_at"], app.data["season"]), (1, old_end.isoformat(), 2))
        self.assertEqual(app.data["season_start_date"], st.season_window(today)[1].isoformat())
        self.assertEqual(app.data["season_seconds"], 0)
        self.assertEqual(app.get_day_seconds(day), 3600)
        app.add_study_seconds(day, 600)  # 늦게 도착한 지난 시즌 기록
        self.assertEqual(app.data["season_seconds"], 0)
        app.check_and_run_midnight_settlements(notify=False)
        self.assertEqual(len(app.data["season_history"]), 1)


if __name__ == "__main__":
    unittest.main()
