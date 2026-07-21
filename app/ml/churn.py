"""
Churn Prediction Module.

Uses XGBoost to predict customer churn based on behavioral features.
"""

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from app.core.logging import get_logger

logger = get_logger(__name__)

MODELS_DIR = Path(r"C:\Projects\customer-segmentation-platform\models")
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def define_churn(features: pd.DataFrame, recency_threshold: int = 180) -> pd.DataFrame:
    """Label customers as churned based on recency threshold."""
    df = features.copy()
    df["is_churned"] = (df["recency"] > recency_threshold).astype(int)
    n_churned = df["is_churned"].sum()
    logger.info(
        "define_churn: threshold=%d days, churned=%d/%d (%.1f%%)",
        recency_threshold, n_churned, len(df), 100 * n_churned / len(df),
    )
    return df


def train_churn_model(
    features: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = 42,
) -> tuple[XGBClassifier, dict]:
    """Train XGBoost churn prediction model."""
    df = define_churn(features)

    feature_cols = [
        "frequency", "monetary", "avg_order_value",
        "total_items_purchased", "unique_products",
        "customer_tenure_days", "days_since_last_purchase",
        "avg_items_per_order", "avg_products_per_order",
    ]

    X = df[feature_cols]
    y = df["is_churned"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=random_state, stratify=y,
    )

    model = XGBClassifier(
        n_estimators=100,
        max_depth=6,
        learning_rate=0.1,
        subsample=0.8,
        colsample_bytree=0.8,
        scale_pos_weight=len(y_train[y_train == 0]) / max(len(y_train[y_train == 1]), 1),
        random_state=random_state,
        use_label_encoder=False,
        eval_metric="logloss",
    )
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    f1 = f1_score(y_test, y_pred, average="weighted")
    report = classification_report(y_test, y_pred, output_dict=True)

    importance = dict(zip(feature_cols, [round(float(x), 4) for x in model.feature_importances_]))

    metadata = {
        "model_type": "XGBClassifier",
        "features": feature_cols,
        "accuracy": round(accuracy, 4),
        "f1_score": round(f1, 4),
        "classification_report": report,
        "feature_importance": importance,
        "n_train": len(X_train),
        "n_test": len(X_test),
        "n_churned": int(y.sum()),
        "n_total": len(y),
        "churn_rate": round(float(y.mean()), 4),
    }

    logger.info("train_churn_model: accuracy=%.4f, f1=%.4f", accuracy, f1)
    return model, metadata


def predict_churn(model: XGBClassifier, features: pd.DataFrame) -> pd.DataFrame:
    """Predict churn probability for customers."""
    df = features.copy()
    feature_cols = [
        "frequency", "monetary", "avg_order_value",
        "total_items_purchased", "unique_products",
        "customer_tenure_days", "days_since_last_purchase",
        "avg_items_per_order", "avg_products_per_order",
    ]
    df["churn_probability"] = model.predict_proba(df[feature_cols])[:, 1]
    df["churn_risk"] = pd.cut(
        df["churn_probability"],
        bins=[0, 0.3, 0.6, 1.0],
        labels=["Low", "Medium", "High"],
    )
    return df


def save_model(model: XGBClassifier, metadata: dict) -> tuple[Path, Path]:
    """Save model and metadata."""
    model_path = MODELS_DIR / "churn_model.joblib"
    meta_path = MODELS_DIR / "churn_metadata.json"

    joblib.dump(model, model_path)
    with open(meta_path, "w") as f:
        json.dump(metadata, f, indent=2)

    logger.info("Churn model saved to %s", model_path)
    return model_path, meta_path


def load_model() -> tuple[XGBClassifier, dict]:
    """Load saved model and metadata."""
    model = joblib.load(MODELS_DIR / "churn_model.joblib")
    with open(MODELS_DIR / "churn_metadata.json") as f:
        metadata = json.load(f)
    return model, metadata


def main():
    from app.database.connection import get_session_factory
    from app.ml.features import build_all_features
    from app.core.logging import setup_logging

    setup_logging(log_level="INFO")
    session = get_session_factory()()

    features = build_all_features(session)
    model, metadata = train_churn_model(features)
    save_model(model, metadata)

    print(f"\n--- Churn Model Results ---")
    print(f"Accuracy:  {metadata['accuracy']}")
    print(f"F1 Score:  {metadata['f1_score']}")
    print(f"Churn Rate: {metadata['churn_rate']:.1%}")
    print(f"\nFeature Importance:")
    for feat, imp in sorted(metadata["feature_importance"].items(), key=lambda x: x[1], reverse=True):
        print(f"  {feat:35s}: {imp}")

    predictions = predict_churn(model, features)
    print(f"\n--- Risk Distribution ---")
    print(predictions["churn_risk"].value_counts().to_string())

    session.close()


if __name__ == "__main__":
    main()
