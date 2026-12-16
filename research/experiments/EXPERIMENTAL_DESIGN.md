# Experimental Design

## Problem statement
Detect and classify abnormal PV operating conditions from electrical
time-series using machine learning, while honestly distinguishing known faults
from unknown anomalies and never mislabelling simulated data as live.

## Research objectives
1. Compare traditional ML vs deep learning vs anomaly detection on identical
   leakage-safe splits.
2. Quantify the contribution of signal-processing feature families.
3. Assess generalization across independent PV datasets.
4. Measure inference latency for real-time viability.
5. Provide interpretable explanations without claiming causation.

## Hypotheses
- H1: Tree ensembles (RF/XGBoost) match or exceed deep models on tabular
  features when labelled windows are modest in count.
- H2: Electrical features (deviations, irradiance-normalised power) carry
  disproportionate discriminative power.
- H3: Anomaly detectors provide a useful UNKNOWN backstop for unseen faults.
- H4: Inference latency stays below 50 ms for traditional models, enabling
  real-time monitoring.

## Methodology
- **Data**: authentic research datasets + labelled synthetic for development.
- **Preprocessing**: IQR outlier removal, median imputation (train stats),
  z-normalisation (train stats), group-aware windowing.
- **Features**: 123/window = statistical(55) + frequency(35) + wavelet(20) +
  electrical(13).
- **Split**: GroupShuffleSplit on experiment_id, test_size=0.25, no group
  overlap (asserted).
- **Training**: class weighting / balanced sample weights; documented
  hyperparameters.
- **Evaluation**: accuracy, macro/weighted precision-recall-F1, confusion
  matrix, ROC-AUC (macro OVR), PR-AUC, FPR, FNR, inference latency.

## Verified results (synthetic development data)
See README "Verified results" table. Reproduce with:
```
PYTHONPATH=. python -m scripts.train --dataset synthetic-pv-dev \
  --models random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder
```

## Limitations
- Synthetic results are development-only and not generalization claims.
- Deep models (CNN/LSTM) require TensorFlow/Keras; a documented fallback is
  used when unavailable.
- Independent-dataset generalization requires the manually-downloaded
  research datasets.
- SHAP requires the `shap` package; a model-native fallback is used otherwise.

## Future scope
- Online / incremental learning for drift.
- Transfer learning across PV plants.
- Hardware-in-the-loop validation with ESP32 + educational panel.
- Automated retraining triggers on distribution drift.
