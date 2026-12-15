import unittest

import emblem
import study_tracker as st


class TestEmblem(unittest.TestCase):
    def test_every_rank_renders_distinctly(self):
        images = {}
        for mins in (0, 400, 1500, 2500, 3500, 4500, 5500, 6500, 7500, 8500, 9500):
            rk = st.get_rank_info(mins)[0]
            im = emblem.render_emblem(rk, 1.0)
            self.assertEqual(im.size, (emblem.SIZE_W, emblem.SIZE_H))
            box = im.getbbox()
            # 잘려 나가면 그림이 가장자리에 닿는다
            self.assertTrue(box[0] > 0 and box[1] > 0 and box[2] < im.width and box[3] < im.height, (mins, box))
            images[rk["full_name"]] = im.tobytes()
        self.assertEqual(len(set(images.values())), len(images))

    def test_hue_shift_changes_color_not_shape(self):
        im = emblem.render_emblem(st.get_rank_info(8500)[0], 1.0)
        shifted = emblem.shift_image(im, 0.5)
        self.assertEqual(shifted.getchannel("A").tobytes(), im.getchannel("A").tobytes())
        self.assertNotEqual(shifted.tobytes(), im.tobytes())
        self.assertEqual(emblem.shift_color("#FF0000", 0.5), "#00FFFF")

    def test_each_star_level_changes_color_by_its_own_range(self):
        spans = []
        for lv in range(6):
            turns = [emblem.hue_turn(lv, t) for t in range(3600)]
            spans.append(max(turns) - min(turns))
        self.assertEqual(spans[0], 0)
        self.assertEqual(spans, sorted(spans))
        self.assertEqual(len(set(spans)), 6)


if __name__ == "__main__":
    unittest.main()
