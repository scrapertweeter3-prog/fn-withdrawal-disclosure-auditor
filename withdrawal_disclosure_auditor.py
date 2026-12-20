"""withdrawal_disclosure_auditor: grade how well a withdrawal strategy discloses its failure modes.

A retirement withdrawal strategy fails readers when its weak points are hidden:
a fixed rate quoted without a success rate, a backtest horizon too short to
show sequence risk, an unstated inflation assumption, fee and tax drag left out
of the math. The auditor turns a strategy description into one confidence
grade a reader can re-derive: each disclosed failure mode earns its factor
weight, a planning horizon shorter than 30 years discounts the score, and
every weight and penalty is a stated assumption in the source.

>>> p = WithdrawalProfile(withdrawal_rate_pct=Decimal("4.0"), horizon_years=30,
...     rule_disclosed=True, success_rate_disclosed=True, sequence_guard_disclosed=True,
...     inflation_disclosed=False, fees_disclosed=False)
>>> r = audit_strategy(p)
>>> str(r["confidence"])
'0.70'
>>> r["grade"]
'B'

Full disclosure of all five failure modes earns the full score:

>>> p2 = WithdrawalProfile(withdrawal_rate_pct=Decimal("3.5"), horizon_years=35,
...     rule_disclosed=True, success_rate_disclosed=True, sequence_guard_disclosed=True,
...     inflation_disclosed=True, fees_disclosed=True)
>>> str(audit_strategy(p2)["confidence"])
'1.00'

A short backtest horizon hides sequence risk, so the score is discounted by a
stated 0.85 factor (rule and success rate disclosed, horizon 15 years):

>>> p3 = WithdrawalProfile(withdrawal_rate_pct=Decimal("4.0"), horizon_years=15,
...     rule_disclosed=True, success_rate_disclosed=True, sequence_guard_disclosed=False,
...     inflation_disclosed=False, fees_disclosed=False)
>>> r3 = audit_strategy(p3)
>>> str(r3["confidence"])
'0.43'
>>> r3["grade"]
'C'
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass, asdict
from decimal import Decimal, ROUND_HALF_UP

FACTOR_WEIGHTS = {
    "rule": Decimal("0.25"),
    "success_rate": Decimal("0.25"),
    "sequence_guard": Decimal("0.20"),
    "inflation": Decimal("0.15"),
    "fees_taxes": Decimal("0.15"),
}

STANDARD_HORIZON_YEARS = 30
HORIZON_PENALTY = Decimal("0.85")
TWOPLACES = Decimal("0.01")

FACTOR_LABELS = {
    "rule": "withdrawal rule stated (fixed vs dynamic)",
    "success_rate": "success/failure rate disclosed",
    "sequence_guard": "sequence-of-returns handling disclosed",
    "inflation": "inflation assumption stated",
    "fees_taxes": "fee and tax drag disclosed",
}


@dataclass
class WithdrawalProfile:
    withdrawal_rate_pct: Decimal
    horizon_years: int
    rule_disclosed: bool
    success_rate_disclosed: bool
    sequence_guard_disclosed: bool
    inflation_disclosed: bool
    fees_disclosed: bool


def _d(v) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(str(v))


def _q(x: Decimal) -> Decimal:
    return x.quantize(TWOPLACES, rounding=ROUND_HALF_UP)


def audit_strategy(profile: WithdrawalProfile) -> dict:
    """Return the disclosure report for one withdrawal-strategy description.

    Confidence = the weighted share of failure modes the strategy discloses,
    times 0.85 when the planning horizon is shorter than 30 years (a short
    backtest window under-samples sequence risk; the penalty is a modeling
    assumption, disclosed here). Grades: A >= 0.85, B >= 0.60, C >= 0.35,
    else D. The weights score disclosure quality, not the strategy's merits.
    """
    disclosed = {
        "rule": profile.rule_disclosed,
        "success_rate": profile.success_rate_disclosed,
        "sequence_guard": profile.sequence_guard_disclosed,
        "inflation": profile.inflation_disclosed,
        "fees_taxes": profile.fees_disclosed,
    }
    raw = sum((FACTOR_WEIGHTS[k] for k, on in disclosed.items() if on), Decimal("0"))
    horizon_short = profile.horizon_years < STANDARD_HORIZON_YEARS
    confidence = _q(raw * (HORIZON_PENALTY if horizon_short else Decimal("1")))
    if confidence >= Decimal("0.85"):
        grade = "A"
    elif confidence >= Decimal("0.60"):
        grade = "B"
    elif confidence >= Decimal("0.35"):
        grade = "C"
    else:
        grade = "D"
    return {
        "factors": {k: {"disclosed": on, "weight": FACTOR_WEIGHTS[k]} for k, on in disclosed.items()},
        "raw_weight_disclosed": _q(raw),
        "horizon_years": profile.horizon_years,
        "horizon_penalty_applied": horizon_short,
        "confidence": confidence,
        "grade": grade,
    }


def render_markdown(report: dict, profile: WithdrawalProfile) -> str:
    lines = [
        "# Withdrawal Strategy Disclosure Report",
        "",
        f"- Withdrawal rate: {_d(profile.withdrawal_rate_pct)}%",
        f"- Planning horizon: {report['horizon_years']} years",
        f"- Confidence: {report['confidence']} (grade {report['grade']})",
        "",
    ]
    for key, fac in report["factors"].items():
        mark = "disclosed" if fac["disclosed"] else "missing"
        lines.append(f"- {FACTOR_LABELS[key]}: {mark} (weight {fac['weight']})")
    if report["horizon_penalty_applied"]:
        lines.append("")
        lines.append(
            f"Horizon under {STANDARD_HORIZON_YEARS} years: confidence discounted "
            f"x{HORIZON_PENALTY} because short backtests under-sample sequence risk."
        )
    lines.append("")
    lines.append("Weights score disclosure quality, not the strategy's merits;")
    lines.append("every assumption is stated in the source.")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Audit a withdrawal strategy's disclosures.")
    ap.add_argument("--rate", type=str, required=True, help="withdrawal rate, percent")
    ap.add_argument("--horizon", type=int, required=True, help="planning horizon, years")
    ap.add_argument("--rule-disclosed", action="store_true")
    ap.add_argument("--success-disclosed", action="store_true")
    ap.add_argument("--sequence-disclosed", action="store_true")
    ap.add_argument("--inflation-disclosed", action="store_true")
    ap.add_argument("--fees-disclosed", action="store_true")
    args = ap.parse_args(argv)

    profile = WithdrawalProfile(
        withdrawal_rate_pct=Decimal(args.rate),
        horizon_years=args.horizon,
        rule_disclosed=args.rule_disclosed,
        success_rate_disclosed=args.success_disclosed,
        sequence_guard_disclosed=args.sequence_disclosed,
        inflation_disclosed=args.inflation_disclosed,
        fees_disclosed=args.fees_disclosed,
    )
    report = audit_strategy(profile)
    payload = {
        "profile": {k: (str(v) if isinstance(v, Decimal) else v) for k, v in asdict(profile).items()},
        "report": {
            "raw_weight_disclosed": str(report["raw_weight_disclosed"]),
            "horizon_years": report["horizon_years"],
            "horizon_penalty_applied": report["horizon_penalty_applied"],
            "confidence": str(report["confidence"]),
            "grade": report["grade"],
            "factors": {k: {"disclosed": f["disclosed"], "weight": str(f["weight"])}
                        for k, f in report["factors"].items()},
        },
    }
    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
