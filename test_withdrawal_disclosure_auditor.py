"""Tests for withdrawal_disclosure_auditor: doctests, grade bands, horizon penalty, invariants, CLI roundtrip."""

import doctest
import json
import subprocess
import sys
import unittest
from decimal import Decimal, ROUND_HALF_UP

import withdrawal_disclosure_auditor as wda
from withdrawal_disclosure_auditor import (
    WithdrawalProfile,
    FACTOR_WEIGHTS,
    HORIZON_PENALTY,
    STANDARD_HORIZON_YEARS,
    audit_strategy,
    render_markdown,
)


def _p(rate="4.0", horizon=30, rule=False, success=False, sequence=False,
       inflation=False, fees=False):
    return WithdrawalProfile(
        withdrawal_rate_pct=Decimal(rate),
        horizon_years=horizon,
        rule_disclosed=rule,
        success_rate_disclosed=success,
        sequence_guard_disclosed=sequence,
        inflation_disclosed=inflation,
        fees_disclosed=fees,
    )


class TestDoctests(unittest.TestCase):
    def test_doctests(self):
        r = doctest.testmod(wda)
        assert r.failed == 0, r
        assert r.attempted >= 5, r


class TestWeights(unittest.TestCase):
    def test_weight_sum_is_one(self):
        self.assertEqual(sum(FACTOR_WEIGHTS.values(), Decimal("0")), Decimal("1.00"))

    def test_no_disclosure_scores_zero(self):
        self.assertEqual(audit_strategy(_p())["confidence"], Decimal("0.00"))

    def test_full_disclosure_scores_one(self):
        p = _p(rule=True, success=True, sequence=True, inflation=True, fees=True)
        self.assertEqual(audit_strategy(p)["confidence"], Decimal("1.00"))

    def test_each_factor_contributes_its_weight(self):
        self.assertEqual(audit_strategy(_p(rule=True))["confidence"], FACTOR_WEIGHTS["rule"])
        self.assertEqual(audit_strategy(_p(fees=True))["confidence"], FACTOR_WEIGHTS["fees_taxes"])


class TestGrades(unittest.TestCase):
    def test_grade_a_band(self):
        r = audit_strategy(_p(rule=True, success=True, sequence=True, inflation=True))
        self.assertEqual(r["confidence"], Decimal("0.85"))
        self.assertEqual(r["grade"], "A")

    def test_grade_b_band(self):
        r = audit_strategy(_p(rule=True, success=True, inflation=True))
        self.assertEqual(r["confidence"], Decimal("0.65"))
        self.assertEqual(r["grade"], "B")

    def test_grade_c_band_below_b(self):
        r = audit_strategy(_p(rule=True, success=True))
        self.assertEqual(r["confidence"], Decimal("0.50"))
        self.assertEqual(r["grade"], "C")

    def test_grade_c_band(self):
        r = audit_strategy(_p(sequence=True, inflation=True))
        self.assertEqual(r["confidence"], Decimal("0.35"))
        self.assertEqual(r["grade"], "C")

    def test_grade_d_band(self):
        r = audit_strategy(_p(fees=True))
        self.assertEqual(r["confidence"], Decimal("0.15"))
        self.assertEqual(r["grade"], "D")


class TestHorizonPenalty(unittest.TestCase):
    def test_standard_horizon_no_penalty(self):
        r = audit_strategy(_p(rule=True, horizon=STANDARD_HORIZON_YEARS))
        self.assertFalse(r["horizon_penalty_applied"])

    def test_short_horizon_discounts_eighty_five_percent(self):
        r = audit_strategy(_p(rule=True, success=True, horizon=15))
        self.assertTrue(r["horizon_penalty_applied"])
        self.assertEqual(r["confidence"], (Decimal("0.50") * HORIZON_PENALTY).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))

    def test_penalty_never_raises_score(self):
        r = audit_strategy(_p(rule=True, success=True, sequence=True, inflation=True,
                              fees=True, horizon=10))
        self.assertEqual(r["confidence"], (Decimal("1.00") * HORIZON_PENALTY).quantize(Decimal("0.01")))


class TestRoundtrip(unittest.TestCase):
    def test_markdown_contains_headline_numbers(self):
        p = _p(rule=True, success=True)
        r = audit_strategy(p)
        md = render_markdown(r, p)
        self.assertIn(str(r["confidence"]), md)
        self.assertIn(r["grade"], md)

    def test_markdown_lists_missing_factors(self):
        p = _p(inflation=True)
        md = render_markdown(audit_strategy(p), p)
        self.assertIn("missing", md)

    def test_cli_json_roundtrip(self):
        out = subprocess.run(
            [sys.executable, "withdrawal_disclosure_auditor.py",
             "--rate", "3.5", "--horizon", "25",
             "--rule-disclosed", "--success-disclosed", "--sequence-disclosed"],
            capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(out.returncode, 0, out.stderr)
        payload = json.loads(out.stdout)
        expected = (Decimal("0.70") * HORIZON_PENALTY).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        self.assertEqual(Decimal(payload["report"]["confidence"]), expected)
        self.assertEqual(payload["report"]["grade"], "B")


if __name__ == "__main__":
    unittest.main(verbosity=2)
