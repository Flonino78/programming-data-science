from pathlib import Path

import networkx as nx
import numpy as np
import pandas as pd
import pydeck as pdk
import streamlit as st

from components.data_loader import load_network_edges, load_stations
from components.network_map import prepare_network_paths


@st.cache_data
def load_network_analysis_data():
    """Load network tables and calculate distinct-neighbor station degree.

    Returns:
        A tuple with station metrics, line metrics and network edges.
    """
    stations = load_stations().copy()
    edges = load_network_edges().copy()

    forward = edges[["station_a", "station_b"]].rename(
        columns={"station_a": "station", "station_b": "neighbor"}
    )
    reverse = edges[["station_a", "station_b"]].rename(
        columns={"station_b": "station", "station_a": "neighbor"}
    )
    neighbors = pd.concat([forward, reverse], ignore_index=True).drop_duplicates()
    degree = neighbors.groupby("station")["neighbor"].nunique().rename("network_degree")
    station_metrics = stations.merge(
        degree,
        left_on="gtfs_station_id",
        right_index=True,
        how="left",
        validate="one_to_one",
    )
    station_metrics["network_degree"] = station_metrics["network_degree"].fillna(0).astype(int)

    line_metrics = edges.groupby("line").agg(
        segments=("distance_km", "size"),
        route_length_km=("distance_km", "sum"),
        mean_segment_km=("distance_km", "mean"),
        stations=("station_a", "nunique"),
    ).reset_index().sort_values("route_length_km", ascending=False)

    return station_metrics, line_metrics, edges


