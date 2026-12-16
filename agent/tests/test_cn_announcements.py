"""中国公司公告 → 关键事件（agent/core/cn_announcements.py）：标题套话、分类、药名、模型答案核对、读取。不访问网络。"""
import json
import os
import tempfile
import unittest

from agent.core import cn_announcements as A


class TitleTests(unittest.TestCase):
    def test_traditional_to_simplified(self):
        self.assertEqual(A.to_hans("自願公告 - 與羅氏達成許可協議"), "自愿公告 - 与罗氏达成许可协议")

    def test_subject_drops_boilerplate_only(self):
        self.assertEqual(A.subject("关于子公司GenSci161注射液境内生产药品注册临床试验申请获得批准的公告"),
                         "子公司GenSci161注射液境内生产药品注册临床试验申请获得批准")
        self.assertEqual(A.subject("内幕消息公告及海外监管公告 - 关于与Novo Nordisk A/S签署 HRS-1596项目授权许可协议的公告"),
                         "与Novo Nordisk A/S签署 HRS-1596项目授权许可协议")
        self.assertEqual(A.subject("海外监管公告 - 上海君实生物医药科技股份有限公司自愿披露关于拓益新增适应症纳入国家医保目录的公告"),
                         "拓益新增适应症纳入国家医保目录")
        self.assertEqual(A.subject("联影医疗关于取得医疗器械注册证的自愿性信息披露公告", ("联影医疗",)), "取得医疗器械注册证")

    def test_classify(self):
        cases = {
            "子公司伏欣奇拜单抗注射液境内生产药品注册临床试验申请获得批准": "管线",
            "JS207联合JS007用于一线治疗晚期肝细胞癌的III期临床试验完成首例患者给药": "管线",
            "HARMONi-6 III期临床达到PFS显著阳性结果": "临床",
            "甲磺酸亮丙瑞林注射液（6M）获得《药品注册证书》": "获批",
            "特瑞普利单抗注射液（皮下注射）上市申请获得受理": "申报",
            "拓益新增适应症纳入国家医保目录": "定价与可及",
            "与Novo Nordisk A/S签署 HRS-1596项目授权许可协议": "合作",
            "根据一般授权配售新股份": "融资",
            "有关出售附属公司的业务发展最新情况": "并购",
            "2025年度业绩快报": "财报披露",
            "控股股东部分股份质押": None,
            "须予披露交易 - 购买理财产品": None,
            "2026年第三季度报告": None,
            "召开2026年第一次临时股东会的通知": None,
            "药明康德从1260H项下中国军工企业名单中移除": "重大事项",
        }
        for text, kind in cases.items():
            self.assertEqual(A.classify(text), kind, text)

    def test_drug_of(self):
        self.assertEqual(A.drug_of("子公司伏欣奇拜单抗注射液境内生产药品注册临床试验申请获得批准"), "伏欣奇拜单抗注射液")
        self.assertEqual(A.drug_of("与Novo Nordisk A/S签署 HRS-1596项目授权许可协议"), "HRS-1596")
        self.assertEqual(A.drug_of("依沃西联合化疗对比替雷利珠单抗联合化疗的AK112-306/HARMONI-6 III期临床达到终点"), "AK112")
        self.assertEqual(A.drug_of("「罗伐昔替尼片」获批上市"), "罗伐昔替尼片")
        self.assertEqual(A.drug_of("获得药物临床试验批准通知书"), "")


