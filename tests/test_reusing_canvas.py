import tkinter as tk
import unittest

import study_tracker as st


def visible(c):
    """쌓인 순서대로, 화면에 보이는 도형의 (종류, 좌표, 옵션)"""
    return [
        (c.type(i), c.coords(i), {k: str(v[-1]) for k, v in c.itemconfigure(i).items() if k != "state"})
        for i in c.find_all() if c.itemcget(i, "state") != "hidden"
    ]


class TestReusingCanvas(unittest.TestCase):
    def test_redraw_matches_plain_canvas_and_reuses_items(self):
        root = tk.Tk()
        root.withdraw()
        plain, reused = tk.Canvas(root), st.ReusingCanvas(root)
        try:
            for f in (0, 1, 7, 2, 0, 7):
                for c in (plain, reused):
                    c.delete("all")
                    for i in range(f):
                        c.create_oval(i, f, i + 9, 30, fill="#111111" if f % 2 else "#222222")
                        c.create_line(0, i, f, 9, width=f)
                    c.create_text(5, 5, text=str(f))
                    c.create_polygon([(0, 0), (f, 9), (9, 9)], outline="#333333")
                self.assertEqual(visible(reused), visible(plain))
            self.assertEqual(len(reused.find_all()), 16)  # 7 ovals + 7 lines + text + polygon
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
