# HilmarCorp — Newsletter #2 drawdown study

## Research question

Avoir raison à long terme ne suffit pas.  
The question is not only whether an asset has positive long-term performance.  
The question is whether the investor can survive the path: drawdown depth, time underwater,
recovery duration, and recurrence of severe losses.

## Sample

Start date: `2017-08-17`  
End date: `latest available from Yahoo Finance`  
Calendar convention: calendar-day panel with forward-filled non-trading days for traditional indices.

## Data metadata

| asset | chosen_ticker | first_date | last_date | observations | note |
| --- | --- | --- | --- | --- | --- |
| BTC | BTC-USD | 2017-08-17 | 2026-06-28 | 3238 | Bitcoin spot proxy from Yahoo Finance. |
| MSCI World proxy | URTH | 2017-08-17 | 2026-06-26 | 2226 | MSCI World proxied by ETF data. Replace with official MSCI data if available. |
| S&P 500 | ^GSPC | 2017-08-17 | 2026-06-26 | 2226 | S&P 500 price index by default; SPY ETF fallback. |
| CAC 40 | ^FCHI | 2017-08-17 | 2026-06-26 | 2266 | CAC 40 price index. |

## Summary metrics

| Asset | Final equity | CAGR | Annual vol | Max DD | Current DD | Time underwater | DD episodes | Median underwater days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BTC | 13.71x | 34.4% | 66.8% | -83.4% | -52.4% | 96.6% | 49 | 4 |
| MSCI World proxy | 2.85x | 12.6% | 17.9% | -34.0% | -3.6% | 85.0% | 152 | 4 |
| S&P 500 | 3.03x | 13.3% | 18.9% | -33.9% | -3.4% | 85.1% | 152 | 4 |
| CAC 40 | 1.63x | 5.7% | 18.1% | -38.6% | -2.7% | 93.1% | 63 | 4 |

## Drawdown recurrence

The table counts full peak-to-recovery episodes whose trough reached at least the stated threshold.
A drawdown episode of -55% is counted once in the >=10%, >=20%, >=30%, and >=50% buckets.

| Asset | DD threshold | Events | Events / 10y | Avg years between | Days below threshold | Median underwater days | Max underwater days | Unrecovered |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BTC | >=10% | 15 | 16.93 | 0.59 | 81.3% | 40 | 1079 | 1 |
| BTC | >=20% | 10 | 11.28 | 0.89 | 71.7% | 152 | 1079 | 1 |
| BTC | >=30% | 5 | 5.64 | 1.77 | 63.5% | 264 | 1079 | 1 |
| BTC | >=50% | 4 | 4.51 | 2.22 | 41.0% | 555 | 1079 | 1 |
| MSCI World proxy | >=10% | 4 | 4.51 | 2.22 | 18.7% | 326 | 713 | 0 |
| MSCI World proxy | >=20% | 2 | 2.26 | 4.43 | 3.2% | 453 | 713 | 0 |
| MSCI World proxy | >=30% | 1 | 1.13 | 8.86 | 0.2% | 193 | 193 | 0 |
| MSCI World proxy | >=50% | 0 | 0.00 | n/a | 0.0% | n/a | n/a | 0 |
| S&P 500 | >=10% | 5 | 5.64 | 1.77 | 19.4% | 207 | 745 | 0 |
| S&P 500 | >=20% | 2 | 2.26 | 4.43 | 3.0% | 462 | 745 | 0 |
| S&P 500 | >=30% | 1 | 1.13 | 8.86 | 0.1% | 180 | 180 | 0 |
| S&P 500 | >=50% | 0 | 0.00 | n/a | 0.0% | n/a | n/a | 0 |
| CAC 40 | >=10% | 6 | 6.77 | 1.48 | 23.6% | 436 | 523 | 1 |
| CAC 40 | >=20% | 2 | 2.26 | 4.43 | 4.6% | 436 | 460 | 0 |
| CAC 40 | >=30% | 1 | 1.13 | 8.86 | 0.7% | 411 | 411 | 0 |
| CAC 40 | >=50% | 0 | 0.00 | n/a | 0.0% | n/a | n/a | 0 |

## Generated figures

- Equity curves: `outputs/newsletter_02_drawdowns/figures/equity_curves.png`
- Drawdown paths: `outputs/newsletter_02_drawdowns/figures/drawdown_paths.png`
- Maximum drawdown bar chart: `outputs/newsletter_02_drawdowns/figures/max_drawdown_bar.png`
- Drawdown recurrence chart: `outputs/newsletter_02_drawdowns/figures/drawdown_recurrence_20pct.png`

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
