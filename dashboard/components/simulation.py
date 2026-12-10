import pandas as pd
import numpy as np
import streamlit as st
import pydeck as pdk
from components.animated_map import render_animated_map
import time

from components.data_loader import (
    load_stations,
    load_transport_supply,
    load_network_shapes,
    load_service_calendar
)

from components.network_map import (
    prepare_network_paths,
    hex_to_rgb
)

from components.data_loader import load_network_edges

def get_active_services(selected_date):
    calendar, exceptions = load_service_calendar()

    date = pd.Timestamp(selected_date)

    date_int = int(date.strftime("%Y%m%d"))
    weekday = date.day_name().lower()

    active = set(
        calendar.loc[
            (calendar["start_date"] <= date_int)
            & (calendar["end_date"] >= date_int)
            & (calendar[weekday] == 1),
            "service_id"
        ]
    )

    daily_exceptions = exceptions.loc[
        exceptions["date"] == date_int
    ]

    added = set(
        daily_exceptions.loc[
            daily_exceptions["exception_type"] == 1,
            "service_id"
        ]
    )

    removed = set(
        daily_exceptions.loc[
            daily_exceptions["exception_type"] == 2,
            "service_id"
        ]
    )

    return (active | added) - removed


@st.cache_data
def get_daily_supply(selected_date):
    supply = load_transport_supply()

    active_services = get_active_services(selected_date)

    return supply.loc[
        supply["service_id"].astype(str).isin(active_services)
    ].copy()

def render_simulation_map(positions, selected_lines):
    stations = load_stations()
    edges = load_network_edges()

    paths = prepare_network_paths(edges)

    paths = [
        path for path in paths
        if path["line"] in selected_lines
    ]

    stations = stations.loc[
        stations["lines"].apply(
            lambda values: any(
                str(line) in selected_lines
                for line in values
            )
        )
    ]

    positions = positions.loc[
        positions["line"].isin(selected_lines)
    ]

    network_layer = pdk.Layer(
        "PathLayer",
        data=paths,
        get_path="path",
        get_color="color",
        get_width=2,
        width_units="pixels",
        width_max_pixels=3,
        opacity=0.45,
        pickable=False
    )

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=stations,
        get_position="[longitude, latitude]",
        get_radius=25,
        radius_min_pixels=2,
        get_fill_color=[180, 180, 180],
        pickable=True
    )

    train_layer = pdk.Layer(
        "ScatterplotLayer",
        data=positions,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_line_color=[255, 255, 255],
        get_radius=65,
        radius_min_pixels=4,
        radius_max_pixels=8,
        stroked=True,
        line_width_min_pixels=1,
        pickable=True
    )

    deck = pdk.Deck(
        layers=[
            network_layer,
            station_layer,
            train_layer
        ],
        initial_view_state=pdk.ViewState(
            latitude=48.835,
            longitude=2.3522,
            zoom=10.2,
            pitch=0,
            bearing=0
        ),
        map_provider="carto",
        map_style=(
            "https://basemaps.cartocdn.com/gl/"
            "dark-matter-gl-style/style.json"
        )
    )

    st.pydeck_chart(deck, height=700)

def initialize_simulation_state():
    defaults = {
        "simulation_running": False,
        "simulation_seconds": 5 * 3600,
        "simulation_speed": 60,
        "last_update": None,
        "simulation_slider": 300
    }

    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value

def play_simulation():
    if st.session_state.simulation_seconds >= 27 * 3600:
        st.session_state.simulation_seconds = 5 * 3600

    st.session_state.simulation_running = True
    st.session_state.last_update = time.monotonic()


def pause_simulation():
    update_simulation_clock()
    st.session_state.simulation_running = False
    st.session_state.last_update = None


def reset_simulation():
    st.session_state.simulation_running = False
    st.session_state.simulation_seconds = 5 * 3600
    st.session_state.simulation_slider = 300
    st.session_state.last_update = None


def seek_simulation():
    st.session_state.simulation_seconds = (
        st.session_state.simulation_slider * 60
    )
    st.session_state.last_update = time.monotonic()


def update_simulation_clock():
    if not st.session_state.simulation_running:
        return

    now = time.monotonic()
    last_update = st.session_state.last_update

    if last_update is not None:
        elapsed = now - last_update

        st.session_state.simulation_seconds += (
            elapsed * st.session_state.simulation_speed
        )

    st.session_state.last_update = now

    if st.session_state.simulation_seconds >= 27 * 3600:
        st.session_state.simulation_seconds = 27 * 3600
        st.session_state.simulation_running = False
        st.session_state.last_update = None

def render_simulation():
    initialize_simulation_state()

    selected_date = st.date_input(
        "Simulation date",
        value=pd.Timestamp("2026-11-23").date(),
        min_value=pd.Timestamp("2026-11-20").date(),
        max_value=pd.Timestamp("2026-12-19").date(),
        on_change=reset_simulation
    )

    line_order = [
        "1", "2", "3", "3B", "4", "5", "6", "7",
        "7B", "8", "9", "10", "11", "12", "13", "14"
    ]

    selected_lines = st.multiselect(
        "Metro lines",
        options=line_order,
        default=line_order,
        format_func=lambda x: x.replace("B", " bis")
    )

    trajectories = prepare_train_trajectories(selected_date)

    render_animated_map(
        trajectories,
        selected_lines
    )


