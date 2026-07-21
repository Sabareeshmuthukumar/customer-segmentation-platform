"""
Customer Segmentation & Retention Analytics Dashboard.

Streamlit application for interactive analytics, ML insights, and visualizations.
"""

import json
import sys

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, r"C:\Projects\customer-segmentation-platform")

from app.analytics.queries import (
    kpi_summary,
    top_customers_by_revenue,
    revenue_by_country,
    monthly_revenue,
    product_performance,
)
from app.database.connection import get_session_factory
from app.core.logging import setup_logging

setup_logging(log_level="WARNING")

st.set_page_config(
    page_title="Customer Segmentation Platform",
    page_icon=" ",
    layout="wide",
)

st.title("Customer Segmentation & Retention Analytics")


@st.cache_resource
def get_session():
    return get_session_factory()()


session = get_session()

tab1, tab2, tab3, tab4, tab5 = st.tabs([
    "Overview", "Customers", "Analytics", "ML Insights", "Recommendations"
])


with tab1:
    st.header("Key Performance Indicators")
    kpis = kpi_summary(session)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Revenue", f"${kpis['total_revenue']:,.2f}")
    col2.metric("Total Orders", f"{kpis['total_orders']:,}")
    col3.metric("Total Customers", f"{kpis['total_customers']:,}")
    col4.metric("Avg Order Value", f"${kpis['avg_order_value']:,.2f}")

    st.caption(f"Date Range: {kpis['date_range_start']} to {kpis['date_range_end']}")

    st.subheader("Monthly Revenue Trend")
    st.markdown("Tracks total revenue generated each month. Helps identify seasonality, growth trends, and periods of decline that may require business intervention.")
    monthly = monthly_revenue(session)
    fig = px.line(monthly, x="month", y="total_revenue",
                  markers=True, title="Monthly Revenue")
    fig.update_layout(xaxis_title="Month", yaxis_title="Revenue")
    st.plotly_chart(fig, width="stretch")
    st.caption("**How to read:** Each point represents total revenue for that month. A rising line indicates growth; dips may signal seasonal dips or churn events.")

    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Revenue by Country")
        st.markdown("Breakdown of total revenue by customer country. Identifies top-performing markets and geographic concentration risk.")
        countries = revenue_by_country(session)
        fig = px.bar(countries.head(10), x="country", y="total_revenue",
                     title="Top 10 Countries by Revenue")
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** Taller bars indicate higher revenue contribution. If one country dominates, the business is geographically concentrated.")
    with col2:
        st.subheader("Order Volume by Country")
        st.markdown("Distribution of order counts across countries. High order volume with low revenue may indicate low-value bulk buyers.")
        fig = px.pie(countries.head(10), values="total_orders", names="country",
                     title="Order Distribution")
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** Larger slices mean more orders from that country. Compare with revenue chart to spot high-value vs high-volume markets.")


with tab2:
    st.header("Customer Analysis")
    st.subheader("Top Customers by Revenue")
    st.markdown("Ranked list of highest-value customers by total spend. Useful for VIP programs, retention targeting, and sales team prioritization.")
    top_cust = top_customers_by_revenue(session, limit=20)
    st.dataframe(top_cust, width="stretch")

    st.subheader("Customer Revenue Distribution")
    st.markdown("Histogram showing how revenue is distributed among the top 20 customers. A right-skewed distribution means a few customers drive most revenue.")
    fig = px.histogram(top_cust, x="total_revenue", nbins=20,
                       title="Revenue Distribution (Top 20)")
    st.plotly_chart(fig, width="stretch")
    st.caption("**How to read:** X-axis = total revenue per customer. Most customers cluster at lower values; the long tail to the right represents high-value VIPs.")


with tab3:
    st.header("Product Analytics")
    st.subheader("Product Performance Rankings")
    st.markdown("Top products by revenue and units sold. Identifies bestsellers and products that drive the most business value.")
    products = product_performance(session, limit=10)
    st.dataframe(products, width="stretch")

    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(products, x="stock_code", y="total_revenue",
                     title="Revenue by Product")
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** Revenue = units sold x price. A product may rank high in revenue but low in units if it is a premium item.")
    with col2:
        fig = px.bar(products, x="stock_code", y="total_units_sold",
                     title="Units Sold by Product")
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** Pure volume metric. Compare with revenue chart to identify high-margin vs high-volume products.")