def render_network_overview():
    """Render topology summaries and an interactive metro network map."""
    st.write(
        "Explore the reconstructed network through station connectivity, line "
        "length and the geographic sequence of adjacent stations."
    )

    try:
        stations, line_metrics, edges = load_network_analysis_data()
    except (FileNotFoundError, pd.errors.EmptyDataError) as error:
        st.error(f"Network data could not be loaded: {error}")
        return

    line_order = [
        "1", "2", "3", "3B", "4", "5", "6", "7", "7B", "8", "9", "10",
        "11", "12", "13", "14",
    ]
    available_lines = edges["line"].astype(str).unique().tolist()
    line_options = [line for line in line_order if line in available_lines]
    selected_lines = st.multiselect(
        "Metro lines to display",
        options=line_options,
        default=line_options,
        format_func=lambda line: line.replace("B", " bis"),
    )

    selected_edges = edges.loc[edges["line"].astype(str).isin(selected_lines)]
    selected_stations = stations.loc[
        stations["lines"].apply(
            lambda values: any(str(line) in selected_lines for line in values)
        )
    ].copy()
    selected_line_metrics = line_metrics.loc[
        line_metrics["line"].astype(str).isin(selected_lines)
    ]

    metric_columns = st.columns(4)
    metric_columns[0].metric("Metro lines", len(selected_lines))
    metric_columns[1].metric("Stations on selected lines", len(selected_stations))
    metric_columns[2].metric("Adjacent-station segments", len(selected_edges))
    metric_columns[3].metric(
        "Total selected route length",
        f"{selected_edges['distance_km'].sum():.1f} km",
    )

    paths = [
        path for path in prepare_network_paths(selected_edges)
        if path["line"] in selected_lines
    ]
    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=selected_stations,
        get_position="[longitude, latitude]",
        get_radius="network_degree * 18 + 25",
        radius_min_pixels=3,
        radius_max_pixels=14,
        get_fill_color=[245, 245, 245, 210],
        get_line_color=[30, 30, 30],
        line_width_min_pixels=1,
        stroked=True,
        pickable=True,
    )
    path_layer = pdk.Layer(
        "PathLayer",
        data=paths,
        get_path="path",
        get_color="color",
        get_width=3,
        width_units="pixels",
        width_min_pixels=2,
        width_max_pixels=4,
        joint_rounded=True,
        cap_rounded=True,
        pickable=False,
    )
    st.pydeck_chart(
        pdk.Deck(
            layers=[path_layer, station_layer],
            initial_view_state=pdk.ViewState(
                latitude=48.8566, longitude=2.3522, zoom=10.4, pitch=25
            ),
            map_provider="carto",
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={
                "html": (
                    "<b>{gtfs_station_name}</b>"
                    "<br>Lines served: {n_lines}"
                    "<br>Distinct neighboring stations: {network_degree}"
                )
            },
        ),
        height=650,
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Route length by line")
        st.bar_chart(
            selected_line_metrics.set_index("line")["route_length_km"]
        )
    with right:
        st.subheader("Most connected stations")
        hubs = selected_stations.sort_values(
            ["network_degree", "n_lines"], ascending=False
        ).head(15)
        st.dataframe(
            hubs[["gtfs_station_name", "n_lines", "network_degree"]].rename(
                columns={
                    "gtfs_station_name": "Station",
                    "n_lines": "Metro lines",
                    "network_degree": "Distinct neighboring stations",
                }
            ),
            hide_index=True,
            use_container_width=True,
        )

    st.caption(
        "Network degree counts distinct neighboring stations in the reconstructed "
        "adjacency table. Route lengths are sums of the supplied segment geometry."
    )

NETWORK_RESULTS_DIR = (
    Path(__file__).resolve().parents[2]
    / "results"
    / "network"
)


@st.cache_data
def load_advanced_network_data():
    """Load precomputed graph analysis results.

    Returns:
        dict: Station indicators, network edges,
        travel times and correlation matrices.
    """
    return {
        "stations": pd.read_csv(
            NETWORK_RESULTS_DIR / "station_indicators.csv"
        ),
        "edges": pd.read_csv(
            NETWORK_RESULTS_DIR / "network_edges.csv"
        ),
        "connections": pd.read_csv(
            NETWORK_RESULTS_DIR / "line_connections.csv"
        ),
        "travel_times": pd.read_csv(
            NETWORK_RESULTS_DIR / "travel_time_matrix.csv",
            index_col=0
        ),
        "centrality_correlations": pd.read_csv(
            NETWORK_RESULTS_DIR / "centrality_correlations.csv",
            index_col=0
        ),
        "demand_correlations": pd.read_csv(
            NETWORK_RESULTS_DIR / "demand_correlations.csv",
            index_col=0
        ),
        "vulnerability_correlations": pd.read_csv(
            NETWORK_RESULTS_DIR / "vulnerability_correlations.csv",
            index_col=0
        )
    }


@st.cache_resource
def build_analysis_graph():
    """Reconstruct the weighted station graph.

    Returns:
        nx.Graph: Undirected metro network with
        running times in seconds as edge weights.
    """
    data = load_advanced_network_data()

    graph = nx.Graph()

    for row in data["stations"].itertuples(index=False):
        graph.add_node(
            row.gtfs_station_id,
            name=row.gtfs_station_name,
            latitude=row.latitude,
            longitude=row.longitude
        )

    for row in data["edges"].itertuples(index=False):
        graph.add_edge(
            row.source,
            row.target,
            weight=row.travel_time_seconds,
            lines=row.lines,
            is_bridge=row.is_bridge
        )

    return graph

def render_network_analysis():
    """Render the interactive network analysis dashboard."""

    st.write(
        "Explore network structure, station centrality, "
        "accessibility, optimal routes and resilience "
        "under hypothetical disruptions."
    )

    try:
        data = load_advanced_network_data()
        graph = build_analysis_graph()

    except (FileNotFoundError, pd.errors.EmptyDataError) as error:
        st.error(f"Network results could not be loaded: {error}")
        return

    tabs = st.tabs([
        "Network Overview",
        "Centrality Analysis",
        "Accessibility",
        "Route Planner",
        "Network Robustness"
    ])

    with tabs[0]:
        render_network_overview()

    with tabs[1]:
        render_centrality_analysis(data)

    with tabs[2]:
        render_accessibility_analysis(data)

    with tabs[3]:
        render_route_planner(data, graph)

    with tabs[4]:
        render_network_robustness(data, graph)

    with st.expander("Network data diagnostics"):
        st.write({
            "Stations": graph.number_of_nodes(),
            "Edges": graph.number_of_edges(),
            "Connected": nx.is_connected(graph),
            "Station indicators": data["stations"].shape,
            "Travel time matrix": data["travel_times"].shape
        })

def render_centrality_analysis(data):
    """Display interactive station centrality analysis."""

    stations = data["stations"].copy()

    metrics = {
        "Degree centrality": "degree_centrality",
        "Betweenness centrality": "betweenness_centrality",
        "Closeness centrality": "closeness_centrality",
        "Eigenvector centrality": "eigenvector_centrality"
    }

    descriptions = {
        "Degree centrality":
            "Number of direct connections relative to network size.",
        "Betweenness centrality":
            "Importance of a station in weighted shortest paths.",
        "Closeness centrality":
            "Ability to reach other stations quickly.",
        "Eigenvector centrality":
            "Importance based on connections to influential stations."
    }

    st.subheader("Station Centrality")

    selected_metric = st.selectbox(
        "Centrality measure",
        options=list(metrics),
        index=1
    )

    metric = metrics[selected_metric]

    st.caption(descriptions[selected_metric])

    top_station = stations.loc[stations[metric].idxmax()]

    cols = st.columns(3)

    cols[0].metric(
        "Most central station",
        top_station["gtfs_station_name"]
    )

    cols[1].metric(
        "Maximum centrality",
        f"{stations[metric].max():.5f}"
    )

    cols[2].metric(
        "Mean centrality",
        f"{stations[metric].mean():.5f}"
    )

    normalized = stations[metric] / stations[metric].max()

    stations["radius"] = 35 + 180 * normalized

    stations["color"] = [
        [255, int(220 * (1 - value)), 40, 230]
        for value in normalized
    ]

    stations["centrality_score"] = stations[metric].round(5)

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=stations,
        get_position="[longitude, latitude]",
        get_radius="radius",
        get_fill_color="color",
        radius_min_pixels=3,
        radius_max_pixels=20,
        pickable=True
    )

    st.pydeck_chart(
        pdk.Deck(
            layers=[station_layer],
            initial_view_state=pdk.ViewState(
                latitude=48.8566,
                longitude=2.3522,
                zoom=10.5,
                pitch=0
            ),
            map_provider="carto",
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={
                "html": (
                    "<b>{gtfs_station_name}</b>"
                    "<br>Centrality: {centrality_score}"
                    "<br>Metro lines: {n_lines}"
                    "<br>Degree: {degree}"
                )
            }
        ),
        height=650
    )

    st.caption(
        "Larger and redder markers indicate higher centrality."
    )

    left, right = st.columns(2)

    top_stations = stations.nlargest(15, metric)

    with left:
        st.subheader("Top 15 stations")

        st.bar_chart(
            top_stations,
            x="gtfs_station_name",
            y=metric,
            horizontal=True,
            sort=f"-{metric}"
        )

    with right:
        st.subheader("Station ranking")

        st.dataframe(
            top_stations[
                ["gtfs_station_name", "degree", metric]
            ].rename(columns={
                "gtfs_station_name": "Station",
                "degree": "Degree",
                metric: selected_metric
            }),
            hide_index=True
        )

    with st.expander("Centrality correlations"):
        st.dataframe(
            data["centrality_correlations"].round(3)
        )

    st.caption(
        "Centrality measures describe structural importance, "
        "not actual passenger flows or station congestion."
    )

