from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]

INTEGRATED_DIR = ROOT / "data" / "processed" / "integrated"
GTFS_DIR = ROOT / "data" / "raw" / "gtfs"


@st.cache_data
def load_stations():
    return pd.read_parquet(
        INTEGRATED_DIR / "stations.parquet"
    )


@st.cache_data
def load_daily_demand():
    return pd.read_parquet(
        INTEGRATED_DIR / "daily_demand.parquet"
    )


@st.cache_data
def load_transport_supply():
    return pd.read_parquet(
        INTEGRATED_DIR / "transport_supply.parquet"
    )


@st.cache_data
def load_hourly_profiles():
    return pd.read_parquet(
        INTEGRATED_DIR / "hourly_profiles.parquet"
    )


@st.cache_data
def load_network_shapes():
    shapes = pd.read_csv(GTFS_DIR / "shapes.txt")

    supply = load_transport_supply()

    metro_shapes = supply[
        ["shape_id", "line", "route_color"]
    ].drop_duplicates()

    shapes = shapes.merge(
        metro_shapes,
        on="shape_id",
        how="inner"
    )

    return shapes.sort_values(
        ["shape_id", "shape_pt_sequence"]
    )

@st.cache_data
def load_network_edges():
    return pd.read_parquet(
        INTEGRATED_DIR / "network_edges.parquet"
    )

@st.cache_data
def load_service_calendar():
    calendar = pd.read_csv(
        GTFS_DIR / "calendar.txt",
        dtype={"service_id": str}
    )

    exceptions = pd.read_csv(
        GTFS_DIR / "calendar_dates.txt",
        dtype={"service_id": str}
    )

    return calendar, exceptions