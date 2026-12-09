from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parents[2]
CLUSTER_RESULTS_DIR = PROJECT_ROOT / "results" / "clustering"

CLUSTER_NAMES = {
    0: "Weekday evening-oriented",
    1: "Peripheral morning-oriented",
    2: "Central all-week activity",
}

CLUSTER_COLORS = {
    0: [102, 194, 165],
    1: [141, 160, 203],
    2: [252, 141, 98],
}


@st.cache_data
def load_clustering_results():
    """Load the station assignments, cluster profiles and model scores.

    Returns:
        A tuple containing three DataFrames in that order.
    """
    assignments_path = CLUSTER_RESULTS_DIR / "station_clusters.csv"
    profiles_path = CLUSTER_RESULTS_DIR / "cluster_profiles.csv"
    metrics_path = CLUSTER_RESULTS_DIR / "configuration_comparison.csv"

    missing_files = [
        path.name
        for path in (assignments_path, profiles_path, metrics_path)
        if not path.exists()
    ]
    if missing_files:
        raise FileNotFoundError(
            "Missing clustering result files: " + ", ".join(missing_files)
        )

    assignments = pd.read_csv(assignments_path)
    profiles = pd.read_csv(profiles_path)
    metrics = pd.read_csv(metrics_path)
    return assignments, profiles, metrics


def prepare_cluster_map_data(assignments):
    """Add display labels and colors to station cluster assignments.

    Args:
        assignments: DataFrame with coordinates, station names and cluster IDs.

    Returns:
        A copy ready to be used by a PyDeck layer.
    """
    map_data = assignments.copy()
    map_data["cluster"] = map_data["cluster"].astype(int)
    map_data["cluster_label"] = map_data["cluster"].map(CLUSTER_NAMES)
    map_data["color"] = map_data["cluster"].map(
        lambda cluster_id: CLUSTER_COLORS.get(cluster_id, [130, 130, 130])
    )
    return map_data


def render_cluster_map(assignments):
    """Render a geographic map of the selected stations and their clusters.

    Args:
        assignments: Filtered station assignments with cluster labels/colors.
    """
    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=assignments,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_line_color=[245, 245, 245],
        get_radius=70,
        radius_min_pixels=4,
        radius_max_pixels=10,
        line_width_min_pixels=1,
        stroked=True,
        pickable=True,
        auto_highlight=True,
    )

    deck = pdk.Deck(
        layers=[station_layer],
        initial_view_state=pdk.ViewState(
            latitude=48.8566,
            longitude=2.3522,
            zoom=10.1,
            pitch=35,
            bearing=0,
        ),
        map_provider="carto",
        map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        tooltip={
            "html": (
                "<b>{gtfs_station_name}</b>"
                "<br>{cluster_label}"
                "<br>Station ID: {gtfs_station_id}"
            )
        },
    )
    st.pydeck_chart(deck, height=650)


def format_cluster_profiles(profiles):
    """Format cluster averages with reader-friendly labels and units.

    Args:
        profiles: DataFrame of mean station features by cluster.

    Returns:
        A display-ready DataFrame.
    """
    profiles = profiles.copy()
    profiles["cluster"] = profiles["cluster"].map(CLUSTER_NAMES)
    display_columns = {
        "cluster": "Cluster",
        "station_count": "Stations",
        "mean_daily_validations": "Daily validations",
        "demand_cv": "Demand variability (CV)",
        "weekend_weekday_ratio": "Weekend / weekday demand",
        "morning_share": "Morning share (%)",
        "evening_share": "Evening share (%)",
        "late_share": "Late-night share (%)",
        "n_lines": "Metro lines",
        "is_interchange": "Interchanges (%)",
        "is_terminal": "Termini (%)",
        "demand_pressure": "Validations per departure",
        "distance_to_center_km": "Distance to center (km)",
    }
    available = [column for column in display_columns if column in profiles]
    result = profiles[available].copy()
    for column in ("is_interchange", "is_terminal"):
        if column in result:
            result[column] = result[column] * 100
    return result.rename(columns=display_columns).round(2)