with tab4:
    st.header("Machine Learning Insights")

    st.subheader("Customer Segmentation")
    st.markdown("KMeans clustering groups customers into segments based on RFM (Recency, Frequency, Monetary) and behavioral features. Segments help tailor marketing strategies to each group.")
    try:
        from app.ml.segmentation import load_model, SEGMENT_LABELS
        from app.ml.features import build_all_features
        from app.ml.segmentation import prepare_features
        import numpy as np

        features = build_all_features(session)
        model, scaler, metadata = load_model()

        _, scaled, _ = prepare_features(features)
        features["segment"] = model.predict(scaled)
        features["segment_label"] = features["segment"].map(SEGMENT_LABELS)

        seg_counts = features["segment_label"].value_counts()
        fig = px.pie(values=seg_counts.values, names=seg_counts.index,
                     title="Customer Segments")
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** Each slice is a customer segment. Champions = high-value loyal customers. At-Risk = customers showing signs of disengagement. Use this to prioritize retention campaigns.")

        st.json(metadata["segments"])
    except Exception as e:
        st.warning(f"Segmentation model not available: {e}")

    st.subheader("Churn Prediction")
    st.markdown("XGBoost classifier predicts the probability that a customer will stop purchasing within 180 days. Helps proactive retention efforts before customers are lost.")
    try:
        from app.ml.churn import load_model as load_churn_model, predict_churn
        from app.ml.features import build_all_features

        features = build_all_features(session)
        model, metadata = load_churn_model()
        predictions = predict_churn(model, features)

        risk_counts = predictions["churn_risk"].value_counts()
        fig = px.pie(values=risk_counts.values, names=risk_counts.index,
                     title="Churn Risk Distribution",
                     color_discrete_map={"Low": "green", "Medium": "orange", "High": "red"})
        st.plotly_chart(fig, width="stretch")
        st.caption("**How to read:** High-risk customers (red) are most likely to churn and need immediate attention. Medium-risk (orange) should be monitored. Low-risk (green) are active and engaged.")

        col1, col2, col3 = st.columns(3)
        col1.metric("Low Risk", f"{risk_counts.get('Low', 0)}")
        col2.metric("Medium Risk", f"{risk_counts.get('Medium', 0)}")
        col3.metric("High Risk", f"{risk_counts.get('High', 0)}")
        st.caption("**Risk levels:** Low (< 30% churn probability), Medium (30-60%), High (> 60%). Model accuracy and feature importance shown below.")
        st.json({"accuracy": metadata["accuracy"], "f1_score": metadata["f1_score"], "feature_importance": metadata["feature_importance"]})
    except Exception as e:
        st.warning(f"Churn model not available: {e}")


with tab5:
    st.header("Product Recommendations")
    st.markdown("Item-based collaborative filtering recommends products that similar customers have purchased. Uses cosine similarity on the user-item interaction matrix.")
    customer_id = st.number_input("Enter Customer ID", min_value=10000, max_value=99999, value=12349)

    if st.button("Get Recommendations"):
        try:
            from app.ml.recommendations import load_recommendation_data, get_recommendations

            matrix, similarity = load_recommendation_data()
            recs = get_recommendations(customer_id, matrix, similarity, n_recommendations=5)

            if recs.empty:
                st.info("No recommendations available for this customer.")
            else:
                st.dataframe(recs, width="stretch")
                st.caption("**How to read:** Score = cosine similarity (0 to 1). Higher score means the recommended product is more similar to what the customer already bought. Use for cross-selling and upselling.")
        except FileNotFoundError:
            st.warning("Recommendation model not trained yet.")
        except Exception as e:
            st.error(f"Error: {e}")

st.sidebar.header("About")
st.sidebar.info(
    "Customer Segmentation & Retention Analytics Platform.\n\n"
    "**Features:**\n"
    "- KPI Dashboard\n"
    "- Customer Analytics\n"
    "- ML Segmentation\n"
    "- Churn Prediction\n"
    "- Product Recommendations"
)
st.sidebar.markdown("---")
st.sidebar.markdown("**Tech Stack:** Python, FastAPI, Streamlit, Scikit-learn, XGBoost")
