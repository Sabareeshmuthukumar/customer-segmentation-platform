"""
Customer Segmentation Module.

Uses KMeans clustering on RFM + behavioral features to segment customers
into actionable segments.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.core.logging import get_logger

logger = get_logger(__name__)

MODELS_DIR = Path(r"C:\Projects\customer-segmentation-platform\models")
MODELS_DIR.mkdir(parents=True, exist_ok=True)

SEGMENT_LABELS = {
    0: "At-Risk",
    1: "Champions",
    2: "Loyal Customers",
    3: "New Customers",
    4: "Lost",
    5: "Needs Attention",
}


def prepare_features(features: pd.DataFrame, feature_cols: list[str] | None = None) -> tuple[pd.DataFrame, np.ndarray, StandardScaler]:
    """Prepare and scale features for clustering."""
    if feature_cols is None:
        feature_cols = [
            "recency", "frequency", "monetary",
            "avg_order_value", "total_items_purchased",
            "unique_products", "customer_tenure_days",
            "days_since_last_purchase",
        ]

    df = features[["customer_id"] + feature_cols].copy()
    scaler = StandardScaler()
    scaled = scaler.fit_transform(df[feature_cols])
    logger.info("prepare_features: %d customers, %d features scaled", len(df), len(feature_cols))
    return df, scaled, scaler


def find_optimal_k(scaled: np.ndarray, k_range: range = range(2, 9)) -> int:
    """Find optimal k using silhouette score."""
    scores = {}
    for k in k_range:
        km = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = km.fit_predict(scaled)
        score = silhouette_score(scaled, labels)
        scores[k] = round(score, 4)
        logger.info("  k=%d -> silhouette=%.4f", k, score)

    best_k = max(scores, key=scores.get)
    logger.info("Optimal k=%d (silhouette=%.4f)", best_k, scores[best_k])
    return best_k


def fit_segmentation(features: pd.DataFrame, n_clusters: int = 4) -> tuple[KMeans, StandardScaler, dict]:
    """Fit KMeans segmentation and return model, scaler, and segment stats."""
    _, scaled, scaler = prepare_features(features)
    model = KMeans(n_clusters=n_clusters, random_state=42, n_init=20, max_iter=500)
    labels = model.fit_predict(scaled)

    features["segment"] = labels

    stats = {}
    for seg in range(n_clusters):
        seg_data = features[features["segment"] == seg]
        stats[int(seg)] = {
            "count": int(len(seg_data)),
            "recency_mean": round(float(seg_data["recency"].mean()), 1),
            "frequency_mean": round(float(seg_data["frequency"].mean()), 1),
            "monetary_mean": round(float(seg_data["monetary"].mean()), 1),
            "label": SEGMENT_LABELS.get(seg, f"Segment_{seg}"),
        }

    silhouette = round(float(silhouette_score(scaled, labels)), 4)
    logger.info("fit_segmentation: k=%d, silhouette=%.4f", n_clusters, silhouette)

    return model, scaler, {"segments": stats, "silhouette_score": silhouette, "n_clusters": n_clusters}


def predict_segment(model: KMeans, scaler: StandardScaler, new_features: pd.DataFrame) -> pd.DataFrame:
    """Predict segment for new customers."""
    _, scaled, _ = prepare_features(new_features)
    new_features = new_features.copy()
    new_features["segment"] = model.predict(scaled)
    return new_features


def save_model(model: KMeans, scaler: StandardScaler, metadata: dict) -> tuple[Path, Path]:
    """Save model, scaler, and metadata."""
    model_path = MODELS_DIR / "segmentation_model.joblib"
    scaler_path = MODELS_DIR / "segmentation_scaler.joblib"
    meta_path = MODELS_DIR / "segmentation_metadata.json"

    joblib.dump(model, model_path)
    joblib.dump(scaler, scaler_path)
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)

    logger.info("Model saved to %s", model_path)
    return model_path, meta_path


def load_model() -> tuple[KMeans, StandardScaler, dict]:
    """Load saved model, scaler, and metadata."""
    model = joblib.load(MODELS_DIR / "segmentation_model.joblib")
    scaler = joblib.load(MODELS_DIR / "segmentation_scaler.joblib")
    with open(MODELS_DIR / "segmentation_metadata.json") as f:
        metadata = json.load(f)
    return model, scaler, metadata


def main():
    from app.database.connection import get_session_factory
    from app.ml.features import build_all_features
    from app.core.logging import setup_logging

    setup_logging(log_level="INFO")
    session = get_session_factory()()

    features = build_all_features(session)

    print("\n--- Finding Optimal K ---")
    _, scaled, _ = prepare_features(features)
    optimal_k = find_optimal_k(scaled)
    print(f"Optimal k = {optimal_k}")

    print(f"\n--- Fitting KMeans (k={optimal_k}) ---")
    model, scaler, metadata = fit_segmentation(features, n_clusters=optimal_k)
    print(json.dumps(metadata, indent=2))

    save_model(model, scaler, metadata)
    print("\nModel saved to models/")

    print("\n--- Segment Distribution ---")
    seg_counts = features["segment"].value_counts().sort_index()
    for seg, count in seg_counts.items():
        label = SEGMENT_LABELS.get(seg, f"Segment_{seg}")
        print(f"  {label}: {count} customers")

    session.close()


if __name__ == "__main__":
    main()