class TitleDrugTests(unittest.TestCase):
    def test_title_names(self):
        cases = {"依达方 (依沃西，PD-1 /VEGF) 第三个适应症上市申请获得批准": "依沃西",
                 "国家药品监督管理局批准抗PCSK9单抗信必乐（托莱西单抗注射液）用于治疗": "托莱西单抗注射液",
                 "1类创新药罗伐昔替尼片「Rovadicitinib （TQ05105）」新药上市申请获得受理": "罗伐昔替尼片",
                 "选择性HER2 TKI「宗艾替尼」再次获得CDE突破性治疗资格认定": "宗艾替尼",
                 "SYH2068注射液（双链小干扰RNA药物）获临床试验批准": "SYH2068注射液",
                 "泰它西普获欧盟孤儿药资格认定": "泰它西普",
                 "注射用SHR-A1811获批上市": "注射用SHR-A1811",
                 "SYS 6010 于中国获国家药监局纳入突破性治疗品种名单": "SYS6010",
                 "senaparib用于晚期卵巢癌全人群一线维持治疗的III期临床研究": "senaparib",
                 "新型B7 -H3抗体偶联药物SYS6043的I期临床研究数据于2026年ASCO年会上公布": "SYS6043",
                 "依沃西联合化疗对比替雷利珠联合化疗一线治疗晚期sq-NSCLC的HARMONi-6研究结果": "依沃西",
                 "国家药品监督管理局批准开坦尼 (卡度尼利，PD-1/CTLA-4) 用于一线治疗宫颈癌": "卡度尼利",
                 "公司联合某机构开展研究": ""}
        for title, want in cases.items():
            self.assertEqual(A.drug_of(title), want, title)


class BodyTests(unittest.TestCase):
    def test_drug_names_from_body(self):
        self.assertEqual(A.drugs_in_text("1.药物名称：SHR-4506 注射液 剂型：注射剂 申请事项：临床试验 2.药物名称：注射用 SHR-1219 剂型：注射剂"),
                         ["SHR-4506注射液", "注射用SHR-1219"])
        self.assertEqual(A.drugs_in_text("复红康合”）就注射用那库巴坦（项目代号：OP0595，以下简称“该药品”） 与注射用"), ["注射用那库巴坦"])
        self.assertEqual(A.drugs_in_text("关于对乙酰氨基酚片（以下简称“该药品”）的药品注册申请 药品通用名称：对乙酰氨基酚片 剂型：片剂"),
                         ["对乙酰氨基酚片"])
        self.assertEqual(A.drugs_in_text("收到国家药品监督管理局（以下简称“国家药监局”）核准签发关于 SHR-2005 注射液、注 射用 SHR-1501、"
                                         "阿得贝利单抗注射液的《药物临床试验批准通知书》 药品名称 SHR-2005 注射液"),
                         ["SHR-2005注射液", "注射用SHR-1501", "阿得贝利单抗注射液"])
        self.assertEqual(A.drugs_in_text("本公司董事会及全体董事保证本公告内容不存在任何虚假记载"), [])


class UpdateTests(unittest.TestCase):
    """update：例行公告不存，标题没药名的读正文，规则认不出的排队；网络失败沿用上次的结果。"""

    class Ctx:
        def __init__(self, root):
            import datetime as dt
            self.root, self.today = root, dt.date(2026, 12, 16)

        def state_dir(self, cid):
            return os.path.join(self.root, "state", cid)

        def llm(self, cid):
            from agent.core.llmq import Responder
            return Responder(os.path.join(self.root, "state"), cid, self.today, use_gpt=False)

    class Res:
        def __init__(self):
            self.warnings, self.notes = [], []

    def test_update(self):
        from unittest import mock
        titles = [{"date": "2026-12-01", "title": "关于获得药物临床试验批准通知书的公告", "cat": "", "url": "https://x/1.pdf"},
                  {"date": "2026-11-01", "title": "关于控股股东部分股份质押的公告", "cat": "", "url": "https://x/2.pdf"},
                  {"date": "2026-10-01", "title": "关于与某公司就XYZ-101订立安排的公告", "cat": "", "url": "https://x/3.pdf"}]
        ad = mock.Mock()
        ad.announcements.return_value = titles
        ad.__name__ = "agent.adapters.cninfo"
        with tempfile.TemporaryDirectory() as d, \
                mock.patch("agent.adapters.cn_pdf.announcement_text", return_value="药物名称：HRS-1234 片 剂型：片剂") as body:
            ctx, res = self.Ctx(d), self.Res()
            A.update({"id": "co", "name_zh": "某公司"}, ctx, res, ad)
            rec = A.load(ctx.state_dir("co"))
            self.assertEqual([x["url"] for x in rec["items"]], ["https://x/1.pdf", "https://x/3.pdf"])     # 质押公告不存
            self.assertEqual(rec["items"][0]["drug"], "HRS-1234片")
            self.assertEqual(body.call_count, 1)
            asks = os.listdir(os.path.join(d, "state", "co", "llm"))
            self.assertEqual(len(asks), 1)                                                     # 认不出的一条排队
            self.assertTrue(res.notes)
            ev = A.events(ctx.state_dir("co"), {"name_zh": "某公司"})
            self.assertEqual([(e["type"], e["product"]) for e in ev], [("管线", "HRS-1234片")])
            # 第二天网络失败：沿用已存的结果，不读正文
            ad.announcements.side_effect = OSError("网络不通")
            A.update({"id": "co", "name_zh": "某公司"}, ctx, self.Res(), ad)
            self.assertEqual(A.load(ctx.state_dir("co"))["items"], rec["items"])
            self.assertEqual(body.call_count, 1)


class JudgeTests(unittest.TestCase):
    def test_answers_are_checked_against_titles(self):
        items = [{"id": "ann-1", "title": "与某公司就XYZ-101订立安排"}, {"id": "ann-2", "title": "某事项"}]
        answer = {"items": [{"id": "ann-1", "type": "合作", "product": "XYZ-101"},
                            {"id": "ann-2", "type": "例行", "product": ""},
                            {"id": "ann-3", "type": "合作", "product": ""},             # 没问过
                            {"id": "ann-1", "type": "不知道", "product": ""}]}          # 类型不在范围里（后一条不覆盖前一条）
        got = A.judge(items, answer)
        self.assertEqual(got, {"ann-1": {"type": "合作", "product": "XYZ-101"}, "ann-2": {"type": None, "product": ""}})
        self.assertEqual(A.judge(items, {"items": [{"id": "ann-1", "type": "合作", "product": "ABC-9"}]}), {})   # 药名不在标题里


class EventsTests(unittest.TestCase):
    def test_events_from_state(self):
        with tempfile.TemporaryDirectory() as d:
            rec = {"source": "hkex", "items": [
                {"id": "ann-a", "date": "2026-08-12", "title": "自愿公告 - 罗伐昔替尼片获批上市", "url": "https://www1.hkexnews.hk/a.pdf"},
                {"id": "ann-b", "date": "2026-07-01", "title": "自愿公告 - 与某公司就XYZ-101订立安排", "url": "https://www1.hkexnews.hk/b.pdf"},
                {"id": "ann-c", "date": "2026-06-01", "title": "自愿公告 - 某事项", "url": "https://www1.hkexnews.hk/c.pdf"}],
                "judged": {"ann-b": {"type": "合作", "product": "XYZ-101", "by": "Claude"}}}
            with open(os.path.join(d, "announcements.json"), "w", encoding="utf-8") as f:
                json.dump(rec, f, ensure_ascii=False)
            got = {e["id"]: e for e in A.events(d, {"name_zh": "某公司"})}
        self.assertEqual(set(got), {"ann-a", "ann-b"})                       # 认不出又没答案的不列
        self.assertEqual((got["ann-a"]["type"], got["ann-a"]["product"], got["ann-a"]["basis"]), ("获批", "罗伐昔替尼片", "披露易公告"))
        self.assertEqual((got["ann-b"]["type"], got["ann-b"]["product"]), ("合作", "XYZ-101"))
        self.assertEqual(got["ann-a"]["title"], "罗伐昔替尼片获批上市")


if __name__ == "__main__":
    unittest.main()
