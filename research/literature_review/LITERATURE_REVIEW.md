# Literature Review

## Context
Photovoltaic (PV) fault detection has matured from threshold-based monitoring
toward data-driven machine learning. This review summarises the dominant
approaches and motivates the design choices in this platform.

## Signal-based diagnostics
Electrical signals (voltage, current, power) carry fault signatures:
- **Open-circuit faults** collapse current while voltage remains high.
- **Short-circuit faults** collapse voltage while current remains elevated.
- **Partial shading** produces multi-modal I-V behaviour and stepwise current dips.
- **Soiling** attenuates output proportionally to irradiance with a slow trend.
- **Degradation** (PID, encapsulant browning) reduces efficiency progressively.

Time-domain statistics (RMS, crest factor, skewness, kurtosis), frequency-domain
features (FFT, PSD) and time-frequency features (DWT) are widely used
descriptors (PyWavelets for DWT; SciPy for FFT/PSD).

## Machine learning approaches
- **Traditional**: Random Forest, Gradient Boosting / XGBoost, SVM — strong
  tabular-feature baselines with interpretable feature importance.
- **Deep learning**: 1D-CNN, LSTM, CNN-LSTM — learn directly from raw windows,
  useful when labelled windows are abundant.
- **Anomaly detection**: Isolation Forest, Autoencoder — identify unknown /
  out-of-distribution behaviour without requiring exhaustive fault labelling.

## Evaluation integrity
Common pitfalls avoided here:
- **Data leakage**: windows from the same recording/experiment split across
  train and test. We split by `experiment_id` using GroupShuffleSplit.
- **Normalisation leakage**: statistics fit on training data only.
- **Test-set tuning**: the test set is never used for hyperparameter selection.
- **Hardcoded metrics**: all metrics are computed from actual evaluation runs.

## Explainability
SHAP provides feature attribution for tree/linear models. We explicitly state
that feature importance reflects statistical relevance, not physical causation.

## Identified gaps addressed by this platform
1. Reproducible comparison of traditional, deep and anomaly models under one
   protocol.
2. Clear separation of live, dataset-replay and synthetic data.
3. A distinct UNKNOWN state for low-confidence predictions.
4. Conservative alerting that never auto-controls electrical equipment.
