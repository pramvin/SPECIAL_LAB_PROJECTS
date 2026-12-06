# Earnings Random Forest

## What this model does

This is a trained Random Forest **regressor**. Given the 12 feature values below, it estimates `answer_return_pct` from the supplied earnings table. The exact return horizon represented by that column was not documented.

## Model settings

- 100 trees
- Maximum tree depth: 20
- Minimum samples per leaf: 20
- Trained with scikit-learn 1.9.1

## Evaluation

Rows were split by event date, not randomly:

| Use | Period | Rows |
|---|---:|---:|
| Training | 2021–2024 | 3,679 |
| Parameter selection | 2025 | 1,238 |
| Final model fit | 2021–2025 | 4,917 |
| Held-out test | 2026 | 1,220 |

| Metric on 2026 test | Random Forest | Mean baseline |
|---|---:|---:|
| Mean absolute error | 5.323 percentage points | 5.244 |
| Root mean squared error | 7.272 | 7.142 |
| R² | −0.045 | −0.008 |
| Directional accuracy | 53.4% | 55.7% |

The Random Forest did **not** outperform the baseline on the 2026 test data.

## Inputs, in required order

1. `ret_5d`
2. `ret_20d`
3. `ret_60d`
4. `ret_126d`
5. `above_sma50`
6. `above_sma200`
7. `atr_pct`
8. `vol_ratio`
9. `dollar_vol`
10. `eps_estimate`
11. `prev_surprise_pct`
12. `avg_surprise_pct_4`

Ticker and date fields are not model inputs.

## Important limitations

- The supplied data covers 311 tickers, not all 503 S&P 500 constituents.
- The target's exact return period is unknown.
- Feature availability at prediction time was not audited, so possible data leakage cannot be ruled out.
- This is an exploratory test, not evidence of a usable trading edge.

## Files

- [Trained model](./earnings_random_forest.joblib) — load with Python and joblib; it is not readable as plain text.
- [Detailed results](./earnings_random_forest_results.json)
