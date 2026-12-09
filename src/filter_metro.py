import pandas as pd
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_DIR / "data" / "raw" / "gtfs"
OUTPUT_DIR = PROJECT_DIR / "data" / "processed" / "metro"

# Check for existing outputs before reading the feed
for name in ("metro_routes.csv", "metro_trips.csv", "metro_stop_times.csv"):
    if (OUTPUT_DIR / name).exists():
        raise FileExistsError(OUTPUT_DIR / name)

# Load GTFS data
routes = pd.read_csv(DATA_DIR / "routes.txt")
trips = pd.read_csv(DATA_DIR / "trips.txt")

# Select metro routes
metro_routes = routes[routes["route_type"] == 1]

# Select metro trips
metro_trips = trips[
    trips["route_id"].isin(metro_routes["route_id"])
]

trip_ids = set(metro_trips["trip_id"])

# Filter stop times using chunks
chunks = []

for chunk in pd.read_csv(
    DATA_DIR / "stop_times.txt",
    chunksize=500_000
):
    filtered = chunk[chunk["trip_id"].isin(trip_ids)]
    chunks.append(filtered)

metro_stop_times = pd.concat(chunks, ignore_index=True)

# Export filtered datasets without overwriting existing files
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
metro_routes.to_csv(OUTPUT_DIR / "metro_routes.csv", index=False, mode="x")
metro_trips.to_csv(OUTPUT_DIR / "metro_trips.csv", index=False, mode="x")
metro_stop_times.to_csv(OUTPUT_DIR / "metro_stop_times.csv", index=False, mode="x")

# Display statistics
print("Metro routes:", len(metro_routes))
print("Metro trips:", len(metro_trips))
print("Metro stop times:", len(metro_stop_times))
print("Metro lines:", metro_routes["route_short_name"].tolist())
