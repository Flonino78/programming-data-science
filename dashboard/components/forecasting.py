from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FORECAST_RESULTS_DIR = PROJECT_ROOT / "results" / "forecasting"


@st.cache_data
def load_forecasting_results():
    """Load the saved forecasting data products used by the dashboard.

    Returns:
        A dictionary of named DataFrames.
    """
    filenames = {
        "historical": "historical_demand.csv",
        "validation_predictions": "validation_predictions.csv",
        "test_predictions": "test_predictions.csv",
        "validation_metrics": "validation_metrics.csv",
        "test_metrics": "test_metrics.csv",
        "horizon_metrics": "horizon_metrics.csv",
        "monthly_metrics": "monthly_metrics.csv",
        "future_forecast": "future_forecast.csv",
        "feature_importance": "feature_importance.csv",
    }
    missing = [
        filename for filename in filenames.values()
        if not (FORECAST_RESULTS_DIR / filename).exists()
    ]
    if missing:
        raise FileNotFoundError("Missing forecast results: " + ", ".join(missing))

    results = {
        name: pd.read_csv(FORECAST_RESULTS_DIR / filename)
        for name, filename in filenames.items()
    }

    for name in ("historical", "validation_predictions", "test_predictions"):
        results[name]["date"] = pd.to_datetime(results[name]["date"])

    for name in ("validation_metrics", "test_metrics"):
        metrics = results[name].rename(columns={"Unnamed: 0": "model"})
        results[name] = metrics

    for name in ("future_forecast", "feature_importance"):
        first_column = results[name].columns[0]
        results[name] = results[name].rename(columns={first_column: "date_or_feature"})

    results["future_forecast"]["date_or_feature"] = pd.to_datetime(
        results["future_forecast"]["date_or_feature"]
    )
    return results


def render_forecasting():
    """Render historical demand, validation scores and forecast results."""
    st.write(
        "Explore the historical network demand and compare the saved forecasting "
        "models on validation and independent test periods."
    )

    try:
        results = load_forecasting_results()
    except (FileNotFoundError, pd.errors.EmptyDataError) as error:
        st.error(f"Forecast results could not be loaded: {error}")
        return

    historical = results["historical"].sort_values("date")
    st.subheader("Historical metro demand")
    st.line_chart(historical.set_index("date")["validations"])
    st.caption(
        "Daily validations are aggregated across stations. Station coverage can "
        "vary over time, so use the observed-station count when interpreting changes."
    )

    period = st.radio(
        "Evaluation period",
        options=["Validation", "Independent test"],
        horizontal=True,
    )
    suffix = "validation" if period == "Validation" else "test"
    predictions = results[f"{suffix}_predictions"].sort_values("date")
    metrics = results[f"{suffix}_metrics"].copy()
    models = [
        column for column in predictions.columns
        if column not in {"date", "actual"}
    ]
    if not models:
        st.warning("No model predictions are available for this period.")
        return

    selected_model = st.selectbox("Model to display", models, index=len(models) - 1)
    metrics_by_model = metrics.set_index("model")
    selected_metrics = metrics_by_model.loc[selected_model]

    metric_columns = st.columns(4)
    for column, label in zip(
        metric_columns,
        ("MAE", "RMSE", "MAPE", "R2"),
    ):
        metric_key = "MAPE (%)" if label == "MAPE" else label
        value = selected_metrics.get(metric_key)
        if pd.notna(value):
            display_value = f"{value:.1f}%" if label == "MAPE" else f"{value:,.3f}"
        else:
            display_value = "Unavailable"
        column.metric(label, display_value)

    comparison = predictions.set_index("date")[["actual", selected_model]]
    st.line_chart(comparison)
    st.dataframe(
        metrics.sort_values("MAPE (%)").round(3),
        hide_index=True,
        use_container_width=True,
    )

    with st.expander("Forecast horizon and monthly diagnostics"):
        st.markdown("**Performance by forecast horizon**")
        st.dataframe(
            results["horizon_metrics"].round(3),
            hide_index=True,
            use_container_width=True,
        )
        monthly = results["monthly_metrics"].copy()
        if "Unnamed: 0" in monthly:
            monthly = monthly.drop(columns="Unnamed: 0")
        month_metric = st.selectbox(
            "Monthly metric",
            options=["MAPE (%)", "MAE", "RMSE", "R2"],
            key="forecast_monthly_metric",
        )
        if month_metric in monthly:
            month_chart = monthly.pivot(
                index="month", columns="model", values=month_metric
            )
            st.line_chart(month_chart)
            st.caption("Lower error values are better; higher R² is better.")

    future = results["future_forecast"].sort_values("date_or_feature").rename(
        columns={"date_or_feature": "date"}
    )
    st.subheader("Saved forecast horizon")
    today = pd.Timestamp.today().normalize()
    if future["date"].max() < today:
        st.warning(
            f"The saved forecast covers {future['date'].min():%Y-%m-%d} to "
            f"{future['date'].max():%Y-%m-%d}, which is now in the past. "
            "Treat it as a historical model output; regenerate the forecast "
            "before presenting it as a current outlook."
        )
    st.line_chart(
        future.set_index("date")[
            ["predicted", "lower_80", "upper_80", "lower_95", "upper_95"]
        ]
    )
    st.caption(
        "The bands show the exported 80% and 95% prediction intervals."
    )

    with st.expander("XGBoost feature importance"):
        importance = results["feature_importance"].rename(
            columns={"date_or_feature": "feature"}
        ).sort_values("importance", ascending=False)
        st.bar_chart(importance.set_index("feature")["importance"])

    st.caption(
        "Results are loaded from the forecasting notebook exports. Metrics are "
        "reported on the validation and independent test periods separately."
    )
