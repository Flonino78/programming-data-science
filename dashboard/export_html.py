#!/usr/bin/env python3
"""Export the Paris Metro Streamlit dashboard as a Moodle-ready HTML file.

Run from the repository root with: python dashboard/export_html.py
The source Streamlit application is only read; this script writes
``Leon dashboard.html`` at the repository root.
"""

from __future__ import annotations

import base64
import html
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "LEON_dashboard.html"
RESULTS = ROOT / "results"
DATA = ROOT / "data" / "processed" / "integrated"
GITHUB = "https://github.com/Flonino78/programming-data-science"
COLORS = {0: "#66c2a5", 1: "#8da0cb", 2: "#fc8d62"}
CLUSTER_NAMES = {
    0: "Weekday evening-oriented",
    1: "Peripheral morning-oriented",
    2: "Central all-week activity",
}


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing project result: {path.relative_to(ROOT)}")
    return pd.read_csv(path)


def chart_image(draw, *, figsize=(9, 3.2)) -> str:
    fig, ax = plt.subplots(figsize=figsize, dpi=150)
    fig.patch.set_facecolor("#111827")
    ax.set_facecolor("#111827")
    draw(ax)
    ax.tick_params(colors="#cbd5e1", labelsize=8)
    ax.xaxis.label.set_color("#cbd5e1")
    ax.yaxis.label.set_color("#cbd5e1")
    ax.title.set_color("#f8fafc")
    for spine in ax.spines.values():
        spine.set_color("#334155")
    ax.grid(color="#334155", alpha=0.5, linewidth=0.6)
    fig.tight_layout()
    from io import BytesIO

    stream = BytesIO()
    fig.savefig(stream, format="png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode("ascii")


def image_card(title: str, uri: str, alt: str = "") -> str:
    return (
        f'<figure class="chart"><figcaption>{html.escape(title)}</figcaption>'
        f'<img src="{uri}" alt="{html.escape(alt or title)}"></figure>'
    )


def metric(label: str, value: str, note: str = "") -> str:
    return (
        '<div class="metric"><div class="metric-value">'
        + html.escape(value)
        + '</div><div class="metric-label">'
        + html.escape(label)
        + '</div>'
        + (f'<small>{html.escape(note)}</small>' if note else "")
        + "</div>"
    )


def table(frame: pd.DataFrame, max_rows: int = 12) -> str:
    shown = frame.head(max_rows).copy()
    return '<div class="table-wrap">' + shown.to_html(
        index=False, border=0, classes="data-table", escape=True, na_rep="—"
    ) + "</div>"


def build_animation() -> str:
    """Use the project's own trajectory serializer and animation renderer."""
    try:
        sys.path.insert(0, str(ROOT / "dashboard"))
        from components.simulation import prepare_train_trajectories
        from components.animated_map import prepare_animation_data

        trajectories = prepare_train_trajectories(pd.Timestamp("2026-11-23").date())
        lines = sorted({str(train["line"]) for train in trajectories})
        data = prepare_animation_data(trajectories, lines)
        frontend = ROOT / "dashboard" / "frontend"
        markup = (frontend / "animation.html").read_text(encoding="utf-8")
        javascript = (frontend / "animation.js").read_text(encoding="utf-8")
        safe_json = json.dumps(data, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
        markup = markup.replace("/* SIMULATION_DATA */", f"const simulationData = {safe_json};")
        markup = markup.replace("/* ANIMATION_SCRIPT */", javascript)
        return (
            '<div class="animation-note">Simulation based on the project GTFS schedule '
            'for 23 November 2026. Interactive map libraries load from a CDN and need '
            'an internet connection.</div><div class="animation-frame">'
            + markup
            + "</div>"
        )
    except Exception as exc:  # Keep the six analytical sections exportable if optional runtime deps are absent.
        return (
            '<div class="notice">The reusable simulation could not be embedded on this '
            f"computer ({html.escape(type(exc).__name__)}). The dashboard sections and "
            'saved analytical results are still included. To add the animation, install '
            'the project requirements and run this export again.</div>'
        )


def main() -> None:
    overview = pd.read_parquet(DATA / "stations.parquet")
    edges = pd.read_parquet(DATA / "network_edges.parquet")
    demand = pd.read_parquet(DATA / "daily_demand.parquet")

    network_uri = chart_image(
        lambda ax: (
            [
                ax.plot(
                    [row.longitude_a, row.longitude_b],
                    [row.latitude_a, row.latitude_b],
                    color="#" + str(row.route_color).lstrip("#"),
                    linewidth=1.0,
                    alpha=0.8,
                )
                for row in edges.itertuples()
            ],
            ax.scatter(overview.longitude, overview.latitude, s=3, c="#f8fafc", alpha=0.75),
            ax.set_title("Paris Metro network · GTFS geometry"),
            ax.set_xlabel("Longitude"),
            ax.set_ylabel("Latitude"),
            ax.set_aspect("equal", adjustable="datalim"),
        ),
        figsize=(9, 4.8),
    )

    assignments = read_csv(RESULTS / "clustering" / "station_clusters.csv")
    profiles = read_csv(RESULTS / "clustering" / "cluster_profiles.csv")
    cluster_uri = chart_image(
        lambda ax: (
            [
                ax.scatter(
                    part.longitude,
                    part.latitude,
                    s=9,
                    c=COLORS.get(int(cluster), "#94a3b8"),
                    label=CLUSTER_NAMES.get(int(cluster), f"Cluster {cluster}"),
                    alpha=0.8,
                )
                for cluster, part in assignments.groupby("cluster")
            ],
            ax.set_title("Observed station clusters"),
            ax.set_xlabel("Longitude"),
            ax.set_ylabel("Latitude"),
            ax.legend(frameon=False, labelcolor="#e2e8f0", fontsize=7),
            ax.set_aspect("equal", adjustable="datalim"),
        ),
        figsize=(8, 4.2),
    )

    historical = read_csv(RESULTS / "forecasting" / "historical_demand.csv")
    historical["date"] = pd.to_datetime(historical.date)
    forecast_uri = chart_image(
        lambda ax: (
            ax.plot(historical.date, historical.validations, color="#60a5fa", linewidth=1),
            ax.set_title("Historical daily passenger validations"),
            ax.set_ylabel("Validations"),
        ),
        figsize=(9, 3.3),
    )
    test_metrics = read_csv(RESULTS / "forecasting" / "test_metrics.csv").rename(
        columns={"Unnamed: 0": "Model"}
    )
    prediction = read_csv(RESULTS / "forecasting" / "test_predictions.csv")
    model_cols = [c for c in prediction.columns if c not in {"date", "actual"}]
    test_predictions = prediction.copy()
    test_predictions["date"] = pd.to_datetime(test_predictions.date)
    forecast_compare_uri = chart_image(
        lambda ax: (
            ax.plot(test_predictions.date, test_predictions.actual, label="Actual", color="#f8fafc", linewidth=1.2),
            *[
                ax.plot(test_predictions.date, test_predictions[col], label=col, linewidth=0.9)
                for col in model_cols
            ],
            ax.set_title("Forecast models · independent test period"),
            ax.legend(frameon=False, labelcolor="#e2e8f0", fontsize=7, ncol=2),
        ),
        figsize=(9, 3.6),
    )

    supply = pd.read_parquet(DATA / "transport_supply.parquet")
    calendar = pd.read_csv(ROOT / "data" / "raw" / "gtfs" / "calendar.txt", dtype={"service_id": str})
    exceptions = pd.read_csv(ROOT / "data" / "raw" / "gtfs" / "calendar_dates.txt", dtype={"service_id": str})
    selected_date = pd.Timestamp("2026-11-23")
    date_int = int(selected_date.strftime("%Y%m%d"))
    active = set(calendar.loc[(calendar.start_date <= date_int) & (calendar.end_date >= date_int) & (calendar.monday == 1), "service_id"])
    day_exceptions = exceptions.loc[exceptions.date == date_int]
    active |= set(day_exceptions.loc[day_exceptions.exception_type == 1, "service_id"])
    active -= set(day_exceptions.loc[day_exceptions.exception_type == 2, "service_id"])
    daily_supply = supply.loc[supply.service_id.astype(str).isin(active)].copy()
    if not daily_supply.empty:
        last_stop = daily_supply.groupby("trip_id").stop_sequence.transform("max")
        boardable = daily_supply.loc[daily_supply.stop_sequence.ne(last_stop)]
        line_counts = boardable.groupby("line").trip_id.size().sort_values(ascending=False)
        supply_uri = chart_image(
            lambda ax: (
                ax.bar(line_counts.index.astype(str), line_counts.values, color="#38bdf8"),
                ax.set_title("Scheduled boardable stop calls by line · 23 Nov 2026"),
                ax.set_ylabel("Stop calls"),
                ax.set_xlabel("Metro line"),
            ),
            figsize=(8, 3.4),
        )
        supply_metrics = [
            metric("Active scheduled trips", f"{daily_supply.trip_id.nunique():,}"),
            metric("Boardable stop calls", f"{len(boardable):,}"),
            metric("Stations served", f"{boardable.gtfs_station_id.nunique():,}"),
        ]
    else:
        supply_uri, supply_metrics = "", [metric("Scheduled service", "Unavailable")]

    network = read_csv(RESULTS / "network" / "station_indicators.csv")
    travel = pd.read_csv(RESULTS / "network" / "travel_time_matrix.csv", index_col=0)
    conn = read_csv(RESULTS / "network" / "network_edges.csv")
    central = network.nlargest(12, "betweenness_centrality")[["gtfs_station_name", "betweenness_centrality", "n_lines"]]
    network_uri2 = chart_image(
        lambda ax: (
            ax.barh(central.gtfs_station_name.iloc[::-1], central.betweenness_centrality.iloc[::-1], color="#a78bfa"),
            ax.set_title("Stations with highest betweenness centrality"),
            ax.set_xlabel("Betweenness centrality"),
        ),
        figsize=(8, 4.0),
    )
    # The matrix stores seconds. Count ordered off-diagonal station pairs with
    # a finite shortest path of at most 20 minutes, over all ordered pairs.
    times_seconds = travel.to_numpy(dtype=float)
    off_diagonal = ~np.eye(*times_seconds.shape, dtype=bool)
    valid_pairs = off_diagonal & np.isfinite(times_seconds)
    reachable20 = float(
        (valid_pairs & (times_seconds >= 0) & (times_seconds <= 20 * 60)).sum()
        / max(1, off_diagonal.sum())
        * 100
    )
    # Compute components from the original graph edges. station_indicators.csv
    # reports post-removal component counts for robustness, not the intact graph.
    import networkx as nx

    graph = nx.Graph()
    graph.add_nodes_from(network.gtfs_station_id.astype(str))
    graph.add_edges_from(
        zip(conn.source.astype(str), conn.target.astype(str))
    )
    components = nx.number_connected_components(graph)
    bridge_count = int(conn.is_bridge.astype(bool).sum()) if "is_bridge" in conn else 0

    nav = [
        ("overview", "Network Overview"),
        ("twin", "Digital Twin"),
        ("supply", "Supply & Demand"),
        ("forecast", "Demand Forecasting"),
        ("clusters", "Spatial Clustering"),
        ("analysis", "Network Analysis"),
    ]
    nav_html = "".join(f'<a href="#{key}">{html.escape(label)}</a>' for key, label in nav)
    sections = f"""
    <section id="overview"><div class="eyebrow">Network Overview</div><h2>Explore the Paris Metro</h2>
      <p>Network geometry and station data come from the project’s Île-de-France Mobilités GTFS snapshot.</p>
      <div class="metrics">{metric('Metro lines', str(edges.line.nunique()))}{metric('Stations', f'{len(overview):,}')}{metric('Interchanges', f'{int(overview.is_interchange.sum()):,}')}{metric('Demand coverage', f"{demand.date.dt.year.nunique()} years", "Historical validations")}</div>
      {image_card('Reconstructed route geometry', network_uri)}
      <p class="source">Source: project GTFS and integrated station data.</p></section>
    <section id="twin"><div class="eyebrow">Digital Twin</div><h2>Scheduled train movement</h2>
      <p>Play, pause, reset, change speed, or move through the service day. Train trajectories are generated from the same GTFS schedule used by the Streamlit dashboard.</p>
      {build_animation()}
      <p class="source">Simulation is a schedule-based model, not a live operational feed.</p></section>
    <section id="supply"><div class="eyebrow">Query 1 · Supply and Demand</div><h2>Scheduled service alongside passenger demand</h2>
      <p>The dashboard’s supply-demand view compares 2025 validation averages with a selected 2026 GTFS service day. Endpoint stops are excluded from boardable departures.</p>
      <div class="metrics">{''.join(supply_metrics)}</div>{image_card('Service by metro line · 23 November 2026', supply_uri)}
      <div class="notice">The validations-per-departure ratio is a proxy for demand pressure. It does not measure train occupancy or actual crowding.</div></section>
    <section id="forecast"><div class="eyebrow">Query 2 · Demand Forecasting</div><h2>Historical demand and model evaluation</h2>
      <p>Saved notebook exports are shown below. The independent test period is January–June 2026; models are evaluated on a chronological split.</p>
      {image_card('Historical daily demand', forecast_uri)}{image_card('Actual demand and saved model predictions', forecast_compare_uri)}
      <h3>Independent test metrics</h3>{table(test_metrics.round(3), 20)}
      <p class="source">The plots and metrics are embedded from results/forecasting.</p></section>
    <section id="clusters"><div class="eyebrow">Query 3 · Spatial Clustering</div><h2>Three exploratory station profiles</h2>
      <p>Station assignments and profiles are the saved results from the selected spatial-behavioral K-Means model. Interpret these as exploratory profiles rather than sharply separated categories.</p>
      <div class="metrics">{''.join(metric(CLUSTER_NAMES.get(int(k), f'Cluster {k}'), f'{int(n):,} stations') for k,n in assignments.cluster.value_counts().sort_index().items())}</div>
      {image_card('Station locations by assigned cluster', cluster_uri)}<h3>Cluster profiles</h3>{table(profiles, 12)}</section>
    <section id="analysis"><div class="eyebrow">Query 4 · Network Analysis</div><h2>Connectivity, accessibility and resilience</h2>
      <p>The weighted graph uses modeled running times between adjacent stations. Journey times omit waiting, transfer penalties and operational disruptions.</p>
      <div class="metrics">{metric('Graph stations', f'{network.gtfs_station_id.nunique():,}')}{metric('Connected components', str(components))}{metric('Pairs reachable within 20 min', f'{reachable20:.1f}%')}{metric('Bridge edges', f'{bridge_count:,}')}</div>
      {image_card('Highest betweenness centrality', network_uri2)}<h3>Central stations</h3>{table(central.rename(columns={'gtfs_station_name':'Station','betweenness_centrality':'Betweenness','n_lines':'Lines'}).round(4), 12)}</section>
    """
    html_doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Leon dashboard · Paris Metro Digital Twin</title><style>
    :root{{--bg:#0b1120;--panel:#111827;--line:#243247;--text:#e5edf7;--muted:#9aabc0;--accent:#38bdf8}}*{{box-sizing:border-box}}html{{scroll-behavior:smooth}}body{{margin:0;background:var(--bg);color:var(--text);font:15px/1.6 Inter,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}}.layout{{display:grid;grid-template-columns:245px minmax(0,1fr);min-height:100vh}}aside{{position:sticky;top:0;height:100vh;padding:28px 18px;border-right:1px solid var(--line);background:#0d1524}}.brand{{font-size:18px;font-weight:750;margin:4px 10px 24px}}.brand span{{color:var(--accent)}}nav{{display:grid;gap:6px}}nav a{{padding:10px 12px;color:var(--muted);text-decoration:none;border-radius:8px}}nav a:hover{{background:#182438;color:white}}main{{max-width:1180px;width:100%;margin:auto;padding:45px clamp(20px,5vw,70px) 90px}}header{{padding:8px 0 32px;border-bottom:1px solid var(--line);margin-bottom:26px}}.tag,.eyebrow{{font-size:11px;text-transform:uppercase;letter-spacing:.13em;color:var(--accent);font-weight:700}}h1{{font-size:clamp(32px,5vw,54px);line-height:1.08;margin:12px 0}}h2{{font-size:29px;margin:6px 0 12px}}h3{{margin:28px 0 10px}}p{{color:#c3cede;max-width:850px}}.sub{{color:var(--muted)}}section{{padding:36px 0 46px;border-bottom:1px solid var(--line);scroll-margin-top:20px}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:22px 0}}.metric{{background:var(--panel);border:1px solid var(--line);border-radius:11px;padding:17px}}.metric-value{{font-size:25px;font-weight:750}}.metric-label{{color:#c2cede;font-size:13px}}small,.source{{display:block;color:var(--muted);font-size:12px;margin-top:8px}}.chart{{margin:20px 0 26px;background:var(--panel);border:1px solid var(--line);padding:16px;border-radius:12px}}.chart figcaption{{font-weight:650;margin:0 0 12px}}.chart img{{display:block;width:100%;height:auto;border-radius:5px}}.notice,.animation-note{{border:1px solid #475569;background:#172235;border-radius:9px;padding:13px 15px;color:#cbd5e1;margin:18px 0}}.animation-frame{{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#0e1117}}.animation-frame iframe{{display:block;width:100%;height:900px;border:0}}.table-wrap{{overflow:auto;border:1px solid var(--line);border-radius:10px;margin:12px 0}}table.data-table{{width:100%;border-collapse:collapse;font-size:13px}}.data-table th,.data-table td{{padding:9px 11px;text-align:left;border-bottom:1px solid var(--line);white-space:nowrap}}.data-table th{{color:#9ccdf0;background:#172235}}.data-table tr:last-child td{{border:0}}footer{{padding-top:26px;color:var(--muted);font-size:13px}}footer a{{color:#7dd3fc}}@media(max-width:760px){{.layout{{display:block}}aside{{height:auto;position:relative;padding:14px}}nav{{display:flex;overflow:auto}}nav a{{white-space:nowrap}}main{{padding:24px 16px 60px}}.animation-frame iframe{{height:760px}}}}
    </style></head><body><div class="layout"><aside><div class="brand">🚇 <span>Paris Metro</span><br>Digital Twin</div><nav>{nav_html}</nav></aside><main><header><div class="tag">Programming in Data Science · ESILV</div><h1>Paris Metro Digital Twin</h1><p class="sub">Interactive transport network simulation and passenger demand analytics</p><p><a href="{GITHUB}" target="_blank" rel="noopener">View project on GitHub ↗</a></p></header>{sections}<footer>Built from the project’s Streamlit components and saved results. <a href="{GITHUB}" target="_blank" rel="noopener">Source repository</a></footer></main></div></body></html>"""
    OUT.write_text(html_doc, encoding="utf-8")
    print(f"Created {OUT}")
    print(f"Size: {OUT.stat().st_size / 1024 / 1024:.2f} MB")


if __name__ == "__main__":
    main()
