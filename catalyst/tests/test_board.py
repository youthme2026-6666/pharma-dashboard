"""线索台底稿：行编号不能变（收藏和笔记挂在上面），归类表不能指向不存在的事件。"""
import importlib.util
import json
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def mod(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class BoardTest(unittest.TestCase):
    def test_row_ids_are_stable(self):
        b, rid = mod("board"), json.load(open(os.path.join(HERE, "config", "board.json"), encoding="utf-8"))["rid"]
        for drug, ind, want in (("ivonescimab", "鳞状 NSCLC 一线", "ivonescimab-6c7f"), ("ivonescimab", "非鳞 NSCLC 一线", "ivonescimab-6aff"), ("a_lilly_ly3437943", "肥胖", "a-lilly-ly3437943-6656"),
                                ("a_biontech_bnt316_onc_392", "鳞状 NSCLC，免疫治疗之后", "x-gotistobart-5c8e"), ("a_gilead_anitocabtagene_autoleucel", "多发性骨髓瘤，四线及以后", "x-anitocel-620e")):
            self.assertEqual(b.row_id(rid, drug, ind), want)

    def test_config_points_to_real_events(self):
        c = json.load(open(os.path.join(HERE, "config", "board.json"), encoding="utf-8"))
        cur = {e["id"] for e in json.load(open(os.path.join(HERE, "data", "curated.json"), encoding="utf-8"))["events"]}
        self.assertEqual([i for i in c["ids"] if i not in cur], [])
        self.assertTrue(all(len(x) == 3 for x in c["ind"]) and all(len(x) == 2 for x in c["nct"].values()))


if __name__ == "__main__":
    unittest.main()
