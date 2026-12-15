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


if __name__ == "__main__":
    unittest.main()
