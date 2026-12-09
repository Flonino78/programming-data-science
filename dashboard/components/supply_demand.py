import pandas as pd
import pydeck as pdk
import streamlit as st

from components.data_loader import load_daily_demand, load_stations
from components.simulation import get_daily_supply


@st.cache_data
def prepare_supply_demand_data(selected_date):
    """Build station-level demand and boardable service supply for one date.

    Args:
        selected_date: Calendar date used to activate scheduled GTFS services.

    Returns:
        A tuple of station-level values, line-level values, active stop calls
        and the active trip table.
    """
    supply = get_daily_supply(selected_date).copy()
    if supply.empty:
        return pd.DataFrame(), pd.DataFrame(), supply, supply

    final_sequence = supply.groupby("trip_id")["stop_sequence"].transform("max")
    supply["is_terminal_stop"] = supply["stop_sequence"].eq(final_sequence)
    boardable = supply.loc[~supply["is_terminal_stop"]].copy()

    departures = boardable.groupby("gtfs_station_id").size().rename(
        "mean_daily_departures"
    )
    terminal_ids = set(
        supply.loc[supply["is_terminal_stop"], "gtfs_station_id"].dropna()
    )

    daily = load_daily_demand()
    reference_demand = daily.loc[
        (daily["date"].dt.year == 2025) & (~daily["requires_review"])
    ]
    average_demand = reference_demand.groupby("gtfs_station_id")["validations"].mean().rename(
        "mean_daily_validations"
    )

    stations = load_stations().copy()
    stations["is_terminal"] = stations["gtfs_station_id"].isin(terminal_ids)
    station_summary = stations.merge(
        average_demand, on="gtfs_station_id", how="left", validate="one_to_one"
    ).merge(
        departures, on="gtfs_station_id", how="left", validate="one_to_one"
    )
    station_summary["mean_daily_departures"] = station_summary[
        "mean_daily_departures"
    ].fillna(0)
    station_summary["demand_pressure"] = (
        station_summary["mean_daily_validations"]
        / station_summary["mean_daily_departures"].replace(0, float("nan"))
    )

    line_summary = boardable.groupby("line").agg(
        scheduled_departures=("trip_id", "size"),
        stations_served=("gtfs_station_id", "nunique"),
        active_trips=("trip_id", "nunique"),
    ).reset_index().sort_values("line")

    return station_summary, line_summary, boardable, supply


def render_supply_demand():
    """Render historical demand alongside date-specific scheduled supply."""
    st.write(
        "Compare 2025 station demand with the scheduled GTFS service on a selected "
        "2026 date. The demand-to-service ratio is a proxy and does not measure "
        "passenger occupancy or actual crowding."
    )

    selected_date = st.date_input(
        "GTFS service date",
        value=pd.Timestamp("2026-11-23").date(),
        min_value=pd.Timestamp("2026-11-20").date(),
        max_value=pd.Timestamp("2026-12-19").date(),
    )

    try:
        stations, line_summary, boardable, active_supply = prepare_supply_demand_data(
            selected_date
        )
    except (FileNotFoundError, pd.errors.EmptyDataError) as error:
        st.error(f"Supply and demand data could not be loaded: {error}")
        return

    if active_supply.empty:
        st.warning("No scheduled trips were found for this date.")
        return

    stations_with_demand = stations.dropna(subset=["mean_daily_validations"])
    median_pressure = stations_with_demand["demand_pressure"].median()

    metric_columns = st.columns(4)
    metric_columns[0].metric("Active scheduled trips", f"{active_supply['trip_id'].nunique():,}")
    metric_columns[1].metric("Boardable stop calls", f"{len(boardable):,}")
    metric_columns[2].metric("Stations served", f"{boardable['gtfs_station_id'].nunique():,}")
    metric_columns[3].metric(
        "Median demand / departure",
        f"{median_pressure:.1f}" if pd.notna(median_pressure) else "Unavailable",
        help="2025 average daily validations divided by scheduled departures on the selected date.",
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Scheduled boardable departures by line")
        st.bar_chart(line_summary.set_index("line")["scheduled_departures"])
    with right:
        st.subheader("Station demand and scheduled service")
        scatter_data = stations_with_demand.loc[
            stations_with_demand["mean_daily_departures"] > 0,
            ["mean_daily_validations", "mean_daily_departures", "n_lines"],
        ]
        st.scatter_chart(
            scatter_data,
            x="mean_daily_departures",
            y="mean_daily_validations",
            color="n_lines",
            size="n_lines",
        )

    st.subheader("Stations with the highest demand-to-service proxy")
    top_stations = stations_with_demand.dropna(subset=["demand_pressure"]).nlargest(
        15, "demand_pressure"
    )
    st.dataframe(
        top_stations[
            [
                "gtfs_station_name", "n_lines", "is_interchange", "is_terminal",
                "mean_daily_validations", "mean_daily_departures", "demand_pressure",
            ]
        ].rename(
            columns={
                "gtfs_station_name": "Station",
                "n_lines": "Metro lines",
                "is_interchange": "Interchange",
                "is_terminal": "Terminal station",
                "mean_daily_validations": "2025 mean daily validations",
                "mean_daily_departures": "Scheduled departures",
                "demand_pressure": "Validations per departure",
            }
        ).round(2),
        hide_index=True,
        use_container_width=True,
    )

    with st.expander("Station map"):
        map_data = stations_with_demand.dropna(
            subset=["latitude", "longitude", "demand_pressure"]
        ).copy()
        map_layer = pdk.Layer(
            "ScatterplotLayer",
            data=map_data,
            get_position="[longitude, latitude]",
            get_fill_color="[255, 150, 50, 190]",
            get_line_color=[245, 245, 245],
            get_radius="demand_pressure * 2",
            radius_min_pixels=3,
            radius_max_pixels=18,
            stroked=True,
            pickable=True,
        )
        st.pydeck_chart(
            pdk.Deck(
                layers=[map_layer],
                initial_view_state=pdk.ViewState(
                    latitude=48.8566, longitude=2.3522, zoom=10.1, pitch=25
                ),
                map_provider="carto",
                map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
                tooltip={
                    "html": (
                        "<b>{gtfs_station_name}</b>"
                        "<br>2025 daily validations: {mean_daily_validations}"
                        "<br>Scheduled departures: {mean_daily_departures}"
                        "<br>Validations per departure: {demand_pressure}"
                    )
                },
            ),
            height=600,
        )

    st.caption(
        "Demand uses 2025 historical validations; supply uses the selected 2026 "
        "GTFS service day. Trip endpoint stops are excluded from boardable departures."
    )
