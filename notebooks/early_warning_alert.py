"""
Early Warning Alert System — Portfolio Monitoring Dashboard
Project 3: LendingClub Loan Data, Credit Risk Analytics

Chạy hàng tháng để phát hiện tín hiệu xấu trong danh mục cho vay:
  1. Absolute threshold check  — NPL vượt ngưỡng cứng
  2. YoY change check          — tăng bất thường so cùng kỳ năm trước
  3. MA3 deviation check       — lệch khỏi trung bình động 3 tháng

Output: log file + console alerts (simulate email notification)
"""

import duckdb
import pandas as pd
import numpy as np
import logging
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, date
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional
import argparse
import sys


# ─────────────────────────────────────────────
# 0. CONFIGURATION
# ─────────────────────────────────────────────

@dataclass
class AlertConfig:
    """Centralized config — chỉnh ngưỡng tại đây, không hard-code trong logic."""

    # Absolute threshold
    npl_abs_threshold: float = 7.0        # %  — cảnh báo nếu NPL ≥ 7%

    # YoY change
    npl_yoy_threshold: float = 2.0        # pp — cảnh báo nếu YoY tăng ≥ 2 percentage points

    # MA3 deviation
    npl_ma3_sigma: float = 1.5            # σ  — cảnh báo nếu lệch ≥ 1.5 độ lệch chuẩn so MA3

    # Email simulation (set use_real_email=True nếu có SMTP thật)
    use_real_email: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_user: str = "risk-alerts@company.com"
    smtp_password: str = ""               # load từ env trong production
    alert_recipients: list = field(default_factory=lambda: [
        "risk-analytics@company.com",
        "head-of-credit@company.com",
    ])

    # Paths
    db_path: str = "database/loan_analysis.duckdb"
    log_dir: str = "logs"
    report_dir: str = "reports"

# ─────────────────────────────────────────────
# 1. LOGGING SETUP
# ─────────────────────────────────────────────

def setup_logging(log_dir: str, run_date: date) -> logging.Logger:
    """File logger + console logger chạy song song."""
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    log_file = Path(log_dir) / f"early_warning_{run_date.strftime('%Y%m')}.log"

    logger = logging.getLogger("EarlyWarning")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    # File handler — full detail
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    ))

    # Console handler — INFO trở lên
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(logging.Formatter("%(levelname)-8s | %(message)s"))

    logger.addHandler(fh)
    logger.addHandler(ch)
    return logger


# ─────────────────────────────────────────────
# 2. DATA LAYER — DuckDB queries
# ─────────────────────────────────────────────

class DataLoader:
    """
    Load NPL data từ DuckDB.
    Nếu không có DB thật → tự generate synthetic data để demo/test.
    """

    def __init__(self, db_path: str, logger: logging.Logger):
        self.db_path = db_path
        self.logger = logger
        self._conn: Optional[duckdb.DuckDBPyConnection] = None

    def connect(self) -> bool:
        try:
            if Path(self.db_path).exists():
                self._conn = duckdb.connect(self.db_path, read_only=True)
                self.logger.info(f"Connected to DuckDB: {self.db_path}")
                return True
            else:
                self.logger.warning(
                    f"DB not found at '{self.db_path}' — using synthetic demo data."
                )
                return False
        except Exception as e:
            self.logger.error(f"DuckDB connection failed: {e}")
            return False

    def get_monthly_npl(self) -> pd.DataFrame:
        """
        Returns DataFrame với columns:
            cohort_month (date), total_loans (int), npl_count (int), npl_rate (float)
        Sorted ascending by cohort_month.
        """
        if self._conn:
            return self._load_from_db()
        else:
            return self._generate_synthetic_data()

    def _load_from_db(self) -> pd.DataFrame:
        """Query monthly_performance đã build ở Project 3."""
        sql = """
            SELECT
                cohort_month,
                total_loans,
                npl_accounts as npl_count,
                ROUND(npl_rate_pct, 4) AS npl_rate
            FROM mart_monthly_performance
            WHERE cohort_month IS NOT NULL
            ORDER BY cohort_month ASC
        """
        df = self._conn.execute(sql).df()
        df["cohort_month"] = pd.to_datetime(df["cohort_month"])
        self.logger.debug(f"Loaded {len(df)} rows from mart_monthly_performance.")
        return df

    def _generate_synthetic_data(self) -> pd.DataFrame:
        """
        Tạo dữ liệu giả lập 2007-2018 với pattern thực tế:
        - Khủng hoảng 2008-2009: NPL spike cao
        - Giai đoạn bình thường: 5-9%
        - Thêm 1 tháng "hiện tại" với NPL cao để trigger alert
        """
        np.random.seed(42)
        dates = pd.date_range("2007-01-01", "2018-12-01", freq="MS")

        # Base NPL trend
        n = len(dates)
        npl_rates = []
        for i, d in enumerate(dates):
            year = d.year
            if year in (2008, 2009):               # khủng hoảng tài chính
                base = 15 + np.random.normal(0, 1.5)
            elif year in (2010, 2011):              # phục hồi chậm
                base = 10 + np.random.normal(0, 1.0)
            elif year in (2015, 2016):              # fintech boom
                base = 6 + np.random.normal(0, 0.5)
            else:
                base = 8 + np.random.normal(0, 0.8)
            npl_rates.append(max(2.0, min(25.0, base)))

        # Spike tháng cuối để demo alert
        npl_rates[-1] = 10.5   # trigger cả 3 loại alert
        npl_rates[-2] = 9.2
        npl_rates[-3] = 8.1

        total_loans = np.random.randint(5000, 25000, size=n)
        npl_counts = (np.array(npl_rates) / 100 * total_loans).astype(int)

        df = pd.DataFrame({
            "cohort_month": dates,
            "total_loans": total_loans,
            "npl_count": npl_counts,
            "npl_rate": npl_rates,
        })
        self.logger.debug(f"Generated {len(df)} rows of synthetic data.")
        return df

    def close(self):
        if self._conn:
            self._conn.close()


