
#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
HilmarCorp — Newsletter #2
Avoir raison à long terme ne suffit pas : le problème des drawdowns crypto.

Objective
---------
Compare the drawdown profile and recurrence of major traditional equity exposures
versus Bitcoin.

This script downloads daily prices, builds normalized equity curves, computes
drawdowns, extracts peak-to-recovery drawdown episodes, and produces clean tables
and figures for publication/research review.

Default universe
----------------
- BTC spot proxy: BTC-USD
- MSCI World proxy: URTH
- S&P 500: ^GSPC
- CAC 40: ^FCHI

Important methodological note
-----------------------------
MSCI World is proxied by a listed ETF when using free Yahoo Finance data.
For institutional publication, replace tickers with official index/vendor data
if available. This script is designed to make the methodology reproducible,
not to certify vendor-grade index history.

Author: HilmarCorp research workflow
"""

from __future__ import annotations

import argparse
import logging
import math
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


try:
    import yfinance as yf
except ImportError as exc:
    raise SystemExit(
        "Missing dependency: yfinance. Install with:\n"
        "python -m pip install -U yfinance pandas numpy matplotlib"
    ) from exc


# ======================================================================================
# Configuration
# ======================================================================================

@dataclass(frozen=True)
class AssetSpec:
    name: str
    tickers: tuple[str, ...]
    note: str


@dataclass(frozen=True)
class Config:
    start_date: str = "2017-08-17"
    end_date: str | None = None
    outdir: Path = Path("outputs/newsletter_02_drawdowns")
    min_observations: int = 500
    annualization_days: float = 365.25
    thresholds: tuple[float, ...] = (-0.05, -0.10, -0.20, -0.30, -0.50, -0.70)
    figure_dpi: int = 300


ASSETS: tuple[AssetSpec, ...] = (
    AssetSpec(
        name="BTC",
        tickers=("BTC-USD",),
        note="Bitcoin spot proxy from Yahoo Finance.",
    ),
    AssetSpec(
        name="MSCI World proxy",
        tickers=("URTH", "IWDA.AS", "EUNL.DE"),
        note="MSCI World proxied by ETF data. Replace with official MSCI data if available.",
    ),
    AssetSpec(
        name="S&P 500",
        tickers=("^GSPC", "SPY"),
        note="S&P 500 price index by default; SPY ETF fallback.",
    ),
    AssetSpec(
        name="CAC 40",
        tickers=("^FCHI",),
        note="CAC 40 price index.",
    ),
)


# ======================================================================================
# Logging / formatting
# ======================================================================================

def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def pct(x: float | int | None, decimals: int = 1) -> str:
    if x is None or pd.isna(x):
        return "n/a"
    return f"{100.0 * float(x):.{decimals}f}%"


def num(x: float | int | None, decimals: int = 2) -> str:
    if x is None or pd.isna(x):
        return "n/a"
    return f"{float(x):.{decimals}f}"


def markdown_table(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No data._"

    table = df.astype(str).copy()
    headers = list(table.columns)

    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in table.iterrows():
        lines.append("| " + " | ".join(row.tolist()) + " |")

    return "\n".join(lines)


# ======================================================================================
# Data loading
# ======================================================================================

def extract_close(raw: pd.DataFrame, ticker: str) -> pd.Series:
    if raw.empty:
        raise ValueError(f"No data returned for ticker={ticker}")

    if isinstance(raw.columns, pd.MultiIndex):
        levels = raw.columns.names

        if "Close" in raw.columns.get_level_values(0):
            close = raw.xs("Close", axis=1, level=0)
            return close.iloc[:, 0].rename(ticker)

        if "Close" in raw.columns.get_level_values(-1):
            close = raw.xs("Close", axis=1, level=-1)
            return close.iloc[:, 0].rename(ticker)

        raise ValueError(f"Could not find Close column in multi-index columns for {ticker}")

    if "Close" in raw.columns:
        return raw["Close"].rename(ticker)

    if "Adj Close" in raw.columns:
        return raw["Adj Close"].rename(ticker)

    raise ValueError(f"Could not find Close or Adj Close column for {ticker}")


def download_one_asset(
    asset: AssetSpec,
    start_date: str,
    end_date: str | None,
    min_observations: int,
) -> tuple[pd.Series, str]:
    last_error: Exception | None = None

    for ticker in asset.tickers:
        logging.info("Downloading %-18s | ticker=%s", asset.name, ticker)

        try:
            raw = yf.download(
                ticker,
                start=start_date,
                end=end_date,
                auto_adjust=True,
                progress=False,
                actions=False,
                threads=False,
            )

            close = extract_close(raw, ticker)
            close = close.dropna().astype(float)
            close = close[close > 0.0]
            close.index = pd.to_datetime(close.index).tz_localize(None)
            close = close[~close.index.duplicated(keep="last")].sort_index()
            close.name = asset.name

            if len(close) < min_observations:
                raise ValueError(
                    f"Insufficient observations for {ticker}: "
                    f"{len(close)} < {min_observations}"
                )

            return close, ticker

        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logging.warning("Failed %-18s | ticker=%s | error=%s", asset.name, ticker, exc)

    raise RuntimeError(f"All ticker candidates failed for {asset.name}") from last_error


def build_price_panel(config: Config) -> tuple[pd.DataFrame, pd.DataFrame]:
    series: list[pd.Series] = []
    metadata_rows: list[dict[str, str]] = []

    for asset in ASSETS:
        close, chosen_ticker = download_one_asset(
            asset=asset,
            start_date=config.start_date,
            end_date=config.end_date,
            min_observations=config.min_observations,
        )

        series.append(close)
        metadata_rows.append(
            {
                "asset": asset.name,
                "chosen_ticker": chosen_ticker,
                "first_date": close.index.min().date().isoformat(),
                "last_date": close.index.max().date().isoformat(),
                "observations": str(len(close)),
                "note": asset.note,
            }
        )

    raw_prices = pd.concat(series, axis=1).sort_index()

    # Calendar-day investor experience:
    # BTC trades every day; equity indices do not. We forward-fill traditional assets
    # so drawdown duration is measured in calendar time, which is closer to investor
    # experience. Returns over non-trading days are therefore zero for those assets.
    prices = raw_prices.ffill().dropna(how="any")

    if prices.empty:
        raise RuntimeError("Price panel is empty after alignment. Check tickers/date range.")

    if not prices.index.is_monotonic_increasing:
        raise RuntimeError("Price index is not sorted.")

    if prices.isna().any().any():
        raise RuntimeError("Price panel contains NaN after cleaning.")

    metadata = pd.DataFrame(metadata_rows)
    return prices, metadata


# ======================================================================================
# Drawdown analytics
# ======================================================================================

def compute_equity(prices: pd.DataFrame) -> pd.DataFrame:
    returns = prices.pct_change().fillna(0.0)
    equity = (1.0 + returns).cumprod()
    equity.iloc[0, :] = 1.0
    return equity


def compute_drawdowns(equity: pd.DataFrame) -> pd.DataFrame:
    running_peak = equity.cummax()
    drawdowns = equity / running_peak - 1.0
    return drawdowns


def extract_drawdown_events(equity: pd.Series) -> pd.DataFrame:
    """
    Extract peak-to-recovery drawdown episodes.

    An episode starts when equity moves below its previous high.
    It ends when equity recovers its previous high.
    If the last drawdown has not recovered by the sample end, it is marked unrecovered.
    """
    eps = 1e-12
    equity = equity.dropna().astype(float).sort_index()

    if equity.empty:
        return pd.DataFrame()

    dd = equity / equity.cummax() - 1.0

    events: list[dict[str, object]] = []
    in_event = False

    last_peak_date = equity.index[0]
    peak_date = None
    start_date = None
    trough_date = None
    trough_drawdown = None

    for date, drawdown in dd.iloc[1:].items():
        drawdown = float(drawdown)

        if not in_event:
            if drawdown < -eps:
                in_event = True
                peak_date = last_peak_date
                start_date = date
                trough_date = date
                trough_drawdown = drawdown
            else:
                last_peak_date = date
            continue

        assert peak_date is not None
        assert start_date is not None
        assert trough_date is not None
        assert trough_drawdown is not None

        if drawdown < trough_drawdown:
            trough_drawdown = drawdown
            trough_date = date

        if drawdown >= -eps:
            recovery_date = date
            events.append(
                {
                    "peak_date": peak_date,
                    "start_date": start_date,
                    "trough_date": trough_date,
                    "recovery_date": recovery_date,
                    "trough_drawdown": trough_drawdown,
                    "peak_to_trough_days": (trough_date - peak_date).days,
                    "trough_to_recovery_days": (recovery_date - trough_date).days,
                    "underwater_days": (recovery_date - start_date).days,
                    "recovered": True,
                }
            )

            in_event = False
            last_peak_date = date

    if in_event:
        assert peak_date is not None
        assert start_date is not None
        assert trough_date is not None
        assert trough_drawdown is not None

        last_date = equity.index[-1]
        events.append(
            {
                "peak_date": peak_date,
                "start_date": start_date,
                "trough_date": trough_date,
                "recovery_date": pd.NaT,
                "trough_drawdown": trough_drawdown,
                "peak_to_trough_days": (trough_date - peak_date).days,
                "trough_to_recovery_days": np.nan,
                "underwater_days": (last_date - start_date).days,
                "recovered": False,
            }
        )

    return pd.DataFrame(events)


def build_all_events(equity: pd.DataFrame) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []

    for asset in equity.columns:
        events = extract_drawdown_events(equity[asset])
        if not events.empty:
            events.insert(0, "asset", asset)
            frames.append(events)

    if not frames:
        return pd.DataFrame()

    out = pd.concat(frames, axis=0, ignore_index=True)
    out = out.sort_values(["asset", "peak_date", "start_date"]).reset_index(drop=True)
    return out


def sample_years(index: pd.DatetimeIndex) -> float:
    days = (index.max() - index.min()).days
    return max(days / 365.25, 1e-9)


def build_summary_metrics(
    prices: pd.DataFrame,
    equity: pd.DataFrame,
    drawdowns: pd.DataFrame,
    events: pd.DataFrame,
    annualization_days: float,
) -> pd.DataFrame:
    years = sample_years(equity.index)
    returns = equity.pct_change().fillna(0.0)

    rows: list[dict[str, object]] = []

    for asset in equity.columns:
        final_equity = float(equity[asset].iloc[-1])
        cagr = final_equity ** (1.0 / years) - 1.0
        annual_vol = float(returns[asset].std(ddof=0) * math.sqrt(annualization_days))
        max_dd = float(drawdowns[asset].min())
        current_dd = float(drawdowns[asset].iloc[-1])
        time_underwater = float((drawdowns[asset] < 0.0).mean())

        asset_events = events[events["asset"] == asset].copy()
        worst = asset_events.sort_values("trough_drawdown").head(1)

        if worst.empty:
            worst_start = None
            worst_trough = None
            worst_recovery = None
        else:
            worst_row = worst.iloc[0]
            worst_start = worst_row["start_date"]
            worst_trough = worst_row["trough_date"]
            worst_recovery = worst_row["recovery_date"]

        rows.append(
            {
                "asset": asset,
                "first_date": prices.index.min().date().isoformat(),
                "last_date": prices.index.max().date().isoformat(),
                "years": years,
                "final_equity": final_equity,
                "cagr": cagr,
                "annual_vol": annual_vol,
                "max_drawdown": max_dd,
                "current_drawdown": current_dd,
                "time_underwater_pct": time_underwater,
                "drawdown_episodes": len(asset_events),
                "median_underwater_days": asset_events["underwater_days"].median()
                if not asset_events.empty else np.nan,
                "worst_start_date": pd.to_datetime(worst_start).date().isoformat()
                if pd.notna(worst_start) else "n/a",
                "worst_trough_date": pd.to_datetime(worst_trough).date().isoformat()
                if pd.notna(worst_trough) else "n/a",
                "worst_recovery_date": pd.to_datetime(worst_recovery).date().isoformat()
                if pd.notna(worst_recovery) else "unrecovered",
            }
        )

    return pd.DataFrame(rows)


def build_recurrence_table(
    drawdowns: pd.DataFrame,
    events: pd.DataFrame,
    thresholds: Iterable[float],
) -> pd.DataFrame:
    years = sample_years(drawdowns.index)
    rows: list[dict[str, object]] = []

    for asset in drawdowns.columns:
        asset_events = events[events["asset"] == asset].copy()

        for threshold in thresholds:
            threshold = float(threshold)
            qualified = asset_events[asset_events["trough_drawdown"] <= threshold].copy()

            n_events = len(qualified)
            episodes_per_year = n_events / years
            episodes_per_10y = episodes_per_year * 10.0
            avg_years_between = years / n_events if n_events > 0 else np.nan
            pct_days_below = float((drawdowns[asset] <= threshold).mean())

            rows.append(
                {
                    "asset": asset,
                    "threshold": threshold,
                    "threshold_label": f">={abs(threshold):.0%}",
                    "n_events": n_events,
                    "episodes_per_year": episodes_per_year,
                    "episodes_per_10y": episodes_per_10y,
                    "avg_years_between_events": avg_years_between,
                    "pct_days_below_threshold": pct_days_below,
                    "median_underwater_days": qualified["underwater_days"].median()
                    if n_events > 0 else np.nan,
                    "max_underwater_days": qualified["underwater_days"].max()
                    if n_events > 0 else np.nan,
                    "median_peak_to_trough_days": qualified["peak_to_trough_days"].median()
                    if n_events > 0 else np.nan,
                    "median_trough_to_recovery_days": qualified["trough_to_recovery_days"].median()
                    if n_events > 0 else np.nan,
                    "unrecovered_events": int((~qualified["recovered"]).sum())
                    if n_events > 0 else 0,
                }
            )

    return pd.DataFrame(rows)


def build_top_drawdowns(events: pd.DataFrame, top_n: int = 10) -> pd.DataFrame:
    if events.empty:
        return events

    out = (
        events.sort_values(["asset", "trough_drawdown"], ascending=[True, True])
        .groupby("asset", group_keys=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    return out


# ======================================================================================
# Figures
# ======================================================================================

def apply_hc_chart_format(ax: plt.Axes, title: str, ylabel: str | None = None) -> None:
    ax.set_title(title, fontsize=13, fontweight="bold", loc="left")
    if ylabel:
        ax.set_ylabel(ylabel)

    ax.grid(True, which="major", linewidth=0.6, alpha=0.28)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="both", labelsize=9)


def plot_equity_curves(equity: pd.DataFrame, outpath: Path, dpi: int) -> None:
    fig, ax = plt.subplots(figsize=(12.5, 7.0))

    for col in equity.columns:
        ax.plot(equity.index, equity[col], linewidth=1.8, label=f"{col} ({equity[col].iloc[-1]:.2f}x)")

    ax.set_yscale("log")
    apply_hc_chart_format(
        ax,
        title="Normalized equity curves — traditional indices versus BTC",
        ylabel="Equity multiple, log scale",
    )
    ax.legend(frameon=False, fontsize=9, loc="best")
    fig.tight_layout()
    fig.savefig(outpath, dpi=dpi)
    plt.close(fig)


def plot_drawdowns(drawdowns: pd.DataFrame, outpath: Path, dpi: int) -> None:
    fig, ax = plt.subplots(figsize=(12.5, 7.0))

    for col in drawdowns.columns:
        ax.plot(drawdowns.index, 100.0 * drawdowns[col], linewidth=1.5, label=col)

    apply_hc_chart_format(
        ax,
        title="Drawdown path — loss from previous high",
        ylabel="Drawdown (%)",
    )
    ax.axhline(0.0, linewidth=0.9)
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    fig.tight_layout()
    fig.savefig(outpath, dpi=dpi)
    plt.close(fig)


def plot_max_drawdown_bar(summary: pd.DataFrame, outpath: Path, dpi: int) -> None:
    data = summary[["asset", "max_drawdown"]].copy()
    data = data.sort_values("max_drawdown", ascending=True)

    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    ax.barh(data["asset"], 100.0 * data["max_drawdown"])

    for i, value in enumerate(data["max_drawdown"]):
        ax.text(
            100.0 * value,
            i,
            f" {100.0 * value:.1f}%",
            va="center",
            ha="left" if value > -0.15 else "right",
            fontsize=9,
        )

    apply_hc_chart_format(
        ax,
        title="Maximum drawdown by asset",
        ylabel=None,
    )
    ax.set_xlabel("Maximum drawdown (%)")
    fig.tight_layout()
    fig.savefig(outpath, dpi=dpi)
    plt.close(fig)


def plot_recurrence(
    recurrence: pd.DataFrame,
    outpath: Path,
    dpi: int,
    selected_threshold: float = -0.20,
) -> None:
    data = recurrence[recurrence["threshold"] == selected_threshold].copy()
    data = data.sort_values("episodes_per_10y", ascending=True)

    fig, ax = plt.subplots(figsize=(10.5, 5.8))
    ax.barh(data["asset"], data["episodes_per_10y"])

    for i, value in enumerate(data["episodes_per_10y"]):
        ax.text(value, i, f" {value:.1f}", va="center", ha="left", fontsize=9)

    apply_hc_chart_format(
        ax,
        title=f"Recurrence of drawdowns reaching at least {abs(selected_threshold):.0%}",
        ylabel=None,
    )
    ax.set_xlabel("Episodes per 10 years")
    fig.tight_layout()
    fig.savefig(outpath, dpi=dpi)
    plt.close(fig)


# ======================================================================================
# Report
# ======================================================================================

def format_summary_for_markdown(summary: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "Asset": summary["asset"],
            "Final equity": summary["final_equity"].map(lambda x: num(x, 2) + "x"),
            "CAGR": summary["cagr"].map(lambda x: pct(x, 1)),
            "Annual vol": summary["annual_vol"].map(lambda x: pct(x, 1)),
            "Max DD": summary["max_drawdown"].map(lambda x: pct(x, 1)),
            "Current DD": summary["current_drawdown"].map(lambda x: pct(x, 1)),
            "Time underwater": summary["time_underwater_pct"].map(lambda x: pct(x, 1)),
            "DD episodes": summary["drawdown_episodes"].astype(int).astype(str),
            "Median underwater days": summary["median_underwater_days"].map(lambda x: num(x, 0)),
        }
    )
    return out


def format_recurrence_for_markdown(recurrence: pd.DataFrame) -> pd.DataFrame:
    selected = recurrence[recurrence["threshold"].isin([-0.10, -0.20, -0.30, -0.50])].copy()

    out = pd.DataFrame(
        {
            "Asset": selected["asset"],
            "DD threshold": selected["threshold_label"],
            "Events": selected["n_events"].astype(int).astype(str),
            "Events / 10y": selected["episodes_per_10y"].map(lambda x: num(x, 2)),
            "Avg years between": selected["avg_years_between_events"].map(lambda x: num(x, 2)),
            "Days below threshold": selected["pct_days_below_threshold"].map(lambda x: pct(x, 1)),
            "Median underwater days": selected["median_underwater_days"].map(lambda x: num(x, 0)),
            "Max underwater days": selected["max_underwater_days"].map(lambda x: num(x, 0)),
            "Unrecovered": selected["unrecovered_events"].astype(int).astype(str),
        }
    )
    return out


def write_report(
    config: Config,
    metadata: pd.DataFrame,
    summary: pd.DataFrame,
    recurrence: pd.DataFrame,
    figures: dict[str, Path],
    outpath: Path,
) -> None:
    summary_md = markdown_table(format_summary_for_markdown(summary))
    recurrence_md = markdown_table(format_recurrence_for_markdown(recurrence))

    metadata_md = markdown_table(metadata)

    text = f"""# HilmarCorp — Newsletter #2 drawdown study