def render_accessibility_analysis(data):
    """Display station-level accessibility and reachable destinations."""

    stations = data["stations"].copy()
    travel_times = data["travel_times"]

    st.subheader("Network Accessibility")

    station_options = (
        stations.sort_values("gtfs_station_name")
        .set_index("gtfs_station_id")["gtfs_station_name"]
        .to_dict()
    )

    station_ids = list(station_options)

    left, right = st.columns(2)

    with left:
        origin = st.selectbox(
            "Departure station",
            options=station_ids,
            format_func=lambda value: station_options[value],
            index=station_ids.index("IDFM:71264"),
            key="accessibility_origin"
        )

    with right:
        threshold = st.slider(
            "Maximum travel time (minutes)",
            min_value=5,
            max_value=45,
            value=20,
            step=1
        )

    stations["travel_time_min"] = (
        stations["gtfs_station_id"]
        .map(travel_times.loc[origin]) / 60
    )

    stations["reachable"] = (
        stations["travel_time_min"] <= threshold
    )

    destinations = stations.loc[
        stations["gtfs_station_id"] != origin
    ].copy()

    reachable_count = int(destinations["reachable"].sum())

    cols = st.columns(4)

    cols[0].metric(
        "Reachable stations",
        f"{reachable_count}/{len(destinations)}"
    )

    cols[1].metric(
        "Network accessibility",
        f"{reachable_count / len(destinations):.1%}"
    )

    cols[2].metric(
        "Mean travel time",
        f"{destinations['travel_time_min'].mean():.2f} min"
    )

    cols[3].metric(
        "Maximum travel time",
        f"{destinations['travel_time_min'].max():.2f} min"
    )

    stations["color"] = [
        [255, 215, 0, 255] if station_id == origin
        else [46, 204, 113, 230] if reachable
        else [231, 76, 60, 180]
        for station_id, reachable in zip(
            stations["gtfs_station_id"],
            stations["reachable"]
        )
    ]

    stations["radius"] = np.where(
        stations["gtfs_station_id"] == origin,
        220,
        65
    )

    stations["travel_time_min"] = (
        stations["travel_time_min"].round(2)
    )

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=stations,
        get_position="[longitude, latitude]",
        get_radius="radius",
        get_fill_color="color",
        radius_min_pixels=3,
        radius_max_pixels=18,
        pickable=True
    )

    st.pydeck_chart(
        pdk.Deck(
            layers=[station_layer],
            initial_view_state=pdk.ViewState(
                latitude=48.82,
                longitude=2.3522,
                zoom=9.8,
                pitch=0
            ),
            map_provider="carto",
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={
                "html": (
                    "<b>{gtfs_station_name}</b>"
                    "<br>Travel time: {travel_time_min} min"
                    "<br>Reachable: {reachable}"
                )
            }
        ),
        height=650
    )

    st.markdown(
        "🟡 Departure station · "
        "🟢 Reachable station · "
        "🔴 Outside time threshold"
    )

    left, right = st.columns(2)

    with left:
        st.subheader("Most accessible stations")

        st.dataframe(
            stations.nsmallest(10, "mean_travel_time_min")[
                ["gtfs_station_name", "mean_travel_time_min"]
            ].rename(columns={
                "gtfs_station_name": "Station",
                "mean_travel_time_min": "Mean travel time (min)"
            }).round(2),
            hide_index=True
        )

    with right:
        st.subheader("Least accessible stations")

        st.dataframe(
            stations.nlargest(10, "mean_travel_time_min")[
                ["gtfs_station_name", "mean_travel_time_min"]
            ].rename(columns={
                "gtfs_station_name": "Station",
                "mean_travel_time_min": "Mean travel time (min)"
            }).round(2),
            hide_index=True
        )

    with st.expander("Destination travel times"):
        st.dataframe(
            destinations[
                ["gtfs_station_name", "travel_time_min", "reachable"]
            ].sort_values("travel_time_min").rename(columns={
                "gtfs_station_name": "Station",
                "travel_time_min": "Travel time (min)",
                "reachable": "Reachable"
            }).round(2),
            hide_index=True
        )

    st.caption(
        "Travel times represent theoretical minimum running "
        "times, excluding waiting, dwell and transfer times. "
        "Accessibility is calculated over metro stations, "
        "not geographical areas or population."
    )

