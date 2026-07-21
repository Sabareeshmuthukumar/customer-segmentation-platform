"""
Recommendation Engine.

Provides product recommendations using co-purchase analysis
(item-item collaborative filtering).
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.metrics.pairwise import cosine_similarity
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.logging import get_logger

logger = get_logger(__name__)

MODELS_DIR = Path(r"C:\Projects\customer-segmentation-platform\models")
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def build_user_item_matrix(session: Session) -> pd.DataFrame:
    """Build user-item interaction matrix from order data."""
    query = text("""
        SELECT
            o.customer_id,
            oi.stock_code,
            SUM(oi.quantity) AS total_quantity
        FROM orders o
        JOIN order_items oi ON o.invoice = oi.invoice
        GROUP BY o.customer_id, oi.stock_code
    """)
    df = pd.read_sql(query, session.bind)
    matrix = df.pivot_table(
        index="customer_id", columns="stock_code", values="total_quantity", fill_value=0,
    )
    logger.info("build_user_item_matrix: %d users, %d items", matrix.shape[0], matrix.shape[1])
    return matrix


def compute_item_similarity(user_item_matrix: pd.DataFrame) -> pd.DataFrame:
    """Compute item-item similarity using cosine similarity."""
    item_matrix = user_item_matrix.T.values
    sparse_matrix = sparse.csr_matrix(item_matrix)
    similarity = cosine_similarity(sparse_matrix)

    items = user_item_matrix.columns.tolist()
    sim_df = pd.DataFrame(similarity, index=items, columns=items)
    logger.info("compute_item_similarity: %d x %d items", len(items), len(items))
    return sim_df


def get_recommendations(
    customer_id: int,
    user_item_matrix: pd.DataFrame,
    item_similarity: pd.DataFrame,
    n_recommendations: int = 5,
) -> pd.DataFrame:
    """Get product recommendations for a specific customer."""
    if customer_id not in user_item_matrix.index:
        logger.warning("Customer %d not found in matrix", customer_id)
        return pd.DataFrame(columns=["stock_code", "score", "reason"])

    user_purchases = user_item_matrix.loc[customer_id]
    purchased_items = user_purchases[user_purchases > 0].index.tolist()

    if not purchased_items:
        logger.warning("Customer %d has no purchases", customer_id)
        return pd.DataFrame(columns=["stock_code", "score", "reason"])

    scores = {}
    for item in item_similarity.columns:
        if item not in purchased_items:
            sim_scores = [item_similarity.loc[purchased, item] for purchased in purchased_items]
            scores[item] = max(sim_scores) if sim_scores else 0

    recs = pd.DataFrame([
        {"stock_code": k, "score": round(v, 4), "reason": "similar_to_purchased"}
        for k, v in sorted(scores.items(), key=lambda x: x[1], reverse=True)[:n_recommendations]
    ])

    logger.info("get_recommendations: customer=%d, %d recs", customer_id, len(recs))
    return recs


def get_popular_products(session: Session, n: int = 10) -> pd.DataFrame:
    """Fallback: get most popular products."""
    query = text("""
        SELECT
            oi.stock_code,
            p.description,
            SUM(oi.quantity) AS total_sold,
            COUNT(DISTINCT o.customer_id) AS unique_buyers
        FROM order_items oi
        JOIN products p ON oi.stock_code = p.stock_code
        JOIN orders o ON oi.invoice = o.invoice
        GROUP BY oi.stock_code, p.description
        ORDER BY total_sold DESC
        LIMIT :n
    """)
    df = pd.read_sql(query, session.bind, params={"n": n})
    return df


def build_recommendation_data(session: Session) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build and cache recommendation data."""
    matrix = build_user_item_matrix(session)
    similarity = compute_item_similarity(matrix)
    return matrix, similarity


def save_recommendation_data(matrix: pd.DataFrame, similarity: pd.DataFrame) -> None:
    """Save recommendation data."""
    joblib.dump(matrix, MODELS_DIR / "user_item_matrix.joblib")
    joblib.dump(similarity, MODELS_DIR / "item_similarity.joblib")
    logger.info("Recommendation data saved")


def load_recommendation_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load recommendation data."""
    matrix = joblib.load(MODELS_DIR / "user_item_matrix.joblib")
    similarity = joblib.load(MODELS_DIR / "item_similarity.joblib")
    return matrix, similarity


def main():
    from app.database.connection import get_session_factory
    from app.core.logging import setup_logging

    setup_logging(log_level="INFO")
    session = get_session_factory()()

    print("--- Building Recommendation Engine ---")
    matrix, similarity = build_recommendation_data(session)
    save_recommendation_data(matrix, similarity)

    print(f"User-Item Matrix: {matrix.shape[0]} users x {matrix.shape[1]} items")

    sample_customers = matrix.index[:5].tolist()
    for cid in sample_customers:
        print(f"\n--- Recommendations for Customer {cid} ---")
        recs = get_recommendations(cid, matrix, similarity, n_recommendations=3)
        if recs.empty:
            print("  No recommendations available")
        else:
            print(recs.to_string(index=False))

    print("\n--- Top 10 Popular Products (Fallback) ---")
    popular = get_popular_products(session, n=10)
    print(popular.to_string(index=False))

    session.close()


if __name__ == "__main__":
    main()