## Research question

Avoir raison à long terme ne suffit pas.  
The question is not only whether an asset has positive long-term performance.  
The question is whether the investor can survive the path: drawdown depth, time underwater,
recovery duration, and recurrence of severe losses.

## Sample

Start date: `{config.start_date}`  
End date: `{config.end_date or "latest available from Yahoo Finance"}`  
Calendar convention: calendar-day panel with forward-filled non-trading days for traditional indices.

## Data metadata

{metadata_md}

## Summary metrics

{summary_md}

## Drawdown recurrence

The table counts full peak-to-recovery episodes whose trough reached at least the stated threshold.
A drawdown episode of -55% is counted once in the >=10%, >=20%, >=30%, and >=50% buckets.

{recurrence_md}

## Generated figures

- Equity curves: `{figures["equity_curves"]}`
- Drawdown paths: `{figures["drawdowns"]}`
- Maximum drawdown bar chart: `{figures["max_drawdown_bar"]}`
- Drawdown recurrence chart: `{figures["recurrence"]}`

## Methodological limits

This is not an allocation recommendation.

Key limits:
- free Yahoo Finance data, not institutional vendor data;
- MSCI World is proxied by ETF data unless replaced;
- index series may be price-return rather than total-return;
- no transaction costs, taxes, slippage, custody constraints, or liquidity constraints;
- drawdown recurrence is path-dependent and sample-dependent;
- results should be interpreted as pedagogy and risk framing, not as a forecast.