# ─────────────────────────────────────────────
# 3. ALERT RULES ENGINE
# ─────────────────────────────────────────────

@dataclass
class AlertResult:
    """Kết quả của 1 rule check."""
    rule: str
    triggered: bool
    current_value: float
    threshold: float
    reference_value: Optional[float]
    message: str
    severity: str  # "CRITICAL" | "WARNING" | "INFO"


class AlertEngine:
    """
    3 rules độc lập — chạy tuần tự, collect tất cả triggered alerts.
    Thiết kế: fail-safe — nếu thiếu data thì skip rule, không crash.
    """

    def __init__(self, config: AlertConfig, logger: logging.Logger):
        self.config = config
        self.logger = logger

    def run_all(self, df: pd.DataFrame, target_month: pd.Timestamp) -> list[AlertResult]:
        """
        Chạy toàn bộ 3 rules cho target_month.
        Returns list các AlertResult (triggered + not triggered).
        """
        # Lấy row của tháng hiện tại
        row = df[df["cohort_month"] == target_month]
        if row.empty:
            self.logger.error(f"No data found for target month: {target_month.strftime('%Y-%m')}")
            return []

        current_npl = float(row["npl_rate"].iloc[0])
        self.logger.info(
            f"Target month: {target_month.strftime('%Y-%m')} | "
            f"NPL Rate: {current_npl:.2f}% | "
            f"Total Loans: {int(row['total_loans'].iloc[0]):,}"
        )

        results = []
        results.append(self._check_absolute_threshold(current_npl))
        results.append(self._check_yoy(df, current_npl, target_month))
        results.append(self._check_ma3_deviation(df, current_npl, target_month))

        triggered = [r for r in results if r.triggered]
        self.logger.info(
            f"Rules checked: {len(results)} | "
            f"Triggered: {len(triggered)} | "
            f"Clear: {len(results) - len(triggered)}"
        )
        return results

    # ── Rule 1: Absolute threshold ────────────────────────────────────────
    def _check_absolute_threshold(self, current_npl: float) -> AlertResult:
        threshold = self.config.npl_abs_threshold
        triggered = current_npl >= threshold
        severity = "CRITICAL" if current_npl >= threshold * 1.3 else "WARNING"

        if triggered:
            msg = (
                f"[ABSOLUTE THRESHOLD] NPL {current_npl:.2f}% vượt ngưỡng cứng "
                f"{threshold:.1f}% "
                f"(+{current_npl - threshold:.2f}pp). "
                f"Immediate review required."
            )
        else:
            msg = (
                f"[ABSOLUTE THRESHOLD] OK — NPL {current_npl:.2f}% "
                f"dưới ngưỡng {threshold:.1f}%."
            )

        return AlertResult(
            rule="absolute_threshold",
            triggered=triggered,
            current_value=current_npl,
            threshold=threshold,
            reference_value=None,
            message=msg,
            severity=severity if triggered else "INFO",
        )

    # ── Rule 2: YoY change ────────────────────────────────────────────────
    def _check_yoy(
        self, df: pd.DataFrame, current_npl: float, target_month: pd.Timestamp
    ) -> AlertResult:
        threshold = self.config.npl_yoy_threshold
        yoy_month = target_month - pd.DateOffset(years=1)

        yoy_row = df[df["cohort_month"] == yoy_month]
        if yoy_row.empty:
            msg = f"[YoY] SKIPPED — không có data cho cùng kỳ {yoy_month.strftime('%Y-%m')}."
            self.logger.warning(msg)
            return AlertResult("yoy_change", False, current_npl, threshold, None, msg, "INFO")

        yoy_npl = float(yoy_row["npl_rate"].iloc[0])
        yoy_delta = current_npl - yoy_npl
        triggered = yoy_delta >= threshold

        if triggered:
            msg = (
                f"[YoY CHANGE] NPL tăng {yoy_delta:+.2f}pp so cùng kỳ năm trước "
                f"({yoy_npl:.2f}% → {current_npl:.2f}%). "
                f"Vượt ngưỡng YoY {threshold:.1f}pp. "
                f"Investigate origination quality of recent cohorts."
            )
        else:
            msg = (
                f"[YoY CHANGE] OK — Delta {yoy_delta:+.2f}pp "
                f"({yoy_npl:.2f}% → {current_npl:.2f}%), "
                f"dưới ngưỡng {threshold:.1f}pp."
            )

        return AlertResult(
            rule="yoy_change",
            triggered=triggered,
            current_value=current_npl,
            threshold=threshold,
            reference_value=yoy_npl,
            message=msg,
            severity="WARNING" if triggered else "INFO",
        )

    # ── Rule 3: MA3 deviation ─────────────────────────────────────────────
    def _check_ma3_deviation(
        self, df: pd.DataFrame, current_npl: float, target_month: pd.Timestamp
    ) -> AlertResult:
        sigma_threshold = self.config.npl_ma3_sigma

        # Lấy 3 tháng trước (không bao gồm tháng hiện tại)
        historical = df[df["cohort_month"] < target_month].sort_values("cohort_month")
        window = historical["npl_rate"].tail(3)

        if len(window) < 3:
            msg = f"[MA3] SKIPPED — không đủ 3 tháng lịch sử (chỉ có {len(window)})."
            self.logger.warning(msg)
            return AlertResult(
                "ma3_deviation", False, current_npl, sigma_threshold, None, msg, "INFO"
            )

        ma3 = float(window.mean())
        std3 = float(window.std(ddof=1)) if window.std(ddof=1) > 0 else 0.0001
        z_score = (current_npl - ma3) / std3
        triggered = z_score >= sigma_threshold

        if triggered:
            msg = (
                f"[MA3 DEVIATION] NPL {current_npl:.2f}% lệch {z_score:.2f}σ "
                f"so MA3 ({ma3:.2f}%). "
                f"Vượt ngưỡng {sigma_threshold:.1f}σ. "
                f"Possible early-stage deterioration — monitor closely next 2 months."
            )
        else:
            msg = (
                f"[MA3 DEVIATION] OK — NPL {current_npl:.2f}%, "
                f"MA3 = {ma3:.2f}%, deviation = {z_score:.2f}σ "
                f"(ngưỡng {sigma_threshold:.1f}σ)."
            )

        return AlertResult(
            rule="ma3_deviation",
            triggered=triggered,
            current_value=current_npl,
            threshold=sigma_threshold,
            reference_value=ma3,
            message=msg,
            severity="WARNING" if triggered else "INFO",
        )