def render_route_planner(data, graph):
    """Compute and visualize a weighted shortest path."""

    st.subheader("Metro Route Planner")

    stations = data["stations"].copy()

    station_options = (
        stations.sort_values("gtfs_station_name")
        .set_index("gtfs_station_id")["gtfs_station_name"]
        .to_dict()
    )

    station_ids = list(station_options)

    left, right = st.columns(2)

    with left:
        origin = st.selectbox(
            "Departure station",
            options=station_ids,
            format_func=lambda value: station_options[value],
            index=list(station_options.values()).index("Pont de Sèvres"),
            key="route_origin"
        )

    with right:
        destination = st.selectbox(
            "Arrival station",
            options=station_ids,
            format_func=lambda value: station_options[value],
            index=list(station_options.values()).index("Pointe du Lac"),
            key="route_destination"
        )

    if origin == destination:
        st.info("Please select two different stations.")
        return

    path = nx.dijkstra_path(
        graph,
        origin,
        destination,
        weight="weight"
    )

    travel_time = nx.path_weight(
        graph,
        path,
        weight="weight"
    )

    cols = st.columns(3)

    cols[0].metric(
        "Theoretical travel time",
        f"{travel_time / 60:.2f} min"
    )

    cols[1].metric("Stations along route", len(path))
    cols[2].metric("Segments", len(path) - 1)

    background_paths = [
        {
            "path": [
                [
                    graph.nodes[node]["longitude"],
                    graph.nodes[node]["latitude"]
                ]
                for node in [source, target]
            ]
        }
        for source, target in graph.edges()
    ]

    route_path = [
        {
            "path": [
                [
                    graph.nodes[node]["longitude"],
                    graph.nodes[node]["latitude"]
                ]
                for node in path
            ]
        }
    ]

    stations["color"] = [
        [46, 204, 113, 255] if node == origin
        else [231, 76, 60, 255] if node == destination
        else [52, 152, 219, 255] if node in path
        else [150, 150, 150, 100]
        for node in stations["gtfs_station_id"]
    ]

    stations["radius"] = [
        200 if node in [origin, destination]
        else 90 if node in path
        else 30
        for node in stations["gtfs_station_id"]
    ]

    background_layer = pdk.Layer(
        "PathLayer",
        data=background_paths,
        get_path="path",
        get_color=[150, 150, 150, 100],
        get_width=1,
        width_units="pixels",
        width_min_pixels = 1,
        width_max_pixels = 1,
        pickable = False
    )

    route_layer = pdk.Layer(
        "PathLayer",
        data=route_path,
        get_path="path",
        get_color=[0, 170, 255, 255],
        get_width=5,
        width_units="pixels",
        width_min_pixels = 5,
        width_max_pixels = 5,
        joint_rounded = True,
        cap_rounded = True,
        pickable = False
    )

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=stations,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_radius="radius",
        radius_min_pixels=3,
        radius_max_pixels=12,
        stroked=True,
        get_line_color=[30, 30, 30, 200],
        line_width_min_pixels=1,
        pickable=True
    )

    st.pydeck_chart(
        pdk.Deck(
            layers=[
                background_layer,
                route_layer,
                station_layer
            ],
            initial_view_state=pdk.ViewState(
                latitude=48.8566,
                longitude=2.3522,
                zoom=10.6,
                pitch=0,
                bearing = 0
            ),
            map_provider="carto",
            map_style="https://basemaps.cartocdn.com/gl/dark-matter-gl-style/style.json",
            tooltip={
                "html": "<b>{gtfs_station_name}</b>"
            }
        ),
        height=650
    )

    st.markdown(
        "🟢 Departure · 🔵 Shortest path · 🔴 Arrival"
    )

    route_details = []
    cumulative_time = 0

    for i, node in enumerate(path):

        if i > 0:
            previous = path[i - 1]

            segment_time = graph[previous][node]["weight"]
            lines = graph[previous][node]["lines"]

            cumulative_time += segment_time

        else:
            segment_time = 0
            lines = "—"

        route_details.append({
            "Step": i + 1,
            "Station": station_options[node],
            "Segment lines": lines,
            "Segment time (s)": segment_time,
            "Cumulative time (min)": round(
                cumulative_time / 60, 2
            )
        })

    st.subheader("Route details")

    st.dataframe(
        pd.DataFrame(route_details),
        hide_index=True
    )

    st.caption(
        "Routes are calculated using Dijkstra's algorithm "
        "on a simplified undirected graph. Travel times "
        "exclude waiting, dwell and transfer times. "
        "The displayed route is not an operational "
        "journey recommendation."
    )