def render_spatial_clustering():
    """Display the selected spatial-behavioral station typology."""

    st.write(
        "Explore the spatial and behavioral typology of Paris metro "
        "stations based on geography and passenger demand patterns."
    )

    try:
        assignments, profiles, metrics = load_clustering_results()
    except (FileNotFoundError, pd.errors.EmptyDataError) as error:
        st.error(f"Clustering results could not be loaded: {error}")
        return

    if assignments.empty or profiles.empty or metrics.empty:
        st.warning("Clustering results are empty.")
        return

    assignments = prepare_cluster_map_data(assignments)
    cluster_ids = sorted(assignments["cluster"].unique().tolist())

    selected_clusters = st.multiselect(
        "Station profiles to display",
        options=cluster_ids,
        default=cluster_ids,
        format_func=lambda cluster_id: CLUSTER_NAMES[cluster_id],
    )

    selected_assignments = assignments.loc[
        assignments["cluster"].isin(selected_clusters)
    ].copy()

    selected_profiles = profiles.loc[
        profiles["cluster"].isin(selected_clusters)
    ].copy()

    selected_profiles["station_count"] = (
        selected_profiles["cluster"].map(
            assignments["cluster"].value_counts()
        )
    )

    selected_solution = metrics.loc[
        (metrics["configuration"] == "C - Spatial-behavioral")
        & (metrics["algorithm"] == "K-Means")
        & (metrics["k"] == 3)
    ]

    silhouette = (
        f"{selected_solution.iloc[0]['silhouette']:.3f}"
        if not selected_solution.empty
        else "Unavailable"
    )

    cols = st.columns(4)
    cols[0].metric("Stations shown", len(selected_assignments))
    cols[1].metric("Profiles shown", len(selected_clusters))
    cols[2].metric("Selected silhouette", silhouette)
    cols[3].metric("Selected cluster count", 3)

    if not selected_assignments.empty:
        render_cluster_map(selected_assignments)
    else:
        st.info("Select at least one station profile.")

    legend_items = []

    for cluster_id in selected_clusters:
        rgb = CLUSTER_COLORS[cluster_id]
        color_hex = "#" + "".join(f"{c:02x}" for c in rgb)

        legend_items.append(
            f'<span style="color:{color_hex}">●</span> '
            f"{CLUSTER_NAMES[cluster_id]}"
        )

    if legend_items:
        st.markdown(
            "&nbsp;&nbsp;&nbsp;".join(legend_items),
            unsafe_allow_html=True,
        )

    st.subheader("Average station profile by cluster")

    st.dataframe(
        format_cluster_profiles(selected_profiles),
        hide_index=True,
        use_container_width=True,
    )

    st.subheader("Understanding the three station profiles")

    st.markdown("""
    **Weekday evening-oriented — 113 stations**

    Higher demand variability, stronger evening demand and
    lower weekend activity.

    **Peripheral morning-oriented — 112 stations**

    Greater distance from central Paris, stronger morning
    demand and a higher demand-to-service ratio.

    **Central all-week activity — 80 stations**

    Higher average demand, stronger weekend and late-night
    activity, and greater proximity to central Paris.
    """)

    st.caption(
        "These profiles describe statistical associations. "
        "They do not establish passenger trip purposes."
    )

    with st.expander("Model selection and feature comparison"):

        comparison = metrics.copy()

        comparison["model"] = (
            comparison["configuration"]
            + " / "
            + comparison["algorithm"]
        )

        score_chart = comparison.pivot_table(
            index="k",
            columns="model",
            values="silhouette",
        )

        st.line_chart(score_chart)

        best_models = (
            metrics.sort_values("silhouette", ascending=False)
            .groupby(["configuration", "algorithm"], sort=False)
            .head(1)
        )

        st.dataframe(
            best_models[
                [
                    "configuration",
                    "algorithm",
                    "k",
                    "silhouette",
                    "davies_bouldin",
                    "calinski_harabasz",
                ]
            ].round(3),
            hide_index=True,
            use_container_width=True,
        )

        st.markdown("""
        The behavioral configuration achieves the highest
        silhouette score (0.317) with two clusters.

        However, the spatial-behavioral configuration with
        three clusters (0.240) was selected because it
        incorporates geography and provides a more detailed
        station typology aligned with the project's objectives.

        The relatively low silhouette score indicates
        overlapping profiles rather than sharply separated
        station categories.
        """)

    with st.expander("Indicator definitions"):
        st.markdown("""
        - **Daily validations:** mean daily passenger validations.
        - **Demand variability (CV):** standard deviation divided
          by mean daily demand.
        - **Weekend / weekday demand:** ratio of average weekend
          demand to average weekday demand.
        - **Time-of-day shares:** proportion of demand associated
          with each time period.
        - **Interchanges and termini:** percentage of stations
          with these network characteristics.
        - **Validations per departure:** demand-to-service proxy,
          not actual train occupancy.
        - **Distance to center:** straight-line distance from
          the central Paris reference point.
        """)

    st.download_button(
        "Download station cluster assignments",
        data=assignments.drop(
            columns=["color"]
        ).to_csv(index=False),
        file_name="station_clusters.csv",
        mime="text/csv",
    )

    st.caption(
        "Source: project spatial clustering notebook. "
        "305 stations included in the analysis."
    )