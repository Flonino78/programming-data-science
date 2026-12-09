import pydeck as pdk
import streamlit as st

from components.data_loader import (
    load_stations,
    load_network_edges,
    load_daily_demand
)


def hex_to_rgb(color):
    color = str(color).lstrip("#")

    return [
        int(color[i:i + 2], 16)
        for i in (0, 2, 4)
    ]


@st.cache_data
def prepare_network_paths(edges):
    paths = []

    for edge in edges.itertuples(index=False):
        paths.append({
            "line": str(edge.line),
            "color": hex_to_rgb(edge.route_color),
            "path": [
                [edge.longitude_a, edge.latitude_a],
                [edge.longitude_b, edge.latitude_b]
            ]
        })

    return paths


def render_network_overview():
    stations = load_stations()
    edges = load_network_edges()
    demand = load_daily_demand()

    paths = prepare_network_paths(edges)

    line_order = [
        "1", "2", "3", "3B", "4", "5", "6", "7",
        "7B", "8", "9", "10", "11", "12", "13", "14"
    ]

    available_lines = edges["line"].astype(str).unique()

    lines = [
        line for line in line_order
        if line in available_lines
    ]

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Metro lines", len(lines))
    col2.metric("Stations", len(stations))
    col3.metric(
        "Interchanges",
        int(stations["is_interchange"].sum())
    )
    col4.metric(
        "Historical coverage",
        demand["date"].dt.year.nunique(),
        help="Historical passenger demand data from 2021 to 2025."
    )

    selected_lines = st.multiselect(
        "Metro lines",
        options=lines,
        default=lines,
        format_func=lambda x: x.replace("B", " bis")
    )

    filtered_paths = [
        path for path in paths
        if path["line"] in selected_lines
    ]

    filtered_stations = stations.loc[
        stations["lines"].apply(
            lambda values: any(
                str(line) in selected_lines
                for line in values
            )
        )
    ].copy()

    filtered_stations["lines_label"] = (
        filtered_stations["lines"].apply(
            lambda values: ", ".join(map(str, values))
        )
    )

    filtered_stations["radius"] = (
        filtered_stations["n_lines"].apply(
            lambda n: 65 if n > 1 else 30
        )
    )

    line_layer = pdk.Layer(
        "PathLayer",
        data=filtered_paths,
        get_path="path",
        get_color="color",
        get_width=3,
        width_units="pixels",
        width_min_pixels=2,
        width_max_pixels=4,
        joint_rounded=True,
        cap_rounded=True,
        miter_limit=1,
        pickable=False
    )

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=filtered_stations,
        get_position="[longitude, latitude]",
        get_radius="radius",
        get_fill_color=[255, 255, 255],
        get_line_color=[30, 30, 30],
        stroked=True,
        line_width_min_pixels=1,
        radius_min_pixels=3,
        pickable=True
    )

    view = pdk.ViewState(
        latitude=48.8566,
        longitude=2.3522,
        zoom=10.5,
        pitch=0,
        bearing=0
    )

    deck = pdk.Deck(
        layers=[line_layer, station_layer],
        initial_view_state=view,
        map_provider="carto",
        map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
        tooltip={
            "html": (
                "<b>{gtfs_station_name}</b>"
                "<br>Lines: {lines_label}"
                "<br>Number of lines: {n_lines}"
            )
        }
    )

    st.pydeck_chart(deck, height=650)

    st.caption(
        "Source: Île-de-France Mobilités — GTFS."
        "Network geometry reconstructed from consecutive "
        "scheduled station stops."
    )