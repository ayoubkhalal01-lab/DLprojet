"""Unit tests for src/data/clean_sp500.py verifying cleaning and zero look-ahead leakage."""

import datetime as dt
import sys
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data.clean_sp500 import (  # noqa: E402
    NY_TZ,
    clean_sp500_eod,
    engineer_lstm_evt_features,
    is_last_bar_incomplete,
)


def _make_sample_ohlcv(n: int = 80) -> pd.DataFrame:
    dates = pd.bdate_range("2023-04-01", periods=n)
    rng = np.random.default_rng(42)
    closes = 4000.0 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, size=n)))
    opens = np.roll(closes, 1)
    opens[0] = 3995.0
    highs = np.maximum(opens, closes) * 1.005
    lows = np.minimum(opens, closes) * 0.995
    vols = rng.integers(3_000_000_000, 5_000_000_000, size=n)
    return pd.DataFrame(
        {
            "Date": dates,
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
            "Volume": vols,
        }
    )


class TestCleanSP500(unittest.TestCase):
    def test_causal_volume_imputation_has_no_future_leakage(self) -> None:
        df1 = _make_sample_ohlcv(80)
        df1.loc[30, "Volume"] = 0

        df2 = df1.copy()
        df2.loc[31:, "Volume"] = 99_999_999_999

        c1, _ = clean_sp500_eod(df1, drop_incomplete_today=False)
        c2, _ = clean_sp500_eod(df2, drop_incomplete_today=False)

        self.assertEqual(int(c1.loc[30, "is_volume_imputed"]), 1)
        self.assertEqual(int(c1.loc[30, "Volume"]), int(c2.loc[30, "Volume"]))
        self.assertGreater(int(c1.loc[30, "Volume"]), 0)

    def test_incomplete_intraday_bar_detected_and_dropped(self) -> None:
        df = _make_sample_ohlcv(10)
        last_date = df["Date"].iloc[-1].date()
        mkt_open_dt = dt.datetime(
            last_date.year, last_date.month, last_date.day, 14, 30, tzinfo=NY_TZ
        )
        reg_end_dt = dt.datetime(
            last_date.year, last_date.month, last_date.day, 16, 0, tzinfo=NY_TZ
        )
        meta = {
            "regularMarketTime": int(mkt_open_dt.timestamp()),
            "currentTradingPeriod": {"regular": {"end": int(reg_end_dt.timestamp())}},
        }
        self.assertTrue(is_last_bar_incomplete(df, meta))
        clean_df, report = clean_sp500_eod(df, meta=meta, drop_incomplete_today=True)
        self.assertEqual(len(clean_df), len(df) - 1)
        self.assertEqual(report["dropped_intraday_date"], last_date.strftime("%Y-%m-%d"))

    def test_features_have_no_lookahead_leakage(self) -> None:
        df1 = _make_sample_ohlcv(80)
        c1, _ = clean_sp500_eod(df1, drop_incomplete_today=False)
        f1 = engineer_lstm_evt_features(c1)

        df2 = df1.copy()
        for col in ["Open", "High", "Low", "Close"]:
            df2.loc[75:, col] *= 1.5
        c2, _ = clean_sp500_eod(df2, drop_incomplete_today=False)
        f2 = engineer_lstm_evt_features(c2)

        num_cols = f1.select_dtypes(include=[np.number]).columns
        pd.testing.assert_frame_equal(
            f1.loc[:74, num_cols], f2.loc[:74, num_cols], check_exact=False
        )

    def test_processed_outputs_integrity(self) -> None:
        feat_path = ROOT / "data" / "processed" / "sp500_features_lstm_evt_1985_2026.csv"
        if not feat_path.exists():
            self.skipTest("Processed dataset not yet generated.")
        df = pd.read_csv(feat_path)
        self.assertEqual(int(df.isna().sum().sum()), 0)
        self.assertTrue(pd.to_datetime(df["Date"]).is_monotonic_increasing)
        self.assertTrue(set(df["split"].unique()).issubset({"train", "val", "test"}))
        self.assertTrue((df["Volume"] > 0).all())


if __name__ == "__main__":
    unittest.main()
