# 📊 Portfolio Monitoring Dashboard & Early Warning System

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python&logoColor=white)
![DuckDB](https://img.shields.io/badge/DuckDB-1.5.2-yellow?logo=duckdb&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![Tests](https://img.shields.io/badge/Tests-36%2F36%20passed-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green)

A production-style credit risk analytics system built on **2 million LendingClub loans (2007–2018)**. It transforms a raw static snapshot into actionable portfolio intelligence: a multi-view Power BI dashboard tracking NPL trends, vintage performance, and delinquency signals, paired with a Python early warning engine that fires configurable alerts when risk thresholds are breached. Built for analysts, risk managers, and anyone who needs to understand *why* a portfolio is deteriorating — not just that it is.

---

## 🖥️ Demo

### Power BI Dashboard

![Portfolio Monitoring Dashboard](Power%20BI/Whole%20Dashboard.png)

### Alert Engine Output (CLI)

```
[2015-12] CRITICAL  | Rule: absolute_threshold  | NPL Rate: 15.82% > 7.00%
[2015-12] WARNING   | Rule: yoy_change           | YoY Δ: +3.1pp > +2.0pp
[2015-12] INFO      | Rule: ma3_deviation        | Z-score: 1.21σ (below 1.5σ threshold)

Alerts written → reports/alert_results_201512.json
History updated → reports/alert_history.csv
```

---

## ⚡ Quick Start

```bash
# 1. Clone
git clone https://github.com/your-username/portfolio-monitoring-dashboard.git
cd portfolio-monitoring-dashboard

# 2. Create virtual environment
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Download dataset (see Dataset section below) and place at:
#    data/raw/loan.csv

# 5. Run EDA & build the DuckDB database
jupyter notebook notebooks/01_eda.ipynb

# 6. Run the early warning system for a specific month
python notebooks/early_warning_alert.py \
  --month 2015-12 \
  --threshold 7 \
  --db database/loan_analysis.duckdb
```

Results appear in `reports/`. Open `Power BI/Dashboard_LendingClub.pbix` in Power BI Desktop and refresh the data source.

---

## 📁 Project Structure

```
portfolio-monitoring/
│
├── data/
│   ├── raw/
│   │   ├── loan.csv                    # LendingClub raw data (~2M rows, 145 cols)
│   │   └── LCDataDictionary.xlsx       # Official column definitions
│   └── output/                         # Exported CSVs for Power BI / ad-hoc use
│       ├── monthly_performance.csv
│       ├── vintage_curve.csv
│       ├── roll_rate.csv
│       ├── risk_grade_analysis.csv
│       ├── segment_monitoring.csv
│       └── dim_calendar_cohort.csv
│
├── database/
│   └── loan_analysis.duckdb            # Analytical database (fact + views)
│
├── notebooks/
│   ├── 01_eda.ipynb                    # Exploratory analysis + DB build pipeline
│   ├── 02.2_earlyWarning.py            # Iterative alert development
│   ├── early_warning_alert.py          # Production alert system (OOP, CLI)
│   ├── schema_diagram.png              # Entity-relationship diagram
│   └── schema_fact_loans.txt           # Table schema reference
│
├── Power BI/
│   ├── Dashboard_LendingClub.pbix      # Main Power BI file
│   ├── Whole Dashboard.png             # Full dashboard screenshot
│   ├── NPL Rate Trend.png
│   ├── Vintage Curve by Cohort.png
│   ├── Early Warning_Delinquency and Roll Rate.png
│   ├── Balance by Grade line chart.png
│   ├── Metrics.png
│   ├── Slicers.png
│   └── portfolio_metrics_dictionary.txt
│
├── reports/
│   ├── alert_results_201812.json       # Alert output (per-run)
│   └── alert_history.csv              # Cumulative alert log
│
├── logs/
│   └── early_warning_201812.log
│
└── requirements.txt
```

---

## 🏗️ Data Pipeline Architecture

```mermaid
flowchart TD
    A["📥 loan.csv\n~2M rows · 145 cols"] --> B["fact_loans\nDuckDB base table\nraw load, no transformation"]

    B --> C["dim_cohort VIEW\nparse issue_d → cohort_month\nrisk_bucket: GOOD/LATE/BAD/OTHER\nsurrogate key: ROW_NUMBER()"]

    C --> D["mart_monthly_performance VIEW\nNPL rate · total_balance\navg_dti · loan_count\nGROUP BY cohort_month"]

    C --> E["roll_rate VIEW\nvolume-based delinquency proxy\nLAG() OVER (PARTITION BY risk_bucket)\n⚠ static snapshot limitation"]

    C --> F["vintage_curve VIEW\ncumulative bad rate by MOB\nGROUP BY cohort_year · months_on_book"]

    D --> G["📊 Power BI Dashboard\nNPL Trend · Vintage Curve\nBalance by Grade · Delinquency Vol"]
    E --> G
    F --> G

    D --> H["🐍 Early Warning Engine\nearly_warning_alert.py\n3 alert rules · OOP · CLI"]
    H --> I["📄 Reports\nalert_results_YYYYMM.json\nalert_history.csv"]
```

---

## 📈 Dashboard Overview

The dashboard is built around four core visuals, each answering a different risk question:

### Balance by Grade (Dual-axis: Bar + Line)
Shows the total outstanding balance (bars) and NPL rate (line) for each LendingClub risk grade (A through G). The dual-axis layout reveals the tension between *volume* and *quality* — Grade B has the highest balance but Grade E–G carries the worst NPL rates. This is the first question any risk manager asks: where is the exposure concentrated, and how bad is it?

### NPL Rate Trend (Actual + MA3 + Alert Threshold)
Tracks the portfolio-level NPL rate over cohort months from 2007 to 2018, with a 3-month moving average to smooth short-term volatility and a fixed **7% alert threshold** line. The MA3 line makes structural deterioration visible without overreacting to one-month spikes. The threshold is configurable in the early warning engine.

### Vintage Curve by Cohort
Plots cumulative bad rate (y-axis) against Months on Book — MOB (x-axis), with one line per origination cohort year (2007–2013). This is the signature chart of credit risk analytics. It answers: *are newer cohorts worse than older ones at the same age?* If the 2011 curve sits above 2009 at MOB 24, the underwriting was worse, not the macroeconomy. The 2007 cohort stands out as visually distinct — it had the most time to season and reflects the pre-crisis lending environment.

### Early Warning: Delinquency Volume & Roll Rate
A combo chart showing the count of LATE and BAD loans (bars) alongside a volume-based delinquency transition metric (line) across calendar years. This is the **leading indicator** panel — it often moves before NPL rate does. A rising delinquency count today becomes NPL rate 2–3 months later. Note: because the dataset is a static snapshot, this metric is a *volume-based proxy*, not a true row-level transition matrix — see Known Limitations.

---

## 🚨 Alert System Usage

### Basic Usage

```bash
python notebooks/early_warning_alert.py --month 2015-12
```

### Full CLI Options

```bash
python notebooks/early_warning_alert.py \
  --month   2015-12            \   
  --threshold 7.0              \   
  --yoy-delta 2.0              \
  --ma3-sigma 1.5              \
  --db    database/loan_analysis.duckdb \
  --output reports/
```

### Alert Rules

| Rule | Default | Trigger | Severity |
|------|---------|---------|----------|
| `absolute_threshold` | 7.0% | NPL rate exceeds threshold | CRITICAL |
| `yoy_delta` | +2.0 pp | NPL rate up >2pp vs same month last year | WARNING |
| `ma3_sigma` | 1.5σ | NPL rate deviates >1.5σ from its 3-month MA | INFO |

### Output Files

```
reports/
├── alert_results_201512.json    # Structured alert detail for the target month
└── alert_history.csv            # Append-only log across all runs (for trending)
```

**Sample `alert_results_201512.json`:**
```json
{
  "month": "2015-12",
  "npl_rate": 15.82,
  "alerts": [
    {
      "rule": "absolute_threshold",
      "severity": "CRITICAL",
      "value": 15.82,
      "threshold": 7.0,
      "message": "NPL rate 15.82% exceeds absolute threshold 7.00%"
    }
  ]
}
```

### Fail-Safe Behavior

If a month has fewer than 3 months of historical data (needed for MA3), the `ma3_deviation` rule emits `SKIPPED` instead of crashing. The system is designed to run reliably in automated (cron) contexts even with incomplete history.

```bash
# Schedule monthly (example cron — 1st of each month at 8am)
0 8 1 * * cd /path/to/project && python notebooks/early_warning_alert.py --month $(date +\%Y-\%m)
```

---

## ⚠️ Known Limitations

**1. Static Snapshot — No True Row-Level Transitions**
The LendingClub public dataset is a terminal-status snapshot: each loan appears once with its final `loan_status`. It is not a time-series of status changes. This makes it impossible to calculate a true roll rate (e.g., what % of loans that were 30-DPD in month T became 60-DPD in month T+1). The `roll_rate` view is a volume-based proxy — tracking how the *count* of loans in each risk bucket changes over cohort months — which is documented honestly in the metric name (`delinquency_volume_change_pct`).

**2. Surrogate Key Instead of Natural Key**
The `id` and `member_id` columns in the public dataset are masked for privacy. A `ROW_NUMBER()` surrogate key (`loan_id`) was created as a replacement. This is valid for aggregation and cohort analysis but cannot be used to join with any external source or to track individual loan behavior across time.

**3. MA3 with ddof=1 on Small Windows**
The z-score deviation alert uses `ddof=1` (sample standard deviation). With only 3 data points, this produces high variance estimates, making the alert overly sensitive to small fluctuations early in a portfolio's life. The `SKIPPED` logic mitigates the worst cases, but the threshold (1.5σ) was tuned empirically and should be re-evaluated with more data points.

**4. Risk Bucket Simplification**
Mapping `loan_status` to four buckets (GOOD / LATE / BAD / OTHER) discards nuance. Loans in "Does not meet the credit policy" status are tagged OTHER — they represent a distinct risk class but were excluded from core metrics to avoid inflating the NPL rate. This trade-off is documented in `notebooks/schema_fact_loans.txt`.

---

## 🎯 Skills Demonstrated

| Area | Specifics |
|------|-----------|
| **SQL & Data Engineering** | Window functions (LAG, ROW_NUMBER, PARTITION BY), multi-CTE pipeline design, DuckDB analytical queries on 2M rows |
| **Credit Risk Domain** | NPL rate, vintage curve analysis, roll rate theory vs proxy implementation, MOB-based cohort comparison, DTI as risk signal |
| **Python (OOP)** | 5-class architecture (AlertConfig, DataLoader, AlertEngine, AlertNotifier, ReportExporter), argparse CLI, fail-safe/defensive programming |
| **Test Coverage** | 36/36 tests passing; edge case coverage for SKIPPED logic, missing history, and boundary threshold values |
| **Data Honesty** | Documented static snapshot limitations, honest metric naming, surrogate key trade-offs communicated clearly |
| **Visualization** | Power BI dual-axis charts, vintage curve design, leading vs lagging indicator framing, KPI cards with business context |

---

## 📚 Knowledge & Concepts Applied

> *A learning log — not a list of tools, but what each concept actually means and why this project needed it.*

---

### 🏦 Credit Risk Domain Knowledge

**NPL Rate (Non-Performing Loan Rate)**
The percentage of outstanding loan balance (or count) where the borrower has stopped performing — typically 90+ days past due or charged off. Formula: `NPL balance / Total portfolio balance × 100`. It is the central metric of this project because it is the single number a risk manager reports upward. Everything else in the dashboard either explains *why* NPL is where it is, or *warns* that it is about to move.

**Vintage Curve**
A chart showing cumulative bad rate on the y-axis and Months on Book (age of the loan) on the x-axis, with one line per origination cohort. Reading it requires separating two effects: *vintage quality* (was this cohort underwritten loosely?) and *loan maturity* (older cohorts have had more time to default). A single portfolio-level default rate conflates both. Vintage curves let you isolate them: if the 2011 cohort is worse than 2009 at the same MOB, it is a quality problem, not a maturity artifact.

**Roll Rate**
In theory, roll rate measures how loans *transition* between delinquency buckets over time — the percentage of Current loans that become 30-DPD, 30-DPD that become 60-DPD, and so on. This requires a time-series of loan-level statuses. The LendingClub public dataset is a static snapshot (terminal status only), so true row-level roll rate is impossible to compute. Rather than pretend otherwise, I built a volume-based proxy tracking how the *count* of loans in each risk bucket changes across cohort months — and named it `delinquency_volume_change_pct` to be explicit about what it actually measures.

**MOB (Months on Book)**
The age of a loan since origination. MOB is critical for fair cohort comparison: a 2010 loan at MOB 12 and a 2013 loan at MOB 12 are at the same *life stage*, even though they were issued three years apart. Without MOB, comparing vintage curves across origination years would be meaningless — you would be mixing apples (mature loans near charge-off) with oranges (fresh loans with most defaults still ahead).

**DTI (Debt-to-Income Ratio)**
The borrower's total monthly debt payments divided by gross monthly income. Used here as a risk signal in the KPI card and segment monitoring views. A rising portfolio-average DTI often precedes NPL deterioration by several months, because borrowers with high DTI have less buffer to absorb income shocks. It is a leading indicator, though a noisy one.

**Risk Segmentation (GOOD / LATE / BAD / OTHER)**
Mapping LendingClub's 9+ `loan_status` values to four operational buckets. The key trade-off: using only "Charged Off" as BAD is conservative and misses loans that are seriously delinquent but not yet written off. Including "Late (31–120 days)" inflates BAD counts but gives earlier warning. I chose to include Late in BAD to bias toward earlier detection, and documented the decision so downstream users know what they are looking at.

---

### ⚙️ SQL & Data Engineering

**Window Functions: Two Different Uses of LAG()**
`LAG()` computes the value of a column from a previous row within a partition. This project uses it two different ways that produce fundamentally different results: `LAG() OVER (PARTITION BY loan_id ORDER BY month)` would give true row-level transitions (but requires time-series data we don't have). `LAG() OVER (PARTITION BY risk_bucket ORDER BY cohort_month)` gives volume-level changes — how did the *count* of loans in a given bucket change month over month. Same SQL function, completely different semantic meaning. Understanding this difference was the key insight in building an honest roll rate proxy.

**CTE Pipeline Design**
The analytical views are structured as chains of CTEs (Common Table Expressions) rather than nested subqueries or monolithic single queries. Each CTE has a single responsibility: `base_loans` loads raw data; `dim_cohort` handles date parsing and risk classification; `mart_aggregates` handles grouping. This makes individual steps testable in isolation, the lineage readable by anyone who picks up the code later, and intermediate results reusable across different views without re-computation.

**Surrogate Key with ROW_NUMBER()**
The `id` and `member_id` columns in the public LendingClub dataset are masked (NULL or anonymized) for privacy. Without a natural key, joins and row-level operations become unreliable. `ROW_NUMBER() OVER (ORDER BY issue_d)` creates a stable surrogate key `loan_id` for the session. The limitation: surrogate keys are session-bound and cannot be used to link records across different loads. This is acceptable here because all analysis is cohort-level, never row-level.

**Static Snapshot vs Time-Series Data**
A static snapshot captures the state of every record *at one point in time* (or at terminal status). A time-series dataset captures each record *at multiple points in time*. Most credit risk analytics assume time-series data. When your dataset is a snapshot, window functions like LAG() still run — but they operate over *different loans sorted by time*, not the *same loan over time*. Adapting to this constraint required reconceptualizing what "transition" means in this context.

---

### 📐 Statistical Concepts

**Moving Average (MA3)**
A 3-period simple moving average smooths month-to-month noise in the NPL rate trend. The choice of 3 rather than 6 or 12 is a sensitivity trade-off: MA3 reacts quickly enough to flag genuine deterioration within a quarter, while MA12 would lag too far behind to be useful as an early warning signal. For a portfolio reviewed monthly by a risk committee, MA3 aligns with their decision cadence.

**Z-score Deviation**
The alert engine calculates how many standard deviations the current NPL rate sits above its trailing MA3. A z-score above 1.5σ triggers an INFO-level alert. The 1.5σ threshold was chosen to balance sensitivity (catching real deterioration early) against false alarm rate (not crying wolf on normal seasonal variation). In a production setting, this threshold should be back-tested against historical data with labeled incidents.

**YoY (Year-over-Year) Comparison**
The YoY alert compares the current month's NPL rate against the same month twelve months prior, rather than against last month. This removes seasonality effects — if NPL rates always dip in Q1 and rise in Q3, a month-over-month comparison would trigger false alarms every September. YoY comparison is standard practice in retail banking performance reporting for exactly this reason.

**ddof=1 vs ddof=0**
When computing standard deviation in Python, `ddof=1` uses the sample variance formula (dividing by N−1), while `ddof=0` uses the population formula (dividing by N). With only 3 data points in the MA3 window, `ddof=1` divides by 2, producing a larger and more uncertain standard deviation estimate. This can make the z-score alert over-sensitive for cohorts with short history. The SKIPPED logic (fewer than 3 months → skip this rule) partially mitigates this, but it remains a known edge case.

---

### 🐍 Software Engineering for Analytics

**OOP Design for the Alert System**
The early warning engine is split into five classes: `AlertConfig` holds thresholds, `DataLoader` handles database queries, `AlertEngine` applies the rules, `AlertNotifier` handles output (email simulation), and `ReportExporter` writes JSON/CSV. This follows Single Responsibility Principle applied to analytics code: each class has one reason to change. If the threshold logic changes, only `AlertEngine` is touched. If the database moves, only `DataLoader` changes. For a solo project this feels over-engineered — but it directly mirrors how production risk systems are built, and makes the code demonstrably testable.

**Fail-Safe and Defensive Programming**
Production analytics code cannot crash when data is missing or incomplete — a cron job that dies silently is worse than one that logs a warning and continues. The SKIPPED logic (return a structured skip result instead of raising an exception when history is insufficient), `NULLIF()` in SQL (prevent division-by-zero on empty cohorts), and `exist_ok=True` on directory creation are small patterns that collectively make the system robust to real-world data gaps.

**CLI with argparse**
Hardcoding `--month 2015-12` in a script means it can only answer one question. A CLI with `--month`, `--threshold`, and `--db` arguments means the same script can be parameterized differently for each run, called from a scheduler, or wrapped in a shell loop over a range of months for backtesting. The connection between CLI design and automation is direct: any script that humans need to run repeatedly is a candidate for a cron job, and cron jobs need parameterizable CLIs.

**Test Suite (36/36)**
Analytics code is often undertested because the outputs are "just numbers" that look plausible. But subtle bugs in window functions, off-by-one errors in MOB calculations, and wrong severity assignments only surface when someone downstream acts on a wrong alert. The test suite covers the happy path (normal alert firing), boundary conditions (NPL exactly at threshold), and edge cases (fewer than 3 months of history, missing cohort data). Edge cases matter more than happy paths in risk systems, because edge cases are exactly when the system gets used for real decisions.

---

### 📊 Data Visualization Principles

**Dual-Axis Chart: Power and Risk**
The Balance by Grade chart shows bars (total balance, left axis) and a line (NPL rate, right axis) on the same chart. This makes it immediately visible that high-balance grades are not the highest-risk grades. The risk: if the two axes are not carefully scaled, the chart can visually imply correlations that don't exist. I scaled the NPL axis to start at 0 and kept the balance axis proportional to avoid this.

**Vintage Curve Design Choices**
Plotting every available cohort year would produce a visually unreadable spaghetti chart. Selecting cohort years 2007–2013 (the years with sufficient seasoning by 2018) reduces noise while preserving the signal — the spread between cohorts is wide enough to be informative. The 2007 cohort's distinct trajectory tells the story of the financial crisis's aftermath without needing a label.

**Leading vs Lagging Indicators**
NPL rate is a *lagging* indicator: by the time it rises above threshold, the loans causing it have already gone bad. Roll rate (or its volume proxy) is a *leading* indicator: a rising count of LATE loans today is a reliable predictor of rising NPL rate 60–90 days from now. The dashboard is designed to show both on the same screen — the NPL Trend panel tells you where you are, and the Delinquency & Roll Rate panel tells you where you are going.

---

### 🔍 Dataset Limitations & Honest Analytics

**Privacy Masking and Its Implications**
LendingClub masked `id` and `member_id` in the public Kaggle release to protect borrower identity. This is the right call for a public dataset, but it forces every analyst using this data to confront the same problem: row-level tracking is impossible without a stable natural key. The surrogate key workaround is technically sound for cohort analysis, but this limitation must be communicated to anyone who might try to extend the analysis to individual borrower behavior.

**Terminal Status Problem**
Because the dataset records each loan's *final* status rather than its status at each point in time, we cannot answer questions like "how many loans that were current in 2013 became delinquent by 2014?" The data structure simply does not contain that information. Rather than approximate an answer that would be misleading, the analysis adapts to what the data can actually support: cohort-level aggregations, vintage curves, and volume-based trend metrics.

**Metric Naming as Communication**
The original impulse was to call the volume-based delinquency metric `roll_rate_pct` because that is what analysts expect to see in a credit risk dashboard and it looks more sophisticated. I renamed it to `delinquency_volume_change_pct` because it is more accurate — it measures volume change, not borrower-level transitions. In a professional setting, a metric that sounds impressive but means something different from what stakeholders expect is not a feature; it is a liability. Honest naming is part of the analysis, not an afterthought.

---

## 📦 Dataset

**Source:** [LendingClub Loan Data — Kaggle](https://www.kaggle.com/datasets/wordsforthewise/lending-club)

**Setup:**
1. Download `loan.csv` (accepted loans 2007–2018, ~1.7GB)
2. Place at `data/raw/loan.csv`
3. Optionally download `LCDataDictionary.xlsx` → `data/raw/LCDataDictionary.xlsx`
4. Run `notebooks/01_eda.ipynb` — this builds the DuckDB database and exports all output CSVs

> **Note:** The raw `loan.csv` is excluded from this repository via `.gitignore` due to file size. The DuckDB database file (`database/loan_analysis.duckdb`) is also excluded. All output CSVs in `data/output/` are tracked and can be used directly to refresh the Power BI dashboard without re-running the pipeline.

---

## 📄 License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for details.

Dataset is subject to LendingClub's original terms as published on Kaggle.

---

*Built as a portfolio project demonstrating end-to-end credit risk analytics — from raw CSV to automated alert system — using real-world data engineering patterns.*
