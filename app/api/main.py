"""
FastAPI Application.

REST API for Customer Segmentation & Retention Analytics Platform.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query

from app.api.schemas import (
    KPISummary,
    CustomerSegment,
    ChurnPrediction,
    CustomerRecommendations,
    Recommendation,
    MonthlyRevenue,
    CountryRevenue,
    ProductPerformance,
    HealthResponse,
)
from app.analytics.queries import (
    top_customers_by_revenue,
    revenue_by_country,
    monthly_revenue,
    product_performance,
    kpi_summary,
)
from app.database.connection import get_session_factory, check_connection
from app.core.logging import setup_logging, get_logger

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging(log_level="INFO")
    logger.info("Customer Segmentation API starting up")
    yield
    logger.info("Customer Segmentation API shutting down")


app = FastAPI(
    title="Customer Segmentation & Retention Analytics API",
    description="API for customer segmentation, churn prediction, and product recommendations.",
    version="1.0.0",
    lifespan=lifespan,
)


def get_db():
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check():
    """Check API and database health."""
    db_ok = check_connection()
    return HealthResponse(
        status="healthy" if db_ok else "degraded",
        database="connected" if db_ok else "disconnected",
        version="1.0.0",
    )


@app.get("/api/v1/kpi", response_model=KPISummary, tags=["Analytics"])
def get_kpi_summary():
    """Get key performance indicators."""
    session = get_session_factory()()
    try:
        return kpi_summary(session)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/analytics/top-customers", tags=["Analytics"])
def get_top_customers(limit: int = Query(10, ge=1, le=100)):
    """Get top customers by revenue."""
    session = get_session_factory()()
    try:
        df = top_customers_by_revenue(session, limit=limit)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/analytics/revenue-by-country", response_model=list[CountryRevenue], tags=["Analytics"])
def get_revenue_by_country():
    """Get revenue breakdown by country."""
    session = get_session_factory()()
    try:
        df = revenue_by_country(session)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/analytics/monthly-revenue", response_model=list[MonthlyRevenue], tags=["Analytics"])
def get_monthly_revenue():
    """Get monthly revenue trends."""
    session = get_session_factory()()
    try:
        df = monthly_revenue(session)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/analytics/product-performance", response_model=list[ProductPerformance], tags=["Analytics"])
def get_product_performance(limit: int = Query(10, ge=1, le=50)):
    """Get product performance rankings."""
    session = get_session_factory()()
    try:
        df = product_performance(session, limit=limit)
        return df.to_dict(orient="records")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/ml/segments", tags=["ML"])
def get_segments(customer_id: int | None = Query(None)):
    """Get customer segments. Optionally filter by customer_id."""
    try:
        from app.ml.segmentation import load_model, SEGMENT_LABELS
        from app.ml.features import build_all_features
        from app.database.connection import get_session_factory as sf

        session = sf()()
        features = build_all_features(session)
        model, scaler, metadata = load_model()

        _, scaled, _ = prepare_features_for_segmentation(features)
        features["segment"] = model.predict(scaled)
        features["segment_label"] = features["segment"].map(SEGMENT_LABELS)

        if customer_id:
            row = features[features["customer_id"] == customer_id]
            if row.empty:
                raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
            result = row.iloc[0]
            return {
                "customer_id": int(result["customer_id"]),
                "segment": int(result["segment"]),
                "segment_label": result["segment_label"],
                "recency": float(result["recency"]),
                "frequency": float(result["frequency"]),
                "monetary": float(result["monetary"]),
            }

        result = features[["customer_id", "segment", "segment_label", "recency", "frequency", "monetary"]]
        return result.to_dict(orient="records")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


def prepare_features_for_segmentation(features):
    """Helper to prepare features for segmentation prediction."""
    from sklearn.preprocessing import StandardScaler
    import numpy as np

    feature_cols = [
        "recency", "frequency", "monetary",
        "avg_order_value", "total_items_purchased",
        "unique_products", "customer_tenure_days",
        "days_since_last_purchase",
    ]
    scaler = StandardScaler()
    scaled = scaler.fit_transform(features[feature_cols])
    return features[feature_cols], scaled, scaler


@app.get("/api/v1/ml/churn", tags=["ML"])
def get_churn_predictions(customer_id: int | None = Query(None)):
    """Get churn predictions. Optionally filter by customer_id."""
    try:
        from app.ml.churn import load_model as load_churn_model, predict_churn
        from app.ml.features import build_all_features
        from app.database.connection import get_session_factory as sf

        session = sf()()
        features = build_all_features(session)
        model, metadata = load_churn_model()
        predictions = predict_churn(model, features)

        if customer_id:
            row = predictions[predictions["customer_id"] == customer_id]
            if row.empty:
                raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")
            result = row.iloc[0]
            return {
                "customer_id": int(result["customer_id"]),
                "churn_probability": round(float(result["churn_probability"]), 4),
                "churn_risk": result["churn_risk"],
            }

        cols = ["customer_id", "churn_probability", "churn_risk"]
        result = predictions[cols].copy()
        result["churn_probability"] = result["churn_probability"].round(4)
        return result.to_dict(orient="records")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()


@app.get("/api/v1/ml/recommendations/{customer_id}", tags=["ML"])
def get_customer_recommendations(customer_id: int, n: int = Query(5, ge=1, le=20)):
    """Get product recommendations for a customer."""
    try:
        from app.ml.recommendations import (
            load_recommendation_data,
            get_recommendations,
        )

        matrix, similarity = load_recommendation_data()
        recs = get_recommendations(customer_id, matrix, similarity, n_recommendations=n)

        if recs.empty:
            return {"customer_id": customer_id, "recommendations": [], "message": "No recommendations available"}

        return {
            "customer_id": customer_id,
            "recommendations": recs.to_dict(orient="records"),
        }
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Recommendation model not trained. Run ml.recommendations first.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/ml/predict-segment", tags=["ML"])
def predict_single_segment(customer_id: int):
    """Predict segment for a single customer."""
    try:
        from app.ml.segmentation import load_model, SEGMENT_LABELS
        from app.ml.features import build_all_features, build_rfm_features, build_behavioral_features
        from app.database.connection import get_session_factory as sf

        session = sf()()
        features = build_all_features(session)
        model, scaler, metadata = load_model()

        row = features[features["customer_id"] == customer_id]
        if row.empty:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found")

        _, scaled, _ = prepare_features_for_segmentation(features)
        labels = model.predict(scaled)

        idx = features.index[features["customer_id"] == customer_id][0]
        seg = labels[idx]
        return {
            "customer_id": customer_id,
            "segment": int(seg),
            "segment_label": SEGMENT_LABELS.get(seg, f"Segment_{seg}"),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        session.close()
