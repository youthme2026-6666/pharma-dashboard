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


class Import(unittest.TestCase):
    """抽取 → 写 research 文件 → pyr.py 整期导入；第二期行数骤减时只合并不移出。"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="plc_")
        self.pyr = os.path.join(self.tmp, "disease_pyramid")
        shutil.copytree(R.PYR, self.pyr, ignore=shutil.ignore_patterns("dist", "releases", "__pycache__", "*.zip", "shots", "reports"))
        self.old = (R.PYR, R.OUT, R.discover, R.MIN_ROWS)
        R.PYR, R.OUT = self.pyr, os.path.join(self.pyr, "research", "pipeline")
        R.MIN_ROWS = 2                     # 测试文件小：2 行就算够
        for f in ("pipeline.json", "pipechanges.json"):   # 只测导入逻辑：副本里先清空已有的管线数据
            with open(os.path.join(self.pyr, "data", f), "w", encoding="utf-8") as fh:
                fh.write("[]\n")

    def tearDown(self):
        R.PYR, R.OUT, R.discover, R.MIN_ROWS = self.old
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _ctx(self, answers, state):
        return {"sec": None, "web": None, "gpt": FakeGPT(answers), "state": state, "today": "2026-12-07", "force": False, "dry": False, "warn": []}

    def test_process_snapshot_then_shrink_guard(self):
        doc = {"url": "https://www.sec.gov/x/lly-10k.htm", "date": "2026-02-12", "title": "10-K", "format": "html", "kind": "sec", "raw": LILLY_10K.encode()}
        R.discover = lambda src, sec, web, today: dict(doc)
        rows = [row("Tirzepatide (Mounjaro, Zepbound)", "Heart failure with preserved ejection fraction", "Approved",
                    "Tirzepatide (Mounjaro, Zepbound) | | Heart failure with preserved ejection fraction | Approved"),
                row("Tirzepatide", "Type 1 diabetes", "Phase 3", "Type 1 diabetes | Phase 3 | Phase 3 trials were initiated."),
                row("Orforglipron", "Obesity", "Submitted", "Orforglipron | | Obesity(1) | Submitted"),
                row("Lepodisiran", "Atherosclerotic cardiovascular disease", "Phase 3", "Lepodisiran | | Atherosclerotic cardiovascular disease | Phase 3")]
        state = {}
        src = {"series": "lilly:sec", "type": "sec", "cik": 59478, "forms": ["10-K"]}
        out = R.process("lilly", src, self._ctx([{"rows": rows}], state))
        self.assertIn("通过核对 4 行", out)
        self.assertIn("新增 4", out)
        self.assertEqual(state["lilly:sec"]["rows"], 4)
        saved = json.load(open(os.path.join(R.OUT, "lilly", "sec_2026-02-12.json"), encoding="utf-8"))
        self.assertEqual(saved["rows"][2]["quote"], "Orforglipron | | Obesity(1) | Submitted")
        # 同样的内容再跑：跳过
        self.assertIn("没变", R.process("lilly", src, self._ctx([], state)))
        # 下一期只读出 1 行：不按整期导入，什么也不移出
        doc.update(date="2026-05-01", raw=LILLY_10K.replace("Revenue", "Revenue (Q1)").encode())
        ctx = self._ctx([{"rows": rows[2:3]}], state)
        out = R.process("lilly", src, ctx)
        self.assertIn("行数太少", out)
        ctx = self._ctx([{"rows": rows[1:3]}], state)
        doc.update(date="2026-08-01", raw=LILLY_10K.replace("Revenue", "Revenue (Q2)").encode())
        out = R.process("lilly", src, ctx)
        self.assertTrue(any("只合并，不移出" in w for w in ctx["warn"]), out)
        pipe = json.load(open(os.path.join(self.pyr, "data", "pipeline.json"), encoding="utf-8"))
        mine = [p for p in pipe if p["co"] == "lilly" and p["src"]["url"] == doc["url"]]
        self.assertEqual(sum(1 for p in mine if p.get("status") != "removed"), 4)
        self.assertTrue(all(p["conf"] == "A" and p["src"]["kind"] == "sec" and p["scope"] == "lilly:sec" for p in mine))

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

    def test_collapse_regions(self):
        rows = [dict(asset="Orforglipron", indication="Obesity", phase="Filed", region="U.S.", note=""),
                dict(asset="Orforglipron", indication="obesity", phase="Approved", region="Japan", note=""),
                dict(asset="Orforglipron", indication="Type 2 diabetes", phase="Phase 3", region="", note="试验：ACHIEVE-1")]
        out = R.collapse(rows)
        self.assertEqual([(r["indication"], r["phase"]) for r in out], [("Obesity", "Approved"), ("Type 2 diabetes", "Phase 3")])
        self.assertEqual(out[0]["note"], "地区：Japan；地区：U.S.")
        self.assertNotIn("region", out[0])
        self.assertEqual(R._ph_rank("Ⅲ期"), 3)
        self.assertEqual(R._ph_rank("Phase 1b/2"), 1)

    def test_rows_keep_original_phase_and_trial(self):
        doc = {"url": "u", "title": "t", "kind": "sec"}
        rows = R.pyr_rows("az", [row("camizestrant", "1L HR+ HER2- ESR1m advanced breast cancer", "Projects in Phase III unless otherwise noted.",
                                     "q", trial="SERENA-6"), row("x", "y", "LCM", "q")], doc, "rows")
        self.assertEqual(len(rows), 1)                    # 取不出阶段的行不导入
        self.assertEqual(rows[0]["phase"], "Phase III")
        self.assertEqual(rows[0]["note"], "试验：SERENA-6；原文阶段：Projects in Phase III unless otherwise noted.")


if __name__ == "__main__":
    unittest.main()