# ─────────────────────────────────────────────
# 4. NOTIFICATION — Simulate Email Alert
# ─────────────────────────────────────────────

class AlertNotifier:
    """
    Gửi alert qua email.
    use_real_email=False → print ra console + log (simulate mode).
    use_real_email=True  → gửi qua SMTP thật (production).
    """

    def __init__(self, config: AlertConfig, logger: logging.Logger):
        self.config = config
        self.logger = logger

    def notify(
        self,
        results: list[AlertResult],
        target_month: pd.Timestamp,
    ):
        triggered = [r for r in results if r.triggered]
        if not triggered:
            self.logger.info("✅ No alerts triggered — no notification sent.")
            return

        subject, body = self._compose_email(triggered, results, target_month)

        if self.config.use_real_email:
            self._send_smtp(subject, body)
        else:
            self._simulate_email(subject, body)

    def _compose_email(
        self,
        triggered: list[AlertResult],
        all_results: list[AlertResult],
        target_month: pd.Timestamp,
    ) -> tuple[str, str]:
        month_str = target_month.strftime("%B %Y")
        severity_counts = {"CRITICAL": 0, "WARNING": 0}
        for r in triggered:
            if r.severity in severity_counts:
                severity_counts[r.severity] += 1

        if severity_counts["CRITICAL"] > 0:
            subject = f"🔴 CRITICAL: Portfolio Early Warning Alert — {month_str}"
        else:
            subject = f"🟡 WARNING: Portfolio Early Warning Alert — {month_str}"

        lines = [
            f"PORTFOLIO EARLY WARNING SYSTEM — {month_str}",
            "=" * 60,
            f"Run timestamp : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"Alerts triggered: {len(triggered)} / {len(all_results)} rules",
            "",
            "── TRIGGERED ALERTS ──",
        ]
        for r in triggered:
            lines.append(f"  [{r.severity}] {r.message}")

        lines += [
            "",
            "── FULL CHECK SUMMARY ──",
        ]
        for r in all_results:
            status = "🔴 TRIGGERED" if r.triggered else "✅ OK"
            lines.append(f"  {status} | {r.rule.upper()} | {r.message}")

        lines += [
            "",
            "── RECOMMENDED ACTIONS ──",
        ]
        if any(r.rule == "absolute_threshold" and r.triggered for r in all_results):
            lines.append("  1. Escalate to Head of Credit for immediate portfolio review.")
            lines.append("  2. Freeze approval of high-risk segments (Grade E–G).")
        if any(r.rule == "yoy_change" and r.triggered for r in all_results):
            lines.append("  3. Audit underwriting criteria of cohorts from last 6 months.")
        if any(r.rule == "ma3_deviation" and r.triggered for r in all_results):
            lines.append("  4. Monitor roll rate weekly for next 2 months.")

        lines += [
            "",
            "─" * 60,
            "Auto-generated by Early Warning Alert System | Risk Analytics Team",
            "Do not reply to this email.",
        ]
        return subject, "\n".join(lines)

    def _simulate_email(self, subject: str, body: str):
        """Print email ra console — dùng khi không có SMTP thật."""
        separator = "═" * 70
        self.logger.warning("📧 [SIMULATED EMAIL — would be sent to recipients]")
        print(f"\n{separator}")
        print(f"  TO      : {', '.join(self.config.alert_recipients)}")
        print(f"  FROM    : {self.config.smtp_user}")
        print(f"  SUBJECT : {subject}")
        print(f"{separator}")
        print(body)
        print(f"{separator}\n")
        self.logger.info(
            f"Email simulated | Recipients: {self.config.alert_recipients} | "
            f"Subject: {subject}"
        )

    def _send_smtp(self, subject: str, body: str):
        """Gửi email thật qua SMTP (production mode)."""
        msg = MIMEMultipart()
        msg["From"] = self.config.smtp_user
        msg["To"] = ", ".join(self.config.alert_recipients)
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain", "utf-8"))

        try:
            with smtplib.SMTP(self.config.smtp_host, self.config.smtp_port) as server:
                server.ehlo()
                server.starttls()
                server.login(self.config.smtp_user, self.config.smtp_password)
                server.sendmail(
                    self.config.smtp_user,
                    self.config.alert_recipients,
                    msg.as_string(),
                )
            self.logger.info(
                f"Email sent successfully to {self.config.alert_recipients}"
            )
        except Exception as e:
            self.logger.error(f"Failed to send email: {e}")


