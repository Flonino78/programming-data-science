# Paris Metro Digital Twin

An interactive digital twin of the Paris Metro combining public transport schedules, historical passenger demand, statistical analysis, machine learning, spatial clustering and graph theory.

Developed as part of the **Programming in Data Science** engineering course at ESILV.

## Research Question

> To what extent does the Paris Metro's transport supply meet passenger demand, and how do spatial patterns, network structure and temporal dynamics influence its accessibility and resilience?

## Project Overview

| Indicator | Value |
|---|---:|
| Metro lines | 16 |
| Metro stations | 321 |
| Interchange stations | 61 |
| GTFS scheduled trips | 33,704 |
| GTFS stop-time records | 832,586 |
| Historical demand coverage | 2021–2026 |
| Analytical queries | 4 |
| Interactive dashboard pages | 6 |

The project follows a Knowledge Discovery in Databases (KDD) methodology, from data acquisition and preprocessing to analytical modelling, evaluation and interactive visualization.

## Data Sources

All transport datasets originate from Île-de-France Mobilités Open Data.

- **GTFS:** routes, trips, stops, stop times and service calendars.
- **Daily passenger validations:** historical station-level passenger demand.
- **Hourly passenger profiles:** distribution of passenger validations by time slot and day type.

The GTFS snapshot covers November 20 to December 19, 2026. Historical passenger demand extends from January 2021 to June 2026 for forecasting.

Source: https://data.iledefrance-mobilites.fr/

Raw and processed datasets are excluded from Git and distributed separately through GitHub Releases.

## Analytical Methodology

### Query 1 — Supply and Demand Analysis

Evaluation of the relationship between scheduled transport supply and passenger demand.

Methods:

- Temporal and spatial aggregation.
- Descriptive statistics.
- Demand pressure indicators.
- Regression analysis.
- Spatial autocorrelation using Moran's I.
- Hourly supply-demand distribution comparison.

Key findings:

- Passenger demand is unevenly distributed across stations and time periods.
- Terminal stations generally exhibit higher demand pressure.
- Evening passenger demand represents a greater proportion of daily activity than scheduled departures.
- Temporal supply-demand imbalance exhibits significant spatial autocorrelation.

Demand pressure is defined as passenger validations per scheduled boardable departure. It is a proxy indicator, not a direct measurement of train occupancy or saturation.

### Query 2 — Advanced Network Analysis

Representation of the metro network as a weighted graph using NetworkX.

Methods:

- Degree, betweenness, closeness and eigenvector centrality.
- Dijkstra's shortest-path algorithm.
- All-pairs travel-time estimation.
- Articulation point and bridge detection.
- Structural robustness analysis.

Key results:

| Indicator | Result |
|---|---:|
| Graph nodes | 321 |
| Graph edges | 381 |
| Connected components | 1 |
| Average modelled shortest-path time | 13.79 min |
| Station pairs reachable within 20 minutes | 82.94% |
| Articulation points | 115 |
| Bridges | 121 |

Travel times represent simplified running-time estimates and exclude waiting times, transfer penalties and operational disruptions.

### Query 3 — Demand Forecasting

Prediction of daily metro passenger demand using historical observations and calendar features.

Models:

- Naive baseline.
- Seasonal naive baseline.
- SARIMAX.
- XGBoost.

The evaluation follows a chronological train-validation-test split to preserve temporal consistency.

| Dataset | Period |
|---|---|
| Training | 2021–2024 |
| Validation | 2025 |
| Testing | January–June 2026 |

The analysis includes model comparison, forecasting accuracy, multi-horizon evaluation, feature importance and prediction intervals.

### Query 4 — Spatial Clustering

Identification of station profiles based on geographical location and passenger demand characteristics.

Methods:

- Feature engineering.
- Feature standardization.
- K-Means clustering.
- Hierarchical clustering.
- Silhouette score.
- Davies-Bouldin index.
- Calinski-Harabasz index.

The selected spatial-behavioral K-Means model identifies three station profiles.

| Cluster | Stations |
|---|---:|
| Weekday evening-oriented | 113 |
| Peripheral morning-oriented | 112 |
| Central all-week activity | 80 |
| Total | 305 |

The selected model achieves a silhouette score of approximately 0.240. The clusters should therefore be interpreted as exploratory behavioral profiles rather than sharply separated station categories.

## Interactive Dashboard

The Streamlit dashboard provides six interactive analytical pages.

