"""公司管线采集：文字转换、挑段落、GPT 输出的原文核对、导入金字塔（不访问网络，GPT 用假的）。"""
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile

from agent.pipelines import extract as X
from agent.pipelines import run as R
from agent.pipelines import text as T

LILLY_10K = """<html><body><p>Clinical Development Pipeline</p>
<table>
<tr><td>Compound</td><td></td><td>Indication/Study</td><td>Status</td><td>Developments</td></tr>
<tr><td colspan="5">Cardiometabolic Health</td></tr>
<tr><td>Tirzepatide (Mounjaro, Zepbound)</td><td></td><td>Heart failure with preserved ejection fraction</td><td>Approved</td><td>Approved in the EU.</td></tr>
<tr><td></td><td></td><td>Type 1 diabetes</td><td>Phase 3</td><td>Phase 3 trials were initiated.</td></tr>
<tr><td>Orforglipron</td><td></td><td>Obesity(1)</td><td>Submitted</td><td>Submitted in the U.S., the EU, and Japan.</td></tr>
<tr><td>Lepodisiran</td><td></td><td>Atherosclerotic cardiovascular disease</td><td>Phase 3</td><td>Phase 3 trial is ongoing.</td></tr>
</table>
<p>Revenue was $65,179 million.</p></body></html>"""


class FakeGPT:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), []
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
        self.available = True

    def respond(self, instructions, user_input, **kw):
        self.calls.append(user_input)
        return {"data": self.answers.pop(0) if self.answers else {"rows": []}, "status": "completed"}


def row(asset, ind, phase, quote, **kw):
    r = dict(asset=asset, code="", inn="", brand="", indication=ind, phase=phase, region="", mechanism="", partner="",
             status="active", quote=quote)
    r.update(kw)
    return r


class Text(unittest.TestCase):
    def test_html_tables_keep_columns(self):
        t = T.html_text(LILLY_10K)
        self.assertIn("Tirzepatide (Mounjaro, Zepbound) | | Heart failure with preserved ejection fraction | Approved | Approved in the EU.", t)
        self.assertIn("\n| | Type 1 diabetes | Phase 3 |", "\n" + t)     # 同一药物的后续行：药名格空着，列不挪
        self.assertIn("Cardiometabolic Health", t)

    def test_xlsx_empty_cells_do_not_shift(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("xl/sharedStrings.xml", '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                       '<si><t>Compound</t></si><si><t>Indication</t></si><si><t>Phase</t></si><si><t>GSK123</t></si><si><t>Asthma</t></si><si><t>III</t></si></sst>')
            z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'
                       '<row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c><c r="C1" t="s"><v>2</v></c></row>'
                       '<row r="2"><c r="A2" t="s"><v>3</v></c><c r="C2" t="s"><v>5</v></c></row>'
                       '<row r="3"><c r="B3" t="s"><v>4</v></c></row></sheetData></worksheet>')
        t = T.xlsx_text(buf.getvalue())
        self.assertEqual(t.split("\n"), ["=== sheet 1", "Compound | Indication | Phase", "GSK123 | | III", "| Asthma"])

    def test_links_absolute(self):
        got = T.links('<a href="/files/Public-Pipeline-4Q2026.pdf">PDF</a><a href="https://x.com/a.pdf">b</a>', "https://www.merck.com/research/")
        self.assertEqual(got[0], ("https://www.merck.com/files/Public-Pipeline-4Q2026.pdf", "PDF"))


class Extract(unittest.TestCase):
    def setUp(self):
        self.text = T.html_text(LILLY_10K)
        self.cn = X._n(self.text)

    def test_sections_pick_pipeline_table(self):
        chunks = X.sections(self.text)
        self.assertEqual(len(chunks), 1)
        self.assertIn("Lepodisiran", chunks[0])

    def test_verify(self):
        ok = lambda r: X.verify(r, self.cn)
        self.assertEqual(ok(row("Orforglipron", "Obesity", "Submitted", "Orforglipron | | Obesity(1) | Submitted | Submitted in the U.S., the EU, and Japan.")), (True, ""))
        # 后续行省略了药名：药名在前文里也算
        self.assertTrue(ok(row("Tirzepatide", "Type 1 diabetes", "Phase 3", "Type 1 diabetes | Phase 3 | Phase 3 trials were initiated."))[0])
        self.assertEqual(ok(row("Orforglipron", "Obesity", "Phase 2", "Orforglipron Obesity(1) Phase 2"))[1], "引用不在原文里")
        self.assertEqual(ok(row("Orforglipron", "Hypertension", "Submitted", "Orforglipron | | Obesity(1) | Submitted"))[1], "适应证不在引用里")
        self.assertEqual(ok(row("Retatrutide", "Obesity", "Submitted", "Orforglipron | | Obesity(1) | Submitted"))[1], "药名不在引用和前文里")
        self.assertEqual(ok(row("Orforglipron", "Obesity", "soon", "Orforglipron | | Obesity(1) | Submitted"))[1], "阶段原文看不出阶段")
        self.assertEqual(ok(row("Orforglipron", "Obesity", "Approved", "Orforglipron | | Obesity(1) | Submitted"))[0], True)   # “Approved”出现在前面的行里

    def test_phase_from_page_header(self):
        cn = X._n("=== page 5\nPhase 3 Phase 3\nCancer\nNSCLC\nsacituzumab tirumotecan MK-2870\n")
        self.assertTrue(X.verify(row("MK-2870", "NSCLC", "Phase 3", "sacituzumab tirumotecan MK-2870"), cn)[0] is False)   # 适应证必须在引用里
        self.assertTrue(X.verify(row("MK-2870", "NSCLC", "Phase 3", "NSCLC sacituzumab tirumotecan MK-2870"), cn)[0])

    def test_run_gpt_filters_and_dedups(self):
        good = row("Lepodisiran", "Atherosclerotic cardiovascular disease", "Phase 3", "Lepodisiran | | Atherosclerotic cardiovascular disease | Phase 3")
        fake = FakeGPT([{"rows": [good, dict(good), row("Madeupumab", "Gout", "Phase 2", "Madeupumab Gout Phase 2")]}])
        rows, dropped = X.run_gpt(fake, X.sections(self.text), "lilly", "10-K")
        self.assertEqual([r["asset"] for r in rows], ["Lepodisiran"])
        self.assertEqual(dropped, {"引用不在原文里": 1})

    def test_events_verify(self):
        cn = X._n("Regulatory approvals\nMedicine | Trial | Indication | Region\nDatroway | TROPION-Breast02 | 1L TNBC | EU, JP, CN\n")
        ev = {"asset": "Datroway", "indication": "1L TNBC", "event": "approval", "region": "EU", "phase": "", "note": "欧盟获批", "quote": "Datroway | TROPION-Breast02 | 1L TNBC | EU, JP, CN"}
        self.assertTrue(X.verify(ev, cn, "events")[0])
        self.assertFalse(X.verify(dict(ev, quote="Datroway approved in the US for 1L TNBC"), cn, "events")[0])


class Milestones(unittest.TestCase):
    """业绩公告里公司说的“预计何时”：引用必须在原文里，时间说法必须在引用里、带年份，药名在引用或前文里。"""
    TEXT = ("Vertex remains on track to complete enrollment in both Phase 3 studies of suzetrigine in diabetic peripheral neuropathy (DPN) "
            "by the end of 2026 and to share results in mid-2027.")

    def ms(self, **kw):
        m = {"asset": "suzetrigine", "indication": "diabetic peripheral neuropathy", "milestone": "readout", "when": "mid-2027",
             "region": "", "trial": "", "quote": self.TEXT}
        m.update(kw)
        return m

    def test_verify(self):
        cn = X._n(self.TEXT)
        self.assertEqual(X.verify(self.ms(), cn, "milestones"), (True, ""))
        self.assertEqual(X.verify(self.ms(when="H1 2027"), cn, "milestones")[1], "时间说法不在引用里")
        self.assertEqual(X.verify(self.ms(when="mid-year"), cn, "milestones")[1], "时间说法不在引用里")
        self.assertEqual(X.verify(self.ms(asset="VX-993"), cn, "milestones")[1], "药名不在引用和前文里")

    def test_run_gpt(self):
        fake = FakeGPT([{"milestones": [self.ms(), self.ms(), self.ms(when="2028")]}])
        got, dropped = X.run_gpt(fake, [self.TEXT], "vertex", "8-K", kind="milestones")
        self.assertEqual([g["when"] for g in got], ["mid-2027"])
        self.assertEqual(dropped, {"时间说法不在引用里": 1})


class Record(unittest.TestCase):
    """整理 → 写成原始记录（只增不改）；内容没变就跳过；没有导入这一步（归并由金字塔的 pipeline-build 做）。"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plc_")
        self.old = (R.OUT, R.STATE)
        R.OUT, R.STATE = os.path.join(self.tmp, "out"), os.path.join(self.tmp, "state")

    def tearDown(self):
        R.OUT, R.STATE = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_process_doc_writes_record_and_skips_unchanged(self):
        doc = {"url": "https://www.sec.gov/x/lly-10k.htm", "date": "2026-02-12", "title": "10-K", "format": "html", "kind": "sec",
               "fetch": lambda: LILLY_10K.encode()}
        rows = [row("Orforglipron", "Obesity(1)", "Submitted", "Orforglipron | | Obesity(1) | Submitted", region="U.S."),
                row("Lepodisiran", "Atherosclerotic cardiovascular disease", "Phase 3", "Lepodisiran | | Atherosclerotic cardiovascular disease | Phase 3")]
        src = {"series": "lilly:10k", "type": "sec", "cik": 59478, "forms": ["10-K"]}
        ctx = {"gpt": FakeGPT([{"rows": rows}]), "force": False, "now": "2026-12-07T00:00:00Z", "workers": 1}
        st = {}
        msg = R.process_doc("lilly", src, doc, ctx, st)
        self.assertIn("通过核对 2 行", msg)
        rec = json.load(open(os.path.join(R.OUT, "lilly", "10k_2026-02-12.json"), encoding="utf-8"))
        self.assertEqual((rec["v"], rec["kind"], rec["series"]), (2, "snapshot", "lilly:10k"))
        r0 = rec["rows"][0]
        self.assertEqual((r0["indication"], r0["phase"], r0["phase_raw"], r0["region"]), ("Obesity", "Filed", "Submitted", "U.S."))
        self.assertEqual(st["2026-02-12"]["rows"], 2)
        self.assertIsNone(R.process_doc("lilly", src, doc, dict(ctx, gpt=FakeGPT([])), st))      # 没变：跳过，不调 GPT
        self.assertEqual(st["2026-02-12"]["v"], X.RULES_VERSION)

    def test_update_and_events_kinds(self):
        doc = {"url": "u", "date": "2026-10-29", "title": "8-K", "format": "html", "kind": "sec",
               "fetch": lambda: b"<p>Revenue rose.</p><p>Jaypirca approved in the U.S. for previously untreated CLL.</p><p>Olumiant submitted in Japan.</p>"}
        ev = {"asset": "Jaypirca", "indication": "previously untreated CLL", "event": "approval", "region": "US", "phase": "", "trial": "",
              "note": "美国获批一线 CLL", "quote": "Jaypirca approved in the U.S. for previously untreated CLL"}
        ctx = {"gpt": FakeGPT([{"events": [ev]}]), "force": False, "now": "n", "workers": 1}
        R.process_doc("lilly", {"series": "lilly:8k", "type": "sec-events", "cik": 1}, doc, ctx, {})
        rec = json.load(open(os.path.join(R.OUT, "lilly", "8k_2026-10-29.json"), encoding="utf-8"))
        self.assertEqual(rec["kind"], "events")
        self.assertEqual((rec["rows"][0]["event"], rec["rows"][0]["note"]), ("approval", "美国获批一线 CLL"))
        rows = R.obs_rows([row("x", "y", "LCM", "q"), row("camizestrant SERENA-6", "breast cancer", "Projects in Phase III unless otherwise noted.", "q")], "rows")
        self.assertEqual([(r["asset"], r["phase"], r.get("trial")) for r in rows], [("camizestrant", "Phase III", "SERENA-6")])


class Replies(unittest.TestCase):
    """核对清单 issue 里的回复 → 裁定。"""
    def test_decide(self):
        from agent.pipelines import review_issue as RI
        dup = {"type": "dup-indication?", "pair": {"asset": "Tirzepatide", "a": "CV outcomes in T2D", "b": "reduce CV risk in T2D"}}
        self.assertEqual(RI.decide(dup, "合并"), ("ruling", {"type": "same-indication", "asset": "Tirzepatide", "a": "CV outcomes in T2D", "b": "reduce CV risk in T2D"}))
        self.assertEqual(RI.decide(dup, "不是，人群不同")[1]["type"], "different-indication")
        ren = {"type": "same-asset?", "pair": {"a": "LY3437943", "b": "retatrutide"}}
        self.assertEqual(RI.decide(ren, "是同一个")[1]["type"], "same-asset")
        self.assertEqual(RI.decide({"type": "alias-conflict", "pair": {"a": "x", "b": "y"}}, "分开")[1]["type"], "different-asset")
        self.assertEqual(RI.decide({"type": "unlisted", "pair": {"asset": "LY1", "a": "Gout"}}, "终止")[0], "stop")
        self.assertIsNone(RI.decide({"type": "regression"}, "看一下")[0])
        self.assertEqual(RI.LINE.search("a1b2c3d4 合并").groups(), ("a1b2c3d4", "合并"))


class Clean(unittest.TestCase):
    def test_canon_phase(self):
        self.assertEqual(X.canon_phase("(PP) Phase II LCM"), "Phase II")
        self.assertEqual(X.canon_phase("Projects in Phase III unless otherwise noted."), "Phase III")
        self.assertEqual(X.canon_phase("Phase III/Pivotal Phase II/Registration (listed until launched)"), "Phase III")
        self.assertEqual(X.canon_phase("Phase 1b/2"), "Phase 1b/2")
        self.assertEqual(X.canon_phase("Pre-registration"), "Filed")
        self.assertEqual(X.canon_phase("Approved in the EU"), "Approved")
        self.assertEqual(X.canon_phase("Ⅲ期"), "Ⅲ期")
        self.assertEqual(X.canon_phase("Ph2"), "Phase 2")
        self.assertEqual(X.canon_phase("LCM"), "")

    def test_clean_names(self):
        self.assertEqual(X.clean_indication("Obesity(1)"), "Obesity")
        self.assertEqual(X.clean_indication("CRSwNP*"), "CRSwNP")
        self.assertEqual(X.clean_indication("Type 2 diabetes"), "Type 2 diabetes")
        self.assertEqual(X.clean_indication("COVID-19"), "COVID-19")
        self.assertEqual(X.clean_asset("Lebrikizumab(2)", ""), ("Lebrikizumab", ""))
        self.assertEqual(X.clean_asset("AJ1-11095, oral, Type II JAK2 inhibitor", ""), ("AJ1-11095", "oral, Type II JAK2 inhibitor"))
        self.assertEqual(X.clean_asset("Imfinzi + Imjudo", ""), ("Imfinzi + Imjudo", ""))
        self.assertEqual(X.clean_asset("Tirzepatide (Mounjaro, Zepbound)", ""), ("Tirzepatide (Mounjaro, Zepbound)", ""))

    def test_strip_trial(self):
        st = X.strip_trial
        self.assertEqual(st("camizestrant CAMBRIA-1"), ("camizestrant", "CAMBRIA-1"))
        self.assertEqual(st("volrustomig eVOLVE-RCC02"), ("volrustomig", "eVOLVE-RCC02"))
        self.assertEqual(st("ALXN1920 AUTUMN"), ("ALXN1920", "AUTUMN"))
        self.assertEqual(st("ALXN2350 DCMRestore"), ("ALXN2350", "DCMRestore"))
        self.assertEqual(st("baxdrostat BaxHTN Bax24"), ("baxdrostat", "BaxHTN Bax24"))
        self.assertEqual(st("saruparib + NHA"), ("saruparib + NHA", ""))
        self.assertEqual(st("Imfinzi + IPH5201"), ("Imfinzi + IPH5201", ""))
        self.assertEqual(st("ifinatamab deruxtecan MK-2400"), ("ifinatamab deruxtecan MK-2400", ""))
        self.assertEqual(st("Imfinzi + CTx"), ("Imfinzi + CTx", ""))
        self.assertEqual(st("Datroway TROPION-Lung10", "TROPION-Lung10"), ("Datroway", "TROPION-Lung10"))
        self.assertEqual(st("Enhertu"), ("Enhertu", ""))


if __name__ == "__main__":
    unittest.main()