# ─────────────────────────────────────────────
# 5. REPORT EXPORT
# ─────────────────────────────────────────────

class ReportExporter:
    """Export kết quả ra JSON + CSV để load vào Power BI / dashboard."""

    def __init__(self, report_dir: str, logger: logging.Logger):
        self.report_dir = Path(report_dir)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.logger = logger

    def export(self, results: list[AlertResult], target_month: pd.Timestamp):
        month_str = target_month.strftime("%Y%m")

        # JSON — structured, dễ ingest vào API hoặc dashboard
        json_path = self.report_dir / f"alert_results_{month_str}.json"
        payload = {
            "run_at": datetime.now().isoformat(),
            "target_month": target_month.strftime("%Y-%m"),
            "summary": {
                "total_rules": len(results),
                "triggered": sum(1 for r in results if r.triggered),
                "all_clear": all(not r.triggered for r in results),
            },
            "results": [asdict(r) for r in results],
        }
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)

        # CSV — flat format, dễ append vào history log
        csv_path = self.report_dir / "alert_history.csv"
        rows = []
        for r in results:
            rows.append({
                "run_at": datetime.now().isoformat(),
                "target_month": target_month.strftime("%Y-%m"),
                "rule": r.rule,
                "triggered": r.triggered,
                "severity": r.severity,
                "current_value": r.current_value,
                "threshold": r.threshold,
                "reference_value": r.reference_value,
            })
        df_out = pd.DataFrame(rows)

        if csv_path.exists():
            df_out.to_csv(csv_path, mode="a", header=False, index=False)
        else:
            df_out.to_csv(csv_path, index=False)

        self.logger.info(f"Reports exported → {json_path.name}, alert_history.csv")
        return str(json_path), str(csv_path)


