import json
import streamlit as st
from pathlib import Path

from components.data_loader import (
    load_stations,
    load_network_edges
)

from components.network_map import prepare_network_paths


def serialize_trajectories(trajectories):
    stations = load_stations()

    station_names = stations.set_index(
        "gtfs_station_id"
    )["gtfs_station_name"].to_dict()

    return [
        {
            "id": train["trip_id"],
            "line": train["line"],
            "color": train["color"],
            "arrivals": train["arrivals"].tolist(),
            "departures": train["departures"].tolist(),
            "latitudes": train["latitudes"].tolist(),
            "longitudes": train["longitudes"].tolist(),
            "stations": [
                station_names.get(station, station)
                for station in train["stations"]
            ]
        }
        for train in trajectories
    ]


def prepare_animation_data(trajectories, selected_lines):
    stations = load_stations()
    edges = load_network_edges()

    paths = prepare_network_paths(edges)

    return {
        "trains": serialize_trajectories([
            train for train in trajectories
            if train["line"] in selected_lines
        ]),
        "paths": [
            path for path in paths
            if path["line"] in selected_lines
        ],
        "stations": stations[
            ["gtfs_station_name", "latitude", "longitude"]
        ].to_dict(orient="records"),
        "startTime": 5 * 3600,
        "endTime": 27 * 3600
    }

def prepare_validation_reference(trajectories):
    from components.simulation import compute_train_positions

    test_times = [
        18000, 21600, 31020,
        43200, 60000, 64800,
        79200, 90000, 97200
    ]

    return {
        str(seconds): compute_train_positions(
            trajectories,
            seconds
        )[
            ["trip_id", "latitude", "longitude", "status"]
        ].to_dict(orient="records")
        for seconds in test_times
    }

def render_animated_map(trajectories, selected_lines):
    frontend_dir = (
        Path(__file__).resolve().parent.parent / "frontend"
    )

    html = (
        frontend_dir / "animation.html"
    ).read_text(encoding="utf-8")

    javascript = (
        frontend_dir / "animation.js"
    ).read_text(encoding="utf-8")

    data = prepare_animation_data(
        trajectories,
        selected_lines
    )


    json_data = json.dumps(
        data,
        ensure_ascii=False,
        allow_nan=False
    ).replace("<", "\\u003c")

    html = html.replace(
        "/* SIMULATION_DATA */",
        f"const simulationData = {json_data};"
    )

    html = html.replace(
        "/* ANIMATION_SCRIPT */",
        javascript
    )

    st.iframe(
    html,
    height=1000
    )