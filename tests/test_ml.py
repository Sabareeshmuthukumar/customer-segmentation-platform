"""Tests for ML modules."""

import pandas as pd
import pytest
import numpy as np
from app.ml.features import build_rfm_features, build_behavioral_features, build_all_features, save_features
from app.ml.segmentation import (
    prepare_features, find_optimal_k, fit_segmentation, predict_segment, SEGMENT_LABELS,
)
from app.ml.churn import define_churn, train_churn_model, predict_churn
from app.ml.recommendations import build_user_item_matrix, compute_item_similarity, get_recommendations


def test_prepare_features(sample_customer_data):
    """Should prepare and scale features."""
    df, scaled, scaler = prepare_features(sample_customer_data)
    assert scaled.shape[0] == 20
    assert scaled.shape[1] == 8
    assert len(df.columns) - 1 == 8


def test_fit_segmentation(sample_customer_data):
    """Should fit KMeans and return segments."""
    model, scaler, metadata = fit_segmentation(sample_customer_data, n_clusters=2)
    assert metadata["n_clusters"] == 2
    assert "silhouette_score" in metadata
    assert len(metadata["segments"]) == 2
    assert "count" in metadata["segments"][0]
    assert "label" in metadata["segments"][0]


def test_predict_segment(sample_customer_data):
    """Should predict segment for customers."""
    model, scaler, _ = fit_segmentation(sample_customer_data, n_clusters=2)
    result = predict_segment(model, scaler, sample_customer_data)
    assert "segment" in result.columns
    assert len(result) == 20


def test_define_churn(sample_customer_data):
    """Should label customers as churned based on recency."""
    df = define_churn(sample_customer_data, recency_threshold=50)
    assert "is_churned" in df.columns
    assert df.loc[df["recency"] > 50, "is_churned"].all()
    assert not df.loc[df["recency"] <= 50, "is_churned"].any()


def test_train_churn_model(sample_customer_data):
    """Should train XGBoost churn model."""
    model, metadata = train_churn_model(sample_customer_data, test_size=0.33, random_state=42)
    assert "accuracy" in metadata
    assert "f1_score" in metadata
    assert "feature_importance" in metadata
    assert metadata["n_train"] + metadata["n_test"] == len(sample_customer_data)


def test_predict_churn(sample_customer_data):
    """Should predict churn probability."""
    model, _ = train_churn_model(sample_customer_data, test_size=0.33, random_state=42)
    result = predict_churn(model, sample_customer_data)
    assert "churn_probability" in result.columns
    assert "churn_risk" in result.columns
    assert len(result) == 20


def test_save_features(tmp_path, sample_customer_data):
    """Should save features to CSV."""
    out = save_features(sample_customer_data, name="test_features")
    assert out.exists()
    loaded = pd.read_csv(out)
    assert len(loaded) == 20