# ─────────────────────────────────────────────
# 6. ORCHESTRATOR
# ─────────────────────────────────────────────

def run_monthly_check(
    target_month: Optional[str] = None,
    config: Optional[AlertConfig] = None,
) -> list[AlertResult]:
    """
    Entry point chính — gọi hàm này từ cron job hoặc manual run.

    Args:
        target_month: "YYYY-MM" string. None = tháng hiện tại.
        config: AlertConfig object. None = dùng default.

    Returns:
        List of AlertResult
    """
    config = config or AlertConfig()

    # Parse target month
    if target_month:
        ts = pd.Timestamp(target_month + "-01")
    else:
        today = date.today()
        ts = pd.Timestamp(f"{today.year}-{today.month:02d}-01")

    # Setup
    logger = setup_logging(config.log_dir, ts.date())
    logger.info("=" * 60)
    logger.info(f"EARLY WARNING SYSTEM — Monthly Run: {ts.strftime('%Y-%m')}")
    logger.info("=" * 60)

    # Data
    loader = DataLoader(config.db_path, logger)
    loader.connect()
    df = loader.get_monthly_npl()
    loader.close()

    if df.empty:
        logger.error("Empty dataset — aborting run.")
        return []

    df["cohort_month"] = pd.to_datetime(df["cohort_month"]).dt.normalize()
    ts = ts.normalize()

    # Verify target month exists in data
    if ts not in df["cohort_month"].values:
        available = df["cohort_month"].dt.strftime("%Y-%m").tolist()
        logger.warning(
            f"Target month {ts.strftime('%Y-%m')} not in data. "
            f"Using last available: {available[-1]}"
        )
        ts = df["cohort_month"].max()

    # Rules engine
    engine = AlertEngine(config, logger)
    results = engine.run_all(df, ts)

    # Notification
    notifier = AlertNotifier(config, logger)
    notifier.notify(results, ts)

    # Export
    exporter = ReportExporter(config.report_dir, logger)
    exporter.export(results, ts)

    logger.info("Monthly check complete.")
    logger.info("=" * 60)

    return results


# ─────────────────────────────────────────────
# 7. CLI ENTRY POINT
# ─────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Early Warning Alert System — Portfolio Monitoring"
    )
    parser.add_argument(
        "--month",
        type=str,
        default=None,
        metavar="YYYY-MM",
        help="Target month to check (default: current month)",
    )
    parser.add_argument(
        "--db",
        type=str,
        default=None,
        help="Path to DuckDB file",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=7.0,
        help="Absolute NPL threshold in %% (default: 7.0)",
    )
    parser.add_argument(
        "--yoy-delta",
        type=float,
        default=2.0,
        help="YoY change threshold in pp (default: 2.0)",
    )
    parser.add_argument(
        "--ma3-sigma",
        type=float,
        default=1.5,
        help="MA3 deviation threshold in sigma (default: 1.5)",
    )
    parser.add_argument(
        "--send-email",
        action="store_true",
        help="Send real email via SMTP (default: simulate only)",
    )
    args = parser.parse_args()

    config = AlertConfig(
        npl_abs_threshold=args.threshold,
        npl_yoy_threshold=args.yoy_delta,
        npl_ma3_sigma=args.ma3_sigma,
        use_real_email=args.send_email,
    )

    # update db_path if provided via CLI
    if args.db is not None:
        config.db_path = args.db

    results = run_monthly_check(target_month=args.month, config=config)

    # Exit code: 1 nếu có alert triggered (useful cho cron job notification)
    triggered = [r for r in results if r.triggered]
    sys.exit(1 if triggered else 0)


if __name__ == "__main__":
    main()