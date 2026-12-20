# withdrawal-disclosure-auditor

A single-file Python tool that grades how well a retirement withdrawal
strategy discloses its own failure modes. Given a withdrawal rate, a planning
horizon, and five yes/no disclosure flags, it returns one confidence score and
an A-D grade a reader can re-derive: fixed-vs-dynamic rule stated, success
rate published, sequence-of-returns handling explained, inflation assumption
named, fee and tax drag in the math.

The scoring is deliberately strict about disclosures. Each disclosed failure
mode earns its factor weight (0.25 rule, 0.25 success rate, 0.20 sequence
guard, 0.15 inflation, 0.15 fees and taxes), and a planning horizon shorter
than 30 years discounts the score by 0.85, because short backtests
under-sample sequence risk. Every weight and penalty is a stated assumption in
the source. The weights score disclosure quality, not the strategy's merits.

- Confidence = weighted share of the five failure modes disclosed
- Horizon under 30 years = confidence x 0.85 (stated penalty)
- Grades: A >= 0.85, B >= 0.60, C >= 0.35, else D
- Output: grade, per-factor breakdown, JSON via the CLI, Markdown report

## Usage

```
python3 withdrawal_disclosure_auditor.py --rate 3.5 --horizon 30 \
  --rule-disclosed --success-disclosed --sequence-disclosed
```

## Tests

```
python3 -m unittest
```

16 tests: doctests, weight-sum invariant, grade band edges, the horizon
penalty, Markdown roundtrip, and a CLI JSON roundtrip.

## Methodology notes

The expected-value, receipts-first approach behind this tool (grade the
disclosure, state the assumptions, show the arithmetic) is documented on
[firenomics.com](https://www.firenomics.com). The tool is standard-library-only
Python, MIT licensed, and maintained by Poket Dev. Source and issue tracker
are on GitHub.
