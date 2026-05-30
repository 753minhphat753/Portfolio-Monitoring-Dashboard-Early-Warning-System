"""
Test suite cho Early Warning Alert System.
Chạy: python test_early_warning.py
"""

import pandas as pd
import numpy as np
from early_warning_alert import AlertConfig, AlertEngine, DataLoader, AlertNotifier, run_monthly_check
import logging
import sys

logging.disable(logging.CRITICAL)  # suppress logs trong test


def make_df(npl_rates: list, start="2017-01-01") -> pd.DataFrame:
    dates = pd.date_range(start, periods=len(npl_rates), freq="MS")
    return pd.DataFrame({
        "cohort_month": dates,
        "total_loans": [10000] * len(npl_rates),
        "npl_count":   [int(r / 100 * 10000) for r in npl_rates],
        "npl_rate":    npl_rates,
    })

PASS = "✅ PASS"
FAIL = "❌ FAIL"
results_summary = []

def test(name, condition):
    status = PASS if condition else FAIL
    results_summary.append((name, condition))
    print(f"  {status}  {name}")

print("\n" + "═" * 55)
print("  EARLY WARNING ALERT SYSTEM — TEST SUITE")
print("═" * 55)

config = AlertConfig(npl_abs_threshold=7.0, npl_yoy_threshold=2.0, npl_ma3_sigma=1.5)
logger = logging.getLogger("test")
engine = AlertEngine(config, logger)

# ── Test 1: Absolute threshold TRIGGERED ─────────────
print("\n[1] Absolute Threshold — Trigger")
df = make_df([5.0] * 14 + [8.5])
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_abs = next(r for r in results if r.rule == "absolute_threshold")
test("triggered=True when NPL 8.5% >= threshold 7%", r_abs.triggered)
test("severity is WARNING or CRITICAL", r_abs.severity in ("WARNING", "CRITICAL"))

# ── Test 2: Absolute threshold CLEAR ─────────────────
print("\n[2] Absolute Threshold — Clear")
df = make_df([5.0] * 14 + [6.0])
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_abs = next(r for r in results if r.rule == "absolute_threshold")
test("triggered=False when NPL 6.0% < threshold 7%", not r_abs.triggered)
test("severity is INFO", r_abs.severity == "INFO")

# ── Test 3: YoY change TRIGGERED ─────────────────────
print("\n[3] YoY Change — Trigger")
# Tháng 13: 2018-01 (cùng kỳ 2017-01 = 5%), tháng 14 NPL = 8%
npl = [5.0] * 12 + [8.0, 8.5, 10.0]
df = make_df(npl, start="2017-01-01")
ts = df["cohort_month"].iloc[-1]   # 2019-03
results = engine.run_all(df, ts)
r_yoy = next(r for r in results if r.rule == "yoy_change")
test("triggered=True when YoY delta >= 2pp", r_yoy.triggered)
test("reference_value is the YoY comparison NPL", r_yoy.reference_value is not None)

# ── Test 4: YoY — no prior year data → SKIP ──────────
print("\n[4] YoY Change — Skip (not enough history)")
df = make_df([5.0, 6.0, 7.5])   # chỉ 3 tháng, không đủ 1 năm
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_yoy = next(r for r in results if r.rule == "yoy_change")
test("triggered=False when no prior-year data", not r_yoy.triggered)
test("message mentions SKIPPED", "SKIPPED" in r_yoy.message)

# ── Test 5: MA3 deviation TRIGGERED ──────────────────
print("\n[5] MA3 Deviation — Trigger")
npl = [5.0, 5.1, 5.2, 12.0]   # spike mạnh tháng cuối
df = make_df(npl)
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_ma3 = next(r for r in results if r.rule == "ma3_deviation")
test("triggered=True on large MA3 deviation", r_ma3.triggered)
test("reference_value is MA3 mean", abs(r_ma3.reference_value - 5.1) < 0.2)

# ── Test 6: MA3 deviation CLEAR ──────────────────────
print("\n[6] MA3 Deviation — Clear")
npl = [5.0, 5.1, 5.2, 5.15]   # stable
df = make_df(npl)
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_ma3 = next(r for r in results if r.rule == "ma3_deviation")
test("triggered=False when NPL stable", not r_ma3.triggered)

# ── Test 7: MA3 skip on insufficient history ──────────
print("\n[7] MA3 Deviation — Skip (< 3 months history)")
df = make_df([5.0, 6.0])
ts = df["cohort_month"].iloc[-1]
results = engine.run_all(df, ts)
r_ma3 = next(r for r in results if r.rule == "ma3_deviation")
test("triggered=False when < 3 months history", not r_ma3.triggered)
test("message mentions SKIPPED", "SKIPPED" in r_ma3.message)

# ── Test 8: All-clear → no email ─────────────────────
print("\n[8] No alerts → no notification")
# Use mid-series month — không phải last month (last month có synthetic spike)
stable_npl = [5.0, 5.1, 5.0, 5.2, 5.1, 5.0, 5.15, 5.05,
              5.1, 5.0, 5.2, 5.1, 5.0, 5.05, 5.1, 5.2]  # 16 months, all ~5%
df8 = make_df(stable_npl, start="2016-01-01")
# Target = month 15 (index 14), which has prior year data and stable MA3
ts8 = df8["cohort_month"].iloc[14]
results8 = engine.run_all(df8, ts8)
any_triggered = any(r.triggered for r in results8)
test("no rules triggered for healthy portfolio", not any_triggered)

# ── Test 9: Custom thresholds ─────────────────────────
print("\n[9] Custom threshold (strict: 5%)")
strict_config = AlertConfig(npl_abs_threshold=5.0)
strict_engine = AlertEngine(strict_config, logger)
df = make_df([5.0] * 14 + [5.5])
ts = df["cohort_month"].iloc[-1]
results = strict_engine.run_all(df, ts)
r_abs = next(r for r in results if r.rule == "absolute_threshold")
test("triggered=True when NPL 5.5% > strict threshold 5%", r_abs.triggered)

# ── Test 10: run_monthly_check integration ────────────
print("\n[10] Integration — run_monthly_check (synthetic data)")
logging.disable(logging.NOTSET)   # re-enable để xem output
results = run_monthly_check(target_month="2018-12", config=AlertConfig())
logging.disable(logging.CRITICAL)
test("returns non-empty results list", len(results) > 0)
test("returns exactly 3 results (one per rule)", len(results) == 3)
test("all results have required fields", all(
    hasattr(r, "rule") and hasattr(r, "triggered") and hasattr(r, "message")
    for r in results
))

# ── Summary ───────────────────────────────────────────
print("\n" + "═" * 55)
passed = sum(1 for _, ok in results_summary if ok)
total = len(results_summary)
print(f"  RESULTS: {passed}/{total} tests passed")
if passed == total:
    print("  🎉 All tests passed!")
else:
    failed = [name for name, ok in results_summary if not ok]
    print(f"  Failed: {failed}")
print("═" * 55 + "\n")

if hasattr(__builtins__, '__IPYTHON__') or 'ipykernel' in sys.modules:
    # Đang chạy trong Jupyter — không gọi sys.exit()
    if passed < total:
        raise AssertionError(f"{total - passed} test(s) failed")
else:
    # Terminal / cron job — exit code chuẩn
    sys.exit(0 if passed == total else 1)