| Page | Description |
|---|---|
| Network Overview | Geographic exploration of metro lines and stations |
| Digital Twin | Animated simulation of scheduled train movements |
| Supply & Demand | Comparison of transport supply and passenger demand |
| Demand Forecasting | Historical demand, model evaluation and forecasts |
| Spatial Clustering | Geographic visualization of station profiles |
| Network Analysis | Centrality, accessibility, route planning and structural robustness |

### Digital Twin Simulation

The simulation reconstructs scheduled train trajectories using official GTFS data.

Features:

- Date-specific service calendars.
- Continuous train position interpolation.
- Client-side JavaScript animation.
- Adjustable simulation speed.
- Interactive geographic map.
- Simulated train activity indicators.
- Train status and next-station information.

### Numerical Validation

The Python and JavaScript simulation engines were compared at nine timestamps on November 23, 2026.

| Metric | Result |
|---|---:|
| Matching aggregate indicators | 27/27 |
| Compared train positions | 2,412 |
| Mismatches | 0 |
| Maximum coordinate error | 0 degrees |
| Observed animation frequency during validation | 30 FPS |

## Repository Structure

```text
paris-metro-project/
├── data/
│   ├── raw/
│   │   ├── gtfs/
│   │   └── validations/
│   └── processed/
│       ├── metro/
│       └── integrated/
├── notebooks/
│   ├── 01_gtfs_exploration.ipynb
│   ├── 02_validations_exploration.ipynb
│   ├── 03_data_integration.ipynb
│   ├── 04_supply_demand_analysis.ipynb
│   ├── 05_demand_forecasting.ipynb
│   ├── 06_spatial_clustering.ipynb
│   ├── 07_network_analysis.ipynb
│   └── paris_metro_digital_twin_final.ipynb
├── dashboard/
│   ├── app.py
│   ├── components/
│   └── frontend/
├── results/
│   ├── clustering/
│   ├── forecasting/
│   └── network/
├── src/
├── docs/
├── setup_data.py
├── requirements.txt
└── README.md
```

## Installation

### Prerequisites

- Python 3.12 or later.
- Git.
- At least 3 GB of available disk space.
- Internet connection for dataset installation and online map resources.

### 1. Clone the repository

```bash
git clone https://github.com/Flonino78/paris-metro-project.git
cd paris-metro-project
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Download and install datasets

```bash
python setup_data.py
```

The installation script downloads the dataset archive from GitHub Releases, verifies its SHA-256 checksum and extracts the required datasets into the project directory.

### 4. Launch the dashboard

```bash
python -m streamlit run dashboard/app.py
```

Open the local URL displayed in the terminal.

### 5. Run the final notebook

```bash
python -m jupyter notebook notebooks/paris_metro_digital_twin_final.ipynb
```

The consolidated notebook is the main academic deliverable. The seven specialized notebooks are retained for methodological transparency and detailed exploration.

## Technologies

| Category | Technologies |
|---|---|
| Programming | Python, JavaScript |
| Data processing | Pandas, NumPy, PyArrow |
| Statistical analysis | Statsmodels, SciPy |
| Machine learning | Scikit-learn, XGBoost |
| Network analysis | NetworkX |
| Visualization | Matplotlib, Seaborn |
| Dashboard | Streamlit, PyDeck |
| Geographic visualization | Deck.gl, MapLibre, OpenStreetMap |
| Development | Jupyter, Git, GitHub |

## Limitations

- Train movements are simulated from scheduled GTFS data rather than live GPS positions.
- Linear interpolation between stations approximates train trajectories.
- Passenger validations do not measure actual train occupancy.
- Hourly passenger demand is estimated from aggregated temporal profiles.
- Historical demand and scheduled supply originate from different observation periods.
- Graph-based travel times exclude waiting times and transfer penalties.
- Station clustering provides exploratory profiles with limited separation.
- Forecasting accuracy decreases as the prediction horizon increases.
- Geographic visualization depends on external online resources.

## Conclusion

The Paris Metro Digital Twin integrates multiple transport datasets and analytical methods into a unified decision-support prototype.

The project demonstrates how statistical analysis, machine learning, spatial analysis and graph theory can complement traditional transport indicators to improve understanding of passenger demand, network accessibility and structural resilience.

## Academic Context

- Institution: ESILV — École Supérieure d'Ingénieurs Léonard de Vinci.
- Course: Programming in Data Science.
- Academic year: 2026–2027.
- Specialization: Data and Artificial Intelligence.

## Acknowledgements

Transport data provided by Île-de-France Mobilités.

Map data © OpenStreetMap contributors.