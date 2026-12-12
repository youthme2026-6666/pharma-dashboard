"""静态排查（robot/audit.py）：用一份很小的 catalysts.json 看每类问题都能被找出来，连得上的不误报。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "robot"))
import audit  # noqa: E402


def data():
    return {
        "meta": {"today": "2026-12-12"},
        "drugs": {"dapagliflozin": {"n": "达格列净", "en": "dapagliflozin"}, "a_x_p3": {"en": "foo"}, "a_x_p3b": {}, "pembro": {"n": "帕博利珠单抗", "en": "pembrolizumab"}},
        "events": [{"drug": "a_x_p3b", "past": False}, {"drug": "pembro", "past": True}, {"drug": "a_x_appr", "past": True, "kind": "decision", "res": "approved", "date": "2026-08-28"}],
        "fin": {"XX": {"prod": {"axis": "product", "items": [
            {"n": "安达唐（达格列净）", "en": "Farxiga", "m": "Farxiga"},          # 靠中文通用名对上
            {"n": "可瑞达（Keytruda）", "en": "Keytruda", "m": "Keytruda"},        # 靠别名对上
            {"n": "Zzzmab", "en": "Zzzmab", "m": "Zzzmab"},                         # 对不上
            {"n": "其他产品", "en": "Other", "m": "Other"},                          # 合计行，不算
            {"n": "Mabsy", "en": "Mabsy", "m": "Mabsy"}]}},                         # 对上公司申报资产
            "YY": {"prod": {"axis": "segment", "items": [{"n": "制药", "m": "Pharma"}]}}},
        "tickers": [{"id": "XX", "name": "某公司", "assets": [
            {"id": "dapagliflozin", "n": "达格列净", "ph": "approved"},
            {"id": "pembro", "n": "帕博利珠单抗", "ph": "approved", "al": ["Keytruda"]},
            {"id": "a_x_p3", "n": "foomab", "ph": "p3"},
            {"id": "a_x_p3b", "n": "barmab", "ph": "filed"},
            {"id": "reg_x", "n": "foomab + 化疗", "ph": "p3"},
            {"id": "a_x_old", "n": "oldmab", "ph": "approved"},
            {"id": "a_x_appr", "n": "newmab", "ph": "filed"}],                         # 已批准，药物库还写已申报
            "xa": [{"id": "x.mabsy", "n": "Mabsy", "g": "", "al": [], "drug": None, "ph": "approved"},
                   {"id": "x.opd", "n": "OPDIVOª", "g": "", "al": [], "drug": None, "ph": "approved"},
                   {"id": "x.code", "n": "IMA401", "g": "IMA401", "al": [], "drug": None, "ph": "approved"},
                   {"id": "x.p3", "n": "foomab", "g": "", "al": [], "drug": "a_x_p3", "ph": "filed"}]},
            {"id": "YY", "name": "分部公司", "assets": [], "xa": []}],
    }


class Audit(unittest.TestCase):
    def test_finds_each_kind(self):
        got = {}
        for i in audit.audit(data()):
            got.setdefault(i["k"], []).append(i["name"])
        self.assertEqual(sorted(got["no_event"]), ["foomab", "foomab + 化疗"])      # barmab 有接下来的揭晓
        self.assertEqual(got["regimen"], ["foomab + 化疗"])
        self.assertEqual(got["no_event_appr"], ["达格列净", "oldmab"])               # 帕博利珠单抗有已揭晓的
        self.assertEqual(got["prod_unlinked"], ["Zzzmab"])                           # 分部口径的公司不查
        self.assertEqual(got["mark"], ["OPDIVOª"])
        self.assertEqual(got["approved_code"], ["IMA401"])
        self.assertEqual(sorted(got["phase_mismatch"]), ["foomab", "newmab"])    # newmab 不再算“没有揭晓”

    def test_only_and_render(self):
        items = audit.audit(data(), {"YY"})
        self.assertEqual(items, [])
        md = audit.render(audit.audit(data()), data())
        self.assertIn("| 材料没找到 | 三期 / 已申报药没有接下来的揭晓（`no_event`） | 2 |", md)
        self.assertIn("#companies/c-xx/p-Zzzmab", md)


if __name__ == "__main__":
    unittest.main()
