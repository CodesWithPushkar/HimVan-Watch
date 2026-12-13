# HimVan Watch — Evaluation Report

**Generated UTC:** 2026-12-13T11:05:41.819734+00:00

## 1. Operational & Alert Metrics
- **Tracked Fire Events:** 4 (Active: 2, Extinct: 1)
- **Degradation Candidates:** 16
- **Total Alerts:** 21 | **Alerts per Ranger:** 10.5
- **Field Verdicts:** 2 | **Field Precision (Verified True):** 0.5
- **Median Acknowledgement Time:** 4.0 h

## 2. Fire Spread Calibration (M2)
- **Extinct Fires Evaluated:** 0 (Refit threshold: 10)
- **Mean IoU:** N/A | **Refit Applied:** False

## 3. Model Registry (Champion vs Challenger)
| Model | Version | Status | Metrics |
|---|---|---|---|
| `degradation_cls` | `deg_20261213110540631076_chall` | **retired** | `{'precision': 0.7568, 'recall': 0.9333, 'f1': 0.8358, 'precision_at_10': 0.6, 'brier_score': 0.2237, 'train_rows': 121, 'test_rows': 41}` |
| `degradation_cls` | `deg_20261213110540598071_chall` | **champion** | `{'precision': 0.7568, 'recall': 0.9333, 'f1': 0.8358, 'precision_at_10': 0.6, 'brier_score': 0.2237, 'train_rows': 121, 'test_rows': 41}` |
| `degradation_cls` | `deg_20261213110536669373_champ` | **retired** | `{'precision': 0.7568, 'recall': 0.9333, 'f1': 0.8358, 'precision_at_10': 0.6, 'brier_score': 0.2237, 'train_rows': 121, 'test_rows': 41}` |
| `fire_risk` | `v1_202612131105` | **champion** | `{'roc_auc': 0.7368, 'pr_auc': 0.778, 'brier_score': 0.2024, 'capture_at_top10pct': 0.1486, 'baseline_fwi_capture_top10pct': 0.1377, 'baseline_clim_brier': 0.2705, 'spatial_block_cv_auc': 0.8521, 'uncertainty_halfwidth': 0.25, 'test_rows': 909}` |

## 4. Honest Limitations
- Demo evaluation runs on replayed/seeded Uttarakhand data until live satellite + ranger verdicts accumulate.
- Spread forecasts remain scenario estimates until calibrated on ≥ 10 local extinct fires.
