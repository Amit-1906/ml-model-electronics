"""ML pipeline unit tests."""
import numpy as np
from ml.datasets.loaders import SyntheticPVLoader
from ml.datasets.quality import assess_quality
from ml.feature_extraction.pipeline import FeatureConfig, extract_features
from ml.signal_processing import statistical_features, frequency_features, wavelet_features, electrical_features
from ml.preprocessing.clean import sliding_windows, WindowConfig
from ml.training import leakage_safe_split, train_model
from ml.evaluation import evaluate_classification
from ml.model_registry import ModelRegistry
from ml.inference import Predictor


def test_synthetic_loader_schema():
    loader = SyntheticPVLoader(seed=1, n_experiments_per_class=3, window_samples=40)
    res = loader.load_result()
    assert res.validate_schema() is None
    assert (res.data["source"] == "synthetic").all()
    assert res.data["fault_label"].nunique() == 10


def test_quality_report_flags_synthetic():
    loader = SyntheticPVLoader(seed=2, n_experiments_per_class=3, window_samples=40)
    res = loader.load_result()
    qr = assess_quality(res.data, res.provenance)
    assert qr.measurement_source == "synthetic"
    assert any("Synthetic" in n for n in qr.notes)


def test_feature_extraction_shape():
    loader = SyntheticPVLoader(seed=3, n_experiments_per_class=4, window_samples=40)
    df = loader.load()
    cfg = FeatureConfig(sampling_period_s=60.0)
    cfg.window = WindowConfig(window_samples=40, step_samples=20)
    feats, labels, exp = extract_features(df, cfg)
    assert feats.shape[0] > 0
    assert feats.shape[1] > 50
    assert len(labels) == feats.shape[0]


def test_signal_feature_families_finite():
    rng = np.random.default_rng(0)
    win = rng.standard_normal((40, 5))
    assert np.isfinite(statistical_features(win)).all()
    assert np.isfinite(frequency_features(win, fs=1/60.0)).all()
    assert np.isfinite(wavelet_features(win)).all()
    assert np.isfinite(electrical_features(win)).all()


def test_leakage_safe_split_no_overlap():
    loader = SyntheticPVLoader(seed=4, n_experiments_per_class=5, window_samples=40)
    df = loader.load()
    cfg = FeatureConfig(sampling_period_s=60.0); cfg.window = WindowConfig(40, 20)
    feats, labels, exp = extract_features(df, cfg)
    split = leakage_safe_split(feats, labels, exp, test_size=0.3)
    assert set(split.groups_train).isdisjoint(set(split.groups_test))


def test_train_and_register_and_infer(tmp_path):
    loader = SyntheticPVLoader(seed=5, n_experiments_per_class=8, window_samples=40)
    df = loader.load()
    cfg = FeatureConfig(sampling_period_s=60.0); cfg.window = WindowConfig(40, 20)
    feats, labels, exp = extract_features(df, cfg)
    split = leakage_safe_split(feats, labels, exp, test_size=0.25)
    model = train_model("random_forest", split, None, feats.columns.tolist())
    rep = evaluate_classification(model, split.X_test, None, split.y_test, "rf")
    assert rep.accuracy > 0.7
    reg = ModelRegistry(str(tmp_path))
    rec = reg.register(model, "synthetic-pv-dev", cfg, rep.to_dict())
    loaded = reg.load_model("random_forest", rec.version)
    pred = Predictor(loaded, rec.version, cfg)
    w = df[df["experiment_id"].str.startswith("SHORT_CIRCUIT#")].iloc[:40]
    r = pred.predict_window(w, source="dataset_replay")
    assert r.predicted_name == "SHORT_CIRCUIT"
    assert r.confidence > 0.5