## Newsletter angle

The institutional message is simple:

An asset can compound over the long term and still be difficult to hold.
For crypto assets, the issue is not only expected return.
It is the depth, duration, and recurrence of drawdowns.

That is why the allocation problem is not binary.
The relevant variable is exposure.
"""

    outpath.write_text(text, encoding="utf-8")


# ======================================================================================
# IO
# ======================================================================================

def save_outputs(
    config: Config,
    prices: pd.DataFrame,
    equity: pd.DataFrame,
    drawdowns: pd.DataFrame,
    events: pd.DataFrame,
    summary: pd.DataFrame,
    recurrence: pd.DataFrame,
    top_drawdowns: pd.DataFrame,
    metadata: pd.DataFrame,
) -> None:
    tables_dir = config.outdir / "tables"
    figures_dir = config.outdir / "figures"
    tables_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    prices.to_csv(tables_dir / "price_panel.csv", index_label="date")
    equity.to_csv(tables_dir / "equity_curves.csv", index_label="date")
    drawdowns.to_csv(tables_dir / "drawdowns.csv", index_label="date")
    events.to_csv(tables_dir / "drawdown_events.csv", index=False)
    summary.to_csv(tables_dir / "summary_metrics.csv", index=False)
    recurrence.to_csv(tables_dir / "drawdown_recurrence.csv", index=False)
    top_drawdowns.to_csv(tables_dir / "top_drawdowns_by_asset.csv", index=False)
    metadata.to_csv(tables_dir / "data_metadata.csv", index=False)

    figures = {
        "equity_curves": figures_dir / "equity_curves.png",
        "drawdowns": figures_dir / "drawdown_paths.png",
        "max_drawdown_bar": figures_dir / "max_drawdown_bar.png",
        "recurrence": figures_dir / "drawdown_recurrence_20pct.png",
    }

    plot_equity_curves(equity, figures["equity_curves"], config.figure_dpi)
    plot_drawdowns(drawdowns, figures["drawdowns"], config.figure_dpi)
    plot_max_drawdown_bar(summary, figures["max_drawdown_bar"], config.figure_dpi)
    plot_recurrence(recurrence, figures["recurrence"], config.figure_dpi, selected_threshold=-0.20)

    write_report(
        config=config,
        metadata=metadata,
        summary=summary,
        recurrence=recurrence,
        figures=figures,
        outpath=config.outdir / "report.md",
    )














# ======================================================================================
# FRENCH CLEAN VISUAL OVERRIDE
# ======================================================================================

from matplotlib.ticker import FuncFormatter, MaxNLocator


SC = {
    "btc": "#0B1F3A",        # deep navy
    "msci": "#2563EB",       # clean blue
    "spx": "#16A34A",        # clean green
    "cac": "#6B7280",        # neutral grey
    "text": "#111827",
    "muted": "#6B7280",
    "grid": "#E5E7EB",
    "paper": "#FFFFFF",
}

SC_ASSET_COLORS = {
    "BTC": SC["btc"],
    "MSCI World proxy": SC["msci"],
    "S&P 500": SC["spx"],
    "CAC 40": SC["cac"],
}

SC_ASSET_LABELS = {
    "BTC": "Bitcoin",
    "MSCI World proxy": "MSCI World approximé",
    "S&P 500": "S&P 500",
    "CAC 40": "CAC 40",
}


def sc_label(asset: str) -> str:
    return SC_ASSET_LABELS.get(asset, asset)


def sc_color(asset: str) -> str:
    return SC_ASSET_COLORS.get(asset, SC["text"])


def sc_setup() -> None:
    plt.rcParams.update(
        {
            "figure.facecolor": SC["paper"],
            "axes.facecolor": SC["paper"],
            "savefig.facecolor": SC["paper"],
            "axes.edgecolor": SC["grid"],
            "axes.labelcolor": SC["text"],
            "axes.titlecolor": SC["btc"],
            "xtick.color": SC["muted"],
            "ytick.color": SC["muted"],
            "grid.color": SC["grid"],
            "font.family": ["Helvetica Neue", "Arial", "DejaVu Sans", "sans-serif"],
            "font.size": 10,
            "axes.titlesize": 14,
            "axes.labelsize": 10,
            "legend.fontsize": 9,
        }
    )


def sc_pct_axis(x: float, _pos: object) -> str:
    return f"{x:.0f} %"


def sc_multiple_axis(x: float, _pos: object) -> str:
    if x >= 10:
        return f"{x:.0f}x"
    return f"{x:.1f}x"


def apply_sc_chart_format(
    ax: plt.Axes,
    title: str,
    ylabel: str | None = None,
    xlabel: str | None = None,
) -> None:
    ax.set_title(title, fontsize=14, fontweight="bold", loc="left", pad=14)

    if ylabel:
        ax.set_ylabel(ylabel, labelpad=9)

    if xlabel:
        ax.set_xlabel(xlabel, labelpad=8)

    ax.grid(True, which="major", axis="both", alpha=0.85, linewidth=0.75)
    ax.grid(True, which="minor", axis="y", alpha=0.20, linewidth=0.45)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color(SC["grid"])
    ax.spines["bottom"].set_color(SC["grid"])

    ax.tick_params(axis="both", labelsize=9, length=0)


def sc_save(fig: plt.Figure, outpath: Path, dpi: int) -> None:
    fig.tight_layout()
    fig.savefig(
        outpath,
        dpi=dpi,
        bbox_inches="tight",
        facecolor=SC["paper"],
        edgecolor="none",
    )
    plt.close(fig)


def plot_equity_curves(equity: pd.DataFrame, outpath: Path, dpi: int) -> None:
    sc_setup()

    fig, ax = plt.subplots(figsize=(13.2, 7.0))

    for asset in equity.columns:
        s = equity[asset].replace([np.inf, -np.inf], np.nan).dropna()

        ax.plot(
            s.index,
            s,
            color=sc_color(asset),
            linewidth=2.75 if asset == "BTC" else 2.15,
            linestyle="-",
            alpha=1.0,
            label=f"{sc_label(asset)} ({s.iloc[-1]:.2f}x)",
        )

    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(sc_multiple_axis))

    apply_sc_chart_format(
        ax,
        title="Performance cumulée depuis 2017",
        ylabel="Capital initial = 1, échelle logarithmique",
    )

    ax.legend(
        frameon=False,
        loc="upper left",
        ncol=2,
        handlelength=3.0,
        columnspacing=1.8,
    )

    sc_save(fig, outpath, dpi)


def plot_drawdowns(drawdowns: pd.DataFrame, outpath: Path, dpi: int) -> None:
    sc_setup()

    fig, ax = plt.subplots(figsize=(13.2, 7.0))

    dd = 100.0 * drawdowns.copy()
    ymin = min(-5.0, float(dd.min().min()) * 1.08)

    # Very light stress bands.
    ax.axhspan(ymin, -70, color=SC["btc"], alpha=0.030, linewidth=0)
    ax.axhspan(-70, -50, color=SC["btc"], alpha=0.020, linewidth=0)
    ax.axhspan(-50, -20, color=SC["btc"], alpha=0.012, linewidth=0)

    for threshold in [-20, -50, -70]:
        if ymin <= threshold:
            ax.axhline(
                threshold,
                color=SC["grid"],
                linewidth=0.95,
                linestyle="--",
                alpha=1.0,
            )
            ax.text(
                dd.index.min(),
                threshold,
                f" {threshold} %",
                va="bottom",
                ha="left",
                fontsize=8.3,
                color=SC["muted"],
            )

    for asset in dd.columns:
        s = dd[asset].replace([np.inf, -np.inf], np.nan).dropna()

        ax.plot(
            s.index,
            s,
            color=sc_color(asset),
            linewidth=2.70 if asset == "BTC" else 2.05,
            linestyle="-",
            alpha=1.0,
            label=sc_label(asset),
        )

    ax.axhline(0.0, color=SC["text"], linewidth=0.95)
    ax.set_ylim(ymin, 3.0)
    ax.yaxis.set_major_formatter(FuncFormatter(sc_pct_axis))

    apply_sc_chart_format(
        ax,
        title="Baisse depuis les précédents plus hauts",
        ylabel="Baisse depuis le dernier plus haut",
    )

    ax.legend(
        frameon=False,
        loc="lower left",
        ncol=4,
        handlelength=3.0,
        columnspacing=1.4,
    )

    sc_save(fig, outpath, dpi)


def plot_max_drawdown_bar(summary: pd.DataFrame, outpath: Path, dpi: int) -> None:
    sc_setup()

    data = summary[["asset", "max_drawdown"]].copy()
    data["asset_label"] = data["asset"].map(sc_label)
    data["max_drawdown_abs"] = -100.0 * data["max_drawdown"]
    data = data.sort_values("max_drawdown_abs", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(11.2, 5.8))

    bars = ax.barh(
        data["asset_label"],
        data["max_drawdown_abs"],
        color=[sc_color(asset) for asset in data["asset"]],
        height=0.58,
        alpha=0.98,
    )

    xmax = max(float(data["max_drawdown_abs"].max()), 1.0)
    ax.set_xlim(0.0, xmax * 1.16)
    ax.xaxis.set_major_formatter(FuncFormatter(sc_pct_axis))
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6))

    for bar, value in zip(bars, data["max_drawdown_abs"]):
        ax.text(
            value + xmax * 0.016,
            bar.get_y() + bar.get_height() / 2.0,
            f"{value:.1f} %",
            va="center",
            ha="left",
            fontsize=9.0,
            fontweight="bold",
            color=SC["text"],
        )

    apply_sc_chart_format(
        ax,
        title="Perte maximale observée",
        xlabel="Perte maximale depuis un plus haut",
    )

    sc_save(fig, outpath, dpi)


def plot_recurrence(
    recurrence: pd.DataFrame,
    outpath: Path,
    dpi: int,
    selected_threshold: float = -0.20,
) -> None:
    sc_setup()

    data = recurrence[recurrence["threshold"] == selected_threshold].copy()
    data["asset_label"] = data["asset"].map(sc_label)
    data = data.sort_values("episodes_per_10y", ascending=True).reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(11.2, 5.8))

    bars = ax.barh(
        data["asset_label"],
        data["episodes_per_10y"],
        color=[sc_color(asset) for asset in data["asset"]],
        height=0.58,
        alpha=0.98,
    )

    xmax = max(float(data["episodes_per_10y"].max()), 1.0)
    ax.set_xlim(0.0, xmax * 1.20)
    ax.xaxis.set_major_locator(MaxNLocator(nbins=6))

    for bar, value in zip(bars, data["episodes_per_10y"]):
        ax.text(
            value + xmax * 0.018,
            bar.get_y() + bar.get_height() / 2.0,
            f"{value:.1f}",
            va="center",
            ha="left",
            fontsize=9.0,
            fontweight="bold",
            color=SC["text"],
        )

    apply_sc_chart_format(
        ax,
        title=f"Fréquence des baisses d’au moins {abs(selected_threshold):.0%}",
        xlabel="Nombre d’épisodes rapporté à dix ans",
    )

    sc_save(fig, outpath, dpi)


# ======================================================================================
# CLI / main
# ======================================================================================

def parse_args(argv: list[str]) -> Config:
    parser = argparse.ArgumentParser(
        description="HilmarCorp Newsletter #2 drawdown and recurrence study."
    )

    parser.add_argument(
        "--start",
        type=str,
        default="2017-08-17",
        help="Start date, YYYY-MM-DD. Default aligns with previous BTC study.",
    )
    parser.add_argument(
        "--end",
        type=str,
        default=None,
        help="End date, YYYY-MM-DD. Default uses latest available data.",
    )
    parser.add_argument(
        "--outdir",
        type=str,
        default="outputs/newsletter_02_drawdowns",
        help="Output directory.",
    )
    parser.add_argument(
        "--min-observations",
        type=int,
        default=500,
        help="Minimum required observations per asset after download.",
    )

    args = parser.parse_args(argv)

    return Config(
        start_date=args.start,
        end_date=args.end,
        outdir=Path(args.outdir),
        min_observations=args.min_observations,
    )


def main(argv: list[str] | None = None) -> int:
    setup_logging()

    config = parse_args(argv or sys.argv[1:])
    config.outdir.mkdir(parents=True, exist_ok=True)

    logging.info("Starting HilmarCorp Newsletter #2 drawdown study")
    logging.info("Output directory: %s", config.outdir)

    prices, metadata = build_price_panel(config)
    equity = compute_equity(prices)
    drawdowns = compute_drawdowns(equity)
    events = build_all_events(equity)

    summary = build_summary_metrics(
        prices=prices,
        equity=equity,
        drawdowns=drawdowns,
        events=events,
        annualization_days=config.annualization_days,
    )

    recurrence = build_recurrence_table(
        drawdowns=drawdowns,
        events=events,
        thresholds=config.thresholds,
    )

    top_drawdowns = build_top_drawdowns(events, top_n=10)

    save_outputs(
        config=config,
        prices=prices,
        equity=equity,
        drawdowns=drawdowns,
        events=events,
        summary=summary,
        recurrence=recurrence,
        top_drawdowns=top_drawdowns,
        metadata=metadata,
    )

    logging.info("Done.")
    logging.info("Main report: %s", config.outdir / "report.md")
    logging.info("Summary:     %s", config.outdir / "tables" / "summary_metrics.csv")
    logging.info("Recurrence:  %s", config.outdir / "tables" / "drawdown_recurrence.csv")
    logging.info("Figures:     %s", config.outdir / "figures")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())