@st.fragment(run_every=0.1)
def render_animated_simulation(trajectories, selected_lines):

    update_simulation_clock()

    col1, col2, col3, col4 = st.columns([1, 1, 1, 3])

    col1.button(
        "▶ Play",
        on_click=play_simulation,
        disabled=st.session_state.simulation_running
    )

    col2.button(
        "⏸ Pause",
        on_click=pause_simulation,
        disabled=not st.session_state.simulation_running
    )

    col3.button(
        "↺ Reset",
        on_click=reset_simulation
    )

    col4.selectbox(
        "Simulation speed",
        options=[1, 10, 60, 300, 600, 1200],
        format_func=lambda x: f"×{x}",
        key="simulation_speed"
    )

    st.session_state.simulation_slider = int(
        st.session_state.simulation_seconds // 60
    )

    st.slider(
        "Simulation timeline",
        min_value=300,
        max_value=1620,
        step=1,
        key="simulation_slider",
        on_change=seek_simulation,
        disabled=st.session_state.simulation_running
    )

    current_time = int(
        st.session_state.simulation_seconds
    )

    hours = current_time // 3600
    minutes = (current_time % 3600) // 60
    seconds = current_time % 60

    st.subheader(
        f"Simulation clock: "
        f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    )

    positions = compute_train_positions(
        trajectories,
        current_time
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Scheduled trips", len(trajectories))
    col2.metric("Active trains", len(positions))

    col3.metric(
        "Moving",
        int((positions["status"] == "Moving").sum())
    )

    col4.metric(
        "Stopped",
        int((positions["status"] == "Stopped").sum())
    )

    render_simulation_map(
        positions,
        selected_lines
    )

    st.caption(
        "Simulated train positions based on scheduled "
        "GTFS arrival and departure times."
    )

    with st.expander("Train position data"):
        st.dataframe(positions, hide_index=True)

@st.cache_data
def prepare_train_trajectories(selected_date):
    supply = get_daily_supply(selected_date)
    stations = load_stations()

    supply = supply.merge(
        stations[
            ["gtfs_station_id", "latitude", "longitude"]
        ],
        on="gtfs_station_id",
        how="left",
        validate="many_to_one"
    )

    supply = supply.sort_values(
        ["trip_id", "stop_sequence"]
    )

    trajectories = []

    for trip_id, group in supply.groupby("trip_id"):
        trajectories.append({
            "trip_id": str(trip_id),
            "line": str(group["line"].iloc[0]),
            "color": hex_to_rgb(group["route_color"].iloc[0]),
            "arrivals": group["arrival_seconds"].to_numpy(dtype=float),
            "departures": group["departure_seconds"].to_numpy(dtype=float),
            "latitudes": group["latitude"].to_numpy(dtype=float),
            "longitudes": group["longitude"].to_numpy(dtype=float),
            "stations": group["gtfs_station_id"].tolist()
        })

    return trajectories

def compute_train_positions(trajectories, current_time):
    positions = []

    for train in trajectories:
        arrivals = train["arrivals"]
        departures = train["departures"]

        if not arrivals[0] <= current_time < departures[-1]:
            continue

        i = np.searchsorted(
            arrivals,
            current_time,
            side="right"
        ) - 1

        lat = train["latitudes"][i]
        lon = train["longitudes"][i]

        status = "Stopped"

        if current_time >= departures[i] and i < len(arrivals) - 1:
            duration = arrivals[i + 1] - departures[i]

            if duration > 0:
                alpha = np.clip(
                    (current_time - departures[i]) / duration,
                    0,
                    1
                )

                lat += alpha * (
                    train["latitudes"][i + 1] - lat
                )

                lon += alpha * (
                    train["longitudes"][i + 1] - lon
                )

                status = "Moving"

        positions.append({
            "trip_id": train["trip_id"],
            "line": train["line"],
            "latitude": float(lat),
            "longitude": float(lon),
            "color": train["color"],
            "status": status
        })

    return pd.DataFrame(
        positions,
        columns=[
            "trip_id", "line", "latitude",
            "longitude", "color", "status"
        ]
    )

def validate_simulation():
    selected_date = pd.Timestamp("2026-11-23").date()
    trajectories = prepare_train_trajectories(selected_date)

    test_times = [
        "05:00",
        "06:00",
        "08:37",
        "12:00",
        "16:40",
        "18:00",
        "22:00",
        "25:00",
        "27:00"
    ]

    results = []

    for test_time in test_times:
        hours, minutes = map(int, test_time.split(":"))
        seconds = hours * 3600 + minutes * 60

        positions = compute_train_positions(
            trajectories,
            seconds
        )

        results.append({
            "time": test_time,
            "active": len(positions),
            "moving": int(
                (positions["status"] == "Moving").sum()
            ),
            "stopped": int(
                (positions["status"] == "Stopped").sum()
            )
        })

    return pd.DataFrame(results)