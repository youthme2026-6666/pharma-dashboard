"""与公司披露和已入库的年报交叉核对，测试不访问网络。"""
import csv
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path

from agent.core.segment_names import public_en
from agent.supplement.products import quarterly_products, quarterly_regions, quarterly_totals

_DATA = Path(__file__).resolve().parents[2] / "data"


def _rows(cid):
    return {(r["fiscal_year"] + r["fiscal_period"], r["member"]): r for r in quarterly_products(cid)}


def _annual(cid):
    with (_DATA / cid / "segments.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = {}
    for r in rows:
        if r["axis"] == "product" and r["fiscal_period"] == "FY" and r["member"] != "OtherRevenue":
            member = public_en(r) if r["name_en"] == r["member"] else r["member"]
            result[r["fiscal_year"], member] = Decimal(r["value"])
    return result


class TestSupplementProducts(unittest.TestCase):
    def test_annual_reconciliation(self):
        # 其他收入与产品销售分开。季度产品总和须与年报全部销售行之和一致。
        for cid, start, end in (("azn", 2021, 2025), ("nvs", 2023, 2025),
                                ("bntx", 2022, 2025), ("arwr", 2024, 2026)):
            with self.subTest(cid=cid):
                rows = _rows(cid)
                self.assertEqual(len(rows), len(quarterly_products(cid)))
                annual = _annual(cid)
                for year in map(str, range(start, end + 1)):
                    sums = Counter()
                    for (period, key), row in rows.items():
                        if period.startswith(year):
                            sums[key] += Decimal(row["value"])
                    expected = {k: v for (y, k), v in annual.items() if y == year}
                    self.assertTrue(expected)
                    self.assertEqual(sum(sums.values()), sum(expected.values()), (cid, year))
                    for k, v in expected.items():
                        if cid == "nvs" and k in ("ContractManufacturing", "OtherProducts"):
                            # 2023 重述与年报在这两类之间另有 3 百万美元的重分类，且原表单列更多品牌。
                            continue
                        # 四个单季与年报各次舍入成整数，合计与全年最多相差两个整单位。
                        tolerance = {"azn": 2, "nvs": 0, "bntx": Decimal("0.2"), "arwr": Decimal("0.002")}[cid]
                        self.assertLessEqual(abs(sums[k] - v), tolerance, (cid, year, k))

    def test_azn_sales_only_and_regional_column_order(self):
        rows, areas = _rows("azn"), quarterly_regions("azn")
        self.assertEqual(sum("2021Q1" <= p <= "2026Q3" for p in quarterly_totals("azn")), 23)
        self.assertEqual(sum("2021Q1" <= p <= "2026Q3" for p, _ in rows), 902)
        self.assertEqual(set(rows), set(areas))
        # 早期表先列新兴市场，2023 年起美国在前。
        self.assertEqual(areas["2021Q1", "Tagrisso"], (415, 734))
        self.assertEqual(areas["2026Q3", "Tagrisso"], (888, 1199))
        self.assertTrue(rows["2026Q3", "Tagrisso"]["source"].endswith("#page=37"))
        self.assertEqual(quarterly_totals("azn")["2025Q4"], 15503)
        self.assertEqual(rows["2025Q4", "Enhertu"]["value"], "292")
        self.assertEqual(areas["2025Q4", "Enhertu"], (0, 292))
        self.assertEqual(rows["2023Q4", "Vaxzevria"]["value"], "-17")
        self.assertNotIn(("2026Q3", "Nexium"), rows)

    def test_normalization_preserves_original(self):
        r = {"axis": "product", "member": "Orphatys", "name_en": "Orphatys",
             "source": "SEC 20-F 0001104659-24-025553"}
        self.assertEqual(public_en(r), "Orpathys")
        self.assertEqual(r["member"], "Orphatys")
        self.assertEqual(public_en(dict(r, source="other")), "Orphatys")
        self.assertEqual(quarterly_products("unknown"), [])

    def test_nvs_reclassification_and_contract_revenue(self):
        rows, areas = _rows("nvs"), quarterly_regions("nvs")
        self.assertEqual(sum("2023Q1" <= p <= "2026Q3" for p in quarterly_totals("nvs")), 15)
        self.assertEqual(sum("2023Q1" <= p <= "2026Q3" for p, _ in areas), 300)
        self.assertEqual(areas["2023Q1", "GleevecGlivec"], (38, 109))
        self.assertEqual(rows["2023Q1", "OtherProducts"]["basis"], "derived")
        self.assertEqual(quarterly_totals("nvs")["2023Q1"], 11047)
        self.assertEqual(areas["2026Q2", "Entresto"], (-2, 1183))
        self.assertNotIn(("2026Q3", "ContractManufacturing"), areas)
        self.assertEqual(quarterly_totals("nvs")["2026Q3"], 14522 + 507)

    def test_bntx_total_revenue_and_no_implicit_zero(self):
        rows, totals = _rows("bntx"), quarterly_totals("bntx")
        self.assertEqual([totals[f"2022Q{i}"] for i in range(1, 5)], [6374.6, 3196.5, 3461.2, 4278.3])
        self.assertEqual(rows["2022Q1", "OtherSales"]["value"], "21.4")
        self.assertEqual(rows["2022Q1", "OtherSales"]["basis"], "derived")
        self.assertEqual(rows["2025Q4", "COVID19VaccineRevenues"]["value"], "855.7")
        self.assertEqual(rows["2025Q4", "COVID19VaccineRevenues"]["currency"], "EUR")
        self.assertNotIn(("2026Q1", "RevenuesFromOutLicensing"), rows)
        self.assertEqual(rows["2026Q3", "RevenuesFromOutLicensing"]["value"], "683.0")
        self.assertEqual(quarterly_regions("bntx"), {})

    def test_arrowhead_fiscal_calendar_and_derived_revenue(self):
        rows = _rows("arwr")
        self.assertEqual(rows["2026Q1", "Product"]["period_end"], "2025-12-31")
        self.assertEqual(rows["2026Q4", "Product"]["period_end"], "2026-09-30")
        self.assertEqual(rows["2026Q4", "Product"]["basis"], "derived")
        self.assertEqual(rows["2026Q4", "Product"]["value"], "3.102")
        self.assertEqual(rows["2026Q3", "CollaborationAndLicenseAgreements"]["value"], "72.868")
        self.assertEqual(quarterly_totals("arwr")["2026Q3"], 75.253)
        self.assertEqual(quarterly_regions("arwr"), {})
