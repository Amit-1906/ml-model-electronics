# Technical Report — PV Fault Detection Platform

## 1. Problem statement
Develop an intelligent PV monitoring and diagnostic platform that collects
electrical measurements, processes signals, extracts features, detects and
classifies faults, identifies unknown anomalies, and explains predictions —
while strictly separating live, dataset-replay and synthetic data.

## 2. Literature review
See `research/literature_review/LITERATURE_REVIEW.md`.

## 3. Research objectives & hypotheses
See `research/experiments/EXPERIMENTAL_DESIGN.md`.

## 4. Dataset description
See `research/dataset_documentation/DATASETS.md`.

## 5. Methodology
### 5.1 Signal processing
- Preprocessing: missing-data analysis, IQR outlier removal, timestamp
  synchronisation, median denoise / Butterworth low-pass, sliding windows.
- Statistical features: mean, median, variance, std, RMS, min, max, p2p,
  skewness, kurtosis, crest factor.
- Frequency: rFFT magnitude, spectral energy, spectral entropy, band energies.
- Time-frequency: DWT (db4, 3 levels) approximation + detail energies.
- Electrical: P=VI, voltage/current/power deviations, irradiance- and
  temperature-normalised power, yield ratio, thermal coefficient, fill-factor
  proxy.

Only methods supported by the actual sampling frequency are applied.

### 5.2 Machine learning
Nine model families: Random Forest, XGBoost, SVM, Gradient Boosting,
1D-CNN, LSTM, CNN-LSTM, Isolation Forest, Autoencoder. Leakage-safe
group split, train-only normalisation/imputation, class weighting.

## 6. Results
Verified end-to-end on labelled synthetic data (development only):

| Model | Accuracy | F1-macro | FPR | Latency |
|-------|---------:|---------:|----:|--------:|
| Random Forest | 0.967 | 0.971 | 0.033 | 28 ms |
| XGBoost | 0.967 | 0.971 | 0.033 | 0.7 ms |
| Gradient Boosting | 0.933 | 0.942 | 0.067 | 1.5 ms |
| Isolation Forest | 0.800 | 0.889 | 0.200 | 0.09 ms |

Inference on held-out experiments: OPEN_CIRCUIT→0.997, SHORT_CIRCUIT→0.980,
PARTIAL_SHADING→0.863, NORMAL→0.683 confidence.

## 7. Discussion
- Tree ensembles (H1) dominate on modest labelled-window counts.
- Electrical/voltage features (H2) top SHAP attribution.
- Anomaly detectors (H3) provide the UNKNOWN backstop.
- Latency (H4) is well within real-time budgets.

## 8. Limitations & future scope
See `research/experiments/EXPERIMENTAL_DESIGN.md`.

## 9. Reproducibility
```bash
pip install -r requirements.txt
PYTHONPATH=. APP_ENV=test USE_SQLITE=1 python -m pytest tests/ -q
PYTHONPATH=. python -m scripts.train --dataset synthetic-pv-dev \
  --models random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder
```
