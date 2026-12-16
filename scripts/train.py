"""CLI: load dataset -> features -> leakage-safe split -> train -> evaluate -> register.

Usage:
    python -m scripts.train --dataset synthetic-pv-dev --models random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder
    python -m scripts.train --dataset gpvs-faults --path /data/raw/GPVSFaults.mat --models random_forest
"""

from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

from ml.datasets.loaders import get_loader
from ml.datasets.quality import assess_quality
from ml.feature_extraction.pipeline import FeatureConfig, extract_features
from ml.training import leakage_safe_split, train_model, SUPPORTED_MODELS
from ml.evaluation import evaluate_classification, evaluate_anomaly
from ml.model_registry import ModelRegistry


def parse_args():
    p = argparse.ArgumentParser(description="Train PV fault classifiers")
    p.add_argument("--dataset", required=True, help="dataset_id (see ml.datasets.loaders.list_loaders)")
    p.add_argument("--path", default=None, help="path to dataset file/dir (required for real datasets)")
    p.add_argument("--models", default="random_forest,xgboost,svm,gradient_boosting,isolation_forest,autoencoder",
                   help="comma-separated model names")
    p.add_argument("--artifact-dir", default=os.environ.get("MODEL_ARTIFACT_DIR", "./ml/model_registry/artifacts"))
    p.add_argument("--window-samples", type=int, default=60)
    p.add_argument("--step-samples", type=int, default=30)
    p.add_argument("--sampling-period-s", type=float, default=60.0)
    p.add_argument("--test-size", type=float, default=0.25)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--report-out", default=None, help="write JSON evaluation report here")
    return p.parse_args()


def main():
    args = parse_args()
    loader = get_loader(args.dataset, path=args.path)
    result = loader.load_result()
    df = result.data
    prov = result.provenance

    print(f"Loaded {prov.dataset_id}: {len(df)} records, source={prov.measurement_source}")
    qr = assess_quality(df, prov)
    print(f"Quality: {json.dumps(qr.to_dict(), indent=2)}")

    cfg = FeatureConfig(sampling_period_s=args.sampling_period_s)
    cfg.window.window_samples = args.window_samples
    cfg.window.step_samples = args.step_samples

    features_df, labels, exp_ids = extract_features(df, cfg)
    print(f"Extracted {features_df.shape} feature matrix for {len(exp_ids)} windows")

    try:
        split = leakage_safe_split(features_df, labels, exp_ids, test_size=args.test_size,
                                   random_state=args.seed)
    except ValueError as e:
        print(f"Cannot split: {e}", file=sys.stderr)
        sys.exit(2)

    registry = ModelRegistry(args.artifact_dir)
    reports = []
    model_names = [m.strip() for m in args.models.split(",") if m.strip()]
    for name in model_names:
        if name not in SUPPORTED_MODELS:
            print(f"  ! unknown model '{name}', skipping")
            continue
        try:
            print(f"Training {name} ...")
            model = train_model(name, split, None, features_df.columns.tolist())
            if model.kind == "anomaly":
                rep = evaluate_anomaly(model, split.X_test, split.y_test, name)
            else:
                rep = evaluate_classification(model, split.X_test, None, split.y_test, name)
            print(f"  {name}: acc={rep.accuracy:.3f} f1_macro={rep.f1_macro:.3f} latency={rep.inference_latency_ms:.2f}ms")
            rec = registry.register(model=model, training_dataset=prov.dataset_id, cfg=cfg,
                                    validation_perf=rep.to_dict(), independent_perf={}, status="validated",
                                    notes=f"Trained on {prov.measurement_source} data ({prov.dataset_id}).")
            reports.append({"model_name": name, "version": rec.version, **rep.to_dict()})
        except Exception as e:
            print(f"  ! {name} failed: {e}", file=sys.stderr)
            reports.append({"model_name": name, "error": str(e)})

    best = registry.best_model(metric="f1_macro")
    print("\n=== Model comparison ===")
    for r in reports:
        if "error" in r:
            print(f"  {r['model_name']}: ERROR {r['error']}")
        else:
            print(f"  {r['model_name']}@{r['version']}: acc={r['accuracy']:.3f} f1_macro={r['f1_macro']:.3f} fpr={r['false_positive_rate']:.3f}")
    if best:
        print(f"\nBest model by f1_macro: {best.model_name}@{best.version}")

    if args.report_out:
        os.makedirs(os.path.dirname(args.report_out) or ".", exist_ok=True)
        with open(args.report_out, "w") as f:
            json.dump({"dataset": prov.dataset_id, "n_records": len(df),
                       "n_windows": len(exp_ids), "reports": reports}, f, indent=2)
        print(f"Report written to {args.report_out}")


if __name__ == "__main__":
    main()