def render_network_robustness(data, graph):
    """Visualize the impact of a complete station removal."""

    st.subheader("Network Robustness")

    stations = data["stations"].copy()

    station_options = (
        stations.sort_values("gtfs_station_name")
        .set_index("gtfs_station_id")["gtfs_station_name"]
        .to_dict()
    )

    station_ids = list(station_options)

    selected_station = st.selectbox(
        "Station to remove",
        options=station_ids,
        format_func=lambda node: station_options[node],
        index=list(station_options.values()).index("Maison Blanche"),
        key="robustness_station"
    )

    result = stations.loc[
        stations["gtfs_station_id"] == selected_station
    ].iloc[0]

    disrupted_graph = graph.copy()
    disrupted_graph.remove_node(selected_station)

    components = sorted(
        nx.connected_components(disrupted_graph),
        key=len,
        reverse=True
    )

    main_component = components[0]

    disconnected = (
        set(disrupted_graph.nodes()) - main_component
    )

    cols = st.columns(3)

    cols[0].metric(
        "Connected components",
        len(components)
    )

    cols[1].metric(
        "Disconnected stations",
        len(disconnected)
    )

    cols[2].metric(
        "Unreachable station pairs",
        f"{result['unreachable_pairs_pct']:.2f}%"
    )

    cols = st.columns(3)

    cols[0].metric(
        "Affected reachable pairs",
        f"{result['affected_reachable_pairs_pct']:.2f}%"
    )

    cols[1].metric(
        "Mean additional travel time",
        f"{result['mean_delay_min']:.2f} min"
    )

    cols[2].metric(
        "Maximum additional travel time",
        f"{result['max_delay_min']:.2f} min"
    )

    stations["color"] = [
        [255, 215, 0, 255] if node == selected_station
        else [231, 76, 60, 255] if node in disconnected
        else [52, 152, 219, 200]
        for node in stations["gtfs_station_id"]
    ]

    stations["radius"] = [
        200 if node == selected_station
        else 120 if node in disconnected
        else 45
        for node in stations["gtfs_station_id"]
    ]

    paths = []

    for source, target in disrupted_graph.edges():

        paths.append({
            "path": [
                [
                    graph.nodes[node]["longitude"],
                    graph.nodes[node]["latitude"]
                ]
                for node in [source, target]
            ],
            "color": (
                [231, 76, 60, 255]
                if source in disconnected
                else [100, 150, 190, 120]
            )
        })

    path_layer = pdk.Layer(
        "PathLayer",
        data=paths,
        get_path="path",
        get_color="color",
        get_width=2,
        width_units="pixels",
        width_min_pixels=2,
        width_max_pixels=2
    )

    station_layer = pdk.Layer(
        "ScatterplotLayer",
        data=stations,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_radius="radius",
        radius_min_pixels=3,
        radius_max_pixels=12,
        stroked=True,
        get_line_color=[30, 30, 30, 200],
        line_width_min_pixels=1,
        pickable=True
    )

    st.pydeck_chart(
        pdk.Deck(
            layers=[path_layer, station_layer],
            initial_view_state=pdk.ViewState(
                latitude=48.8566,
                longitude=2.3522,
                zoom=10.4,
                pitch=0
            ),
            map_provider="carto",
            map_style=(
                "https://basemaps.cartocdn.com/gl/"
                "dark-matter-gl-style/style.json"
            ),
            tooltip={
                "html": "<b>{gtfs_station_name}</b>"
            }
        ),
        height=650
    )

    st.markdown(
        "🟡 Removed station · "
        "🔴 Disconnected stations · "
        "🔵 Main network"
    )

    if disconnected:

        st.warning(
            f"{len(disconnected)} stations are separated "
            "from the main network."
        )

        st.dataframe(
            stations.loc[
                stations["gtfs_station_id"].isin(disconnected),
                ["gtfs_station_name"]
            ].rename(columns={
                "gtfs_station_name": "Disconnected station"
            }).sort_values("Disconnected station"),
            hide_index=True
        )

    else:
        st.success(
            "All remaining stations are still connected."
        )

    st.subheader("Network vulnerability ranking")

    metrics = {
        "Connectivity loss (%)": "unreachable_pairs_pct",
        "Mean additional travel time (min)": "mean_delay_min",
        "Maximum additional travel time (min)": "max_delay_min",
        "Disconnected stations": "disconnected_stations",
        "Affected reachable pairs (%)": "affected_reachable_pairs_pct"
    }

    selected_metric = st.selectbox(
        "Vulnerability indicator",
        options=list(metrics),
        key="vulnerability_metric"
    )

    metric = metrics[selected_metric]

    ranking = stations.nlargest(15, metric)

    st.bar_chart(
        ranking,
        x="gtfs_station_name",
        y=metric,
        horizontal=True,
        sort=f"-{metric}"
    )

    st.caption(
        "This simulation removes a station and all its "
        "incident connections. It represents a complete "
        "structural interruption rather than a station "
        "closure where trains continue to operate. "
        "Travel times exclude waiting, dwell and transfers. "
        "Unreachable pairs are excluded from delay statistics."
    )