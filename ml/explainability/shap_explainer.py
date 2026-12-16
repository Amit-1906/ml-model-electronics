"""SHAP-based explainability.

Provides global feature importance and per-prediction feature contributions
for tree-based / linear models (SHAP KernelExplainer for others on a small
background sample). The module is defensive: SHAP is optional and will degrade
gracefully if the library or a model type is unsupported.

IMPORTANT: feature importance establishes statistical relevance, NOT physical
causation. Callers must phrase explanations accordingly.
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np


def _is_tree_model(estimator) -> bool:
    cls = type(estimator).__name__.lower()
    return any(k in cls for k in ["randomforest", "xgboost", "xgb", "gradientboosting", "extratrees", "lgbm"])


def explain_model(model, X_train: np.ndarray, X_explain: np.ndarray,
                  feature_names: List[str], max_samples: int = 200) -> Dict:
    """Global feature importance summary."""
    X_bg = X_train[: min(max_samples, len(X_train))]
    X_ex = X_explain[: min(max_samples, len(X_explain))]
    try:
        import shap
    except Exception:
        return {"feature_importance": _fallback_importance(model, X_ex, feature_names),
                "method": "model-native (shap unavailable)", "note": "shap not installed"}

    if _is_tree_model(model.estimator):
        try:
            explainer = shap.TreeExplainer(model.estimator)
            shap_values = explainer.shap_values(X_ex)
            if isinstance(shap_values, list):
                sv = np.mean([np.abs(s) for s in shap_values], axis=0)
            else:
                sv = np.abs(shap_values)
            if sv.ndim == 3:
                sv = sv.mean(axis=2)
            mean_abs = sv.mean(axis=0)
            method = "shap.TreeExplainer"
        except Exception as e:
            return {"feature_importance": _fallback_importance(model, X_ex, feature_names),
                    "method": "model-native fallback", "note": f"TreeExplainer failed: {e}"}
    else:
        try:
            explainer = shap.LinearExplainer(model.estimator, X_bg) if hasattr(model.estimator, "coef_") else shap.KernelExplainer(model.estimator.predict, X_bg)
            shap_values = explainer.shap_values(X_ex)
            sv = np.abs(np.asarray(shap_values))
            if sv.ndim == 3:
                sv = sv.mean(axis=2)
            mean_abs = sv.mean(axis=0)
            method = type(explainer).__name__
        except Exception as e:
            return {"feature_importance": _fallback_importance(model, X_ex, feature_names),
                    "method": "model-native fallback", "note": f"shap failed: {e}"}

    importance = {feature_names[i]: float(mean_abs[i]) for i in range(min(len(feature_names), len(mean_abs)))}
    importance = dict(sorted(importance.items(), key=lambda kv: kv[1], reverse=True))
    return {"feature_importance": importance, "method": method,
            "note": "Feature importance reflects statistical relevance, not physical causation."}


def explain_prediction(model, X_row: np.ndarray, feature_names: List[str],
                       X_background: Optional[np.ndarray] = None) -> Dict:
    """Per-prediction feature contributions for a single sample."""
    try:
        import shap
    except Exception:
        return {"contributions": {}, "method": "unavailable"}
    X_bg = X_background[:100] if X_background is not None and len(X_background) else np.zeros((1, X_row.shape[0]))
    try:
        if _is_tree_model(model.estimator):
            explainer = shap.TreeExplainer(model.estimator)
            sv = explainer.shap_values(X_row.reshape(1, -1))
            sv = np.asarray(sv)
            if sv.ndim == 3:
                sv = sv[:, :, 0]
            elif isinstance(sv, list):
                sv = np.asarray(sv[0])
        else:
            explainer = shap.KernelExplainer(model.estimator.predict, X_bg)
            sv = explainer.shap_values(X_row.reshape(1, -1))
            sv = np.asarray(sv)
        contributions = {feature_names[i]: float(sv[0, i]) for i in range(min(len(feature_names), sv.shape[1]))}
        return {"contributions": dict(sorted(contributions.items(), key=lambda kv: abs(kv[1]), reverse=True)[:15]),
                "method": "shap"}
    except Exception as e:
        return {"contributions": {}, "method": "unavailable", "note": str(e)}


def _fallback_importance(model, X_ex, feature_names):
    est = model.estimator
    if hasattr(est, "feature_importances_"):
        imp = est.feature_importances_
    elif hasattr(est, "coef_"):
        imp = np.abs(est.coef_).mean(axis=0) if getattr(est.coef_, "ndim", 1) > 1 else np.abs(est.coef_)
    else:
        return {n: 0.0 for n in feature_names}
    return {feature_names[i]: float(imp[i]) for i in range(min(len(feature_names), len(imp)))}
