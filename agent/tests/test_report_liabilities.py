"""只使用同一来源、币种、报表日下可核对的短借、长借及应付账款。"""
import unittest

from agent.core.report_liabilities import components


class LiabilityTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(currency="CNY", unit="millions", source="report.pdf", period_end="2025-06-30",
                        total_assets="12", total_current_liabilities="4", total_liabilities="9", total_debt="4")
        self.lines = [
            ["Total assets", "", "12000", "11000"],
            ["Borrowings", "", "3000", "2000"],
            ["Lease liabilities", "", "2000", "2000"],
            ["Total non-current liabilities", "", "5000", "4000"],
            ["Trade payables", "", "3000", "1000"],
            ["Borrowings", "", "1000", "1000"],
            ["Total current liabilities", "", "4000", "2000"],
        ]
        self.mapping = dict(total_debt=[1, 5])
        self.rec = dict(url="report.pdf", status="ok", style="ifrs", fiscal_year=2025, period_end="2025-06-30",
                        unit=dict(scale=.001, currency="CNY"), statements=dict(balance=dict(lines=self.lines)),
                        mapping=dict(balance=self.mapping), values=dict(balance=dict(cur=self.row.copy(),
                        prior=dict(total_assets=11, total_current_liabilities=2, total_liabilities=6, total_debt=3))))

    def test_noncurrent_first_and_prior(self):
        self.assertEqual(components(self.rec, self.row),
                         dict(short_term_debt=1, long_term_debt=3, accounts_payable=3))
        row = dict(self.row, **self.rec["values"]["balance"]["prior"])
        row.update(source="report.pdf（上年末比较数）", period_end="2024-12-31")
        self.assertEqual(components(self.rec, row), dict(short_term_debt=1, long_term_debt=2, accounts_payable=1))
        self.assertEqual(components(self.rec, dict(row, source="report.pdf")), {})

    def test_cas_current_first(self):
        self.rec["style"] = "cas"
        self.lines[:] = [[label, "", str(value * 1000)] for label, value in (
            ("资产总计", 12), ("短期借款", 1), ("应付账款", 2), ("一年内到期的非流动负债", 1),
            ("流动负债合计", 4), ("长期借款", 2), ("应付债券", 1), ("租赁负债", 2), ("非流动负债合计", 5))]
        self.mapping["total_debt"] = [1, 5, 6]
        self.assertEqual(components(self.rec, self.row),
                         dict(short_term_debt=1, long_term_debt=3, accounts_payable=2))

    def test_no_ambiguous_or_mixed_labels(self):
        self.lines[4][0] = "Trade and other payables"
        self.assertNotIn("accounts_payable", components(self.rec, self.row))
        self.lines[5][0] = "Lease liabilities, loans and borrowings"
        self.assertEqual(components(self.rec, self.row), {})
        self.lines[5][0] = "Long-term borrowings"
        self.assertEqual(components(self.rec, self.row), {})
        self.lines[5][0] = "Borrowings"
        self.mapping["total_debt"] = [1, 5, 5]
        self.assertEqual(components(self.rec, self.row), {})

    def test_controls(self):
        for changes in (dict(source="wrong"), dict(period_end="2024-12-31"), dict(currency="USD"),
                        dict(total_assets=13), dict(total_current_liabilities=1), dict(total_liabilities=10)):
            self.assertEqual(components(self.rec, dict(self.row, **changes)), {})
        self.assertEqual(components(self.rec, dict(self.row, total_debt=5)), dict(accounts_payable=3))
        self.lines[3][2] = "4000"
        self.assertEqual(components(self.rec, self.row), {})
        self.lines[3][2] = "5000"
        self.lines.append(self.lines[3])
        self.assertEqual(components(self.rec, self.row), {})
