class SimulationClock {
    constructor(startTime, endTime) {
        this.startTime = startTime;
        this.endTime = endTime;
        this.currentTime = startTime;
        this.speed = 60;
        this.running = false;
        this.lastTimestamp = null;
    }

    play() {
        if (this.currentTime >= this.endTime) {
            this.currentTime = this.startTime;
        }

        this.running = true;
        this.lastTimestamp = null;
    }

    pause() {
        this.running = false;
        this.lastTimestamp = null;
    }

    reset() {
        this.pause();
        this.currentTime = this.startTime;
    }

    seek(seconds) {
        this.currentTime = Math.max(
            this.startTime,
            Math.min(seconds, this.endTime)
        );

        this.lastTimestamp = null;
    }

    setSpeed(speed) {
        this.speed = Number(speed);
        this.lastTimestamp = null;
    }

    update(timestamp) {
        if (!this.running) return;

        if (this.lastTimestamp !== null) {
            const deltaTime =
                (timestamp - this.lastTimestamp) / 1000;

            this.currentTime += deltaTime * this.speed;
        }

        this.lastTimestamp = timestamp;

        if (this.currentTime >= this.endTime) {
            this.currentTime = this.endTime;
            this.pause();
        }
    }

    formatTime() {
        const total = Math.floor(this.currentTime);

        const hours = Math.floor(total / 3600);
        const minutes = Math.floor((total % 3600) / 60);
        const seconds = total % 60;

        return [hours, minutes, seconds]
            .map(value => String(value).padStart(2, "0"))
            .join(":");
    }
}

function searchSortedRight(array, value) {
    let left = 0;
    let right = array.length;

    while (left < right) {
        const mid = Math.floor((left + right) / 2);

        if (array[mid] <= value) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }

    return left;
}

function computeTrainPositions(trains, currentTime) {
    const positions = [];

    for (const train of trains) {
        const arrivals = train.arrivals;
        const departures = train.departures;
        const n = arrivals.length;

        if (
            currentTime < arrivals[0] ||
            currentTime >= departures[n - 1]
        ) {
            continue;
        }

        const i = searchSortedRight(
            arrivals,
            currentTime
        ) - 1;

        let latitude = train.latitudes[i];
        let longitude = train.longitudes[i];

        let status = "Stopped";

        if (
            currentTime >= departures[i] &&
            i < n - 1
        ) {
            const duration =
                arrivals[i + 1] - departures[i];

            if (duration > 0) {
                const alpha = Math.max(
                    0,
                    Math.min(
                        1,
                        (currentTime - departures[i]) / duration
                    )
                );

                latitude += alpha * (
                    train.latitudes[i + 1] - latitude
                );

                longitude += alpha * (
                    train.longitudes[i + 1] - longitude
                );

                status = "Moving";
            }
        }

        positions.push({
            trip_id: train.id,
            line: train.line,
            latitude: latitude,
            longitude: longitude,
            color: train.color,
            status: status,

            destination: train.stations[n - 1],

            last_station: train.stations[i],

            next_station:
                i < n - 1
                    ? train.stations[i + 1]
                    : "Terminus",

            remaining_seconds:
                i < n - 1
                    ? Math.max(
                        0,
                        Math.ceil(arrivals[i + 1] - currentTime)
                    )
                    : 0
        });
    }

    return positions;
}

function createLayers(data, positions) {
    return [
        new deck.PathLayer({
            id: "metro-network",
            data: data.paths,
            getPath: d => d.path,
            getColor: d => d.color,
            getWidth: 3,
            widthUnits: "pixels",
            opacity: 0.9,
            pickable: false
        }),

        new deck.ScatterplotLayer({
            id: "metro-stations",
            data: data.stations,
            getPosition: d => [
                d.longitude,
                d.latitude
            ],
            getRadius: 25,
            radiusMinPixels: 2,
            getFillColor: [180, 180, 180],
            pickable: true
        }),

        new deck.ScatterplotLayer({
            id: "metro-trains",
            data: positions,

            getPosition: d => [
                d.longitude,
                d.latitude
            ],

            getFillColor: d =>
                d.status === "Moving"
                    ? [...d.color.slice(0, 3), 255]
                    : [20, 20, 20, 255],

            getLineColor: d =>
                d.status === "Moving"
                    ? [255, 255, 255]
                    : d.color,

            getRadius: 65,
            radiusMinPixels: 4,
            radiusMaxPixels: 8,
            stroked: true,
            lineWidthMinPixels: 2,
            pickable: true
        })
    ];
}

function initializeMap(data) {
    const baseMap = new maplibregl.Map({
        container: "map",

        style: {
            version: 8,
            sources: {
                osm: {
                    type: "raster",
                    tiles: [
                        "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                    ],
                    tileSize: 256,
                    attribution: "© OpenStreetMap contributors"
                }
            },
        
            layers: [
                {
                    id: "osm-background",
                    type: "raster",
                    source: "osm",
                    paint: {
                        "raster-saturation": -1,
                        "raster-brightness-min": 0,
                        "raster-brightness-max": 0.35,
                        "raster-contrast": 0.15
                    }
                }
            ]
        },
        center: [2.3522, 48.835],
        zoom: 10.2,
        pitch: 0,
        bearing: 0
    });

    baseMap.on("error", event => {
        console.error("MapLibre error:", event.error);
    });

    const overlay = new deck.MapboxOverlay({
        interleaved: false,

        layers: createLayers(data, []),

        getTooltip: ({ object }) => {
            if (!object) return null;

            if (object.trip_id) {
                const minutes = Math.floor(
                    object.remaining_seconds / 60
                );

                const seconds =
                    object.remaining_seconds % 60;

                return {
                    text: [
                        `Line ${object.line}`,
                        `Status: ${object.status}`,
                        `Destination: ${object.destination}`,
                        "",
                        `Last station: ${object.last_station}`,
                        `Next station: ${object.next_station}`,
                        `Next arrival: ${
                            object.next_station === "Terminus"
                                ? "—"
                                : `${minutes}m ${seconds}s`
                        }`
                    ].join("\n"),

                    style: {
                        backgroundColor: "#1b1d24",
                        color: "#ffffff",
                        fontSize: "13px",
                        padding: "12px",
                        borderRadius: "8px"
                    }
                };
            }

            return object.gtfs_station_name || null;
        }
    });

    baseMap.addControl(overlay);

    return overlay;
}

function updateMap(map, data, positions) {
    map.setProps({
        layers: createLayers(data, positions)
    });
}

const clock = new SimulationClock(
    simulationData.startTime,
    simulationData.endTime
);

const map = initializeMap(simulationData);

const elements = {
    play: document.getElementById("play"),
    pause: document.getElementById("pause"),
    reset: document.getElementById("reset"),
    speed: document.getElementById("speed"),
    clock: document.getElementById("clock"),
    timeline: document.getElementById("timeline"),
    scheduled: document.getElementById("scheduled"),
    active: document.getElementById("active"),
    moving: document.getElementById("moving"),
    stopped: document.getElementById("stopped")
};

elements.scheduled.textContent =
    simulationData.trains.length;

function updateInterface(positions) {
    const moving = positions.filter(
        train => train.status === "Moving"
    ).length;

    elements.clock.textContent = clock.formatTime();
    elements.timeline.value = Math.floor(clock.currentTime);

    elements.active.textContent = positions.length;
    elements.moving.textContent = moving;
    elements.stopped.textContent = positions.length - moving;

    elements.play.disabled = clock.running;
    elements.pause.disabled = !clock.running;
}

elements.play.addEventListener("click", () => {
    clock.play();
});

elements.pause.addEventListener("click", () => {
    clock.pause();
});

elements.reset.addEventListener("click", () => {
    clock.reset();
    renderFrame();
});

elements.speed.addEventListener("change", event => {
    clock.setSpeed(event.target.value);
});

elements.timeline.addEventListener("input", event => {
    clock.seek(Number(event.target.value));
    renderFrame();
});

function renderFrame() {
    const positions = computeTrainPositions(
        simulationData.trains,
        clock.currentTime
    );

    updateMap(map, simulationData, positions);
    updateInterface(positions);
}

let frameCount = 0;
let lastFpsUpdate = null;

function animate(timestamp) {
    if (lastFpsUpdate === null) {
        lastFpsUpdate = timestamp;
    }

    if (clock.running) {
        clock.update(timestamp);
        renderFrame();
        frameCount++;

        const elapsed = timestamp - lastFpsUpdate;

        if (elapsed >= 1000) {
            const fps = Math.round(
                frameCount * 1000 / elapsed
            );

            document.getElementById("fps").textContent =
                `FPS: ${fps}`;

            frameCount = 0;
            lastFpsUpdate = timestamp;
        }
    } else {
        frameCount = 0;
        lastFpsUpdate = timestamp;

        document.getElementById("fps").textContent =
            "FPS: Paused";
    }

    requestAnimationFrame(animate);
}

renderFrame();
requestAnimationFrame(animate);

function validateSimulation() {
    const testTimes = [
        "05:00", "06:00", "08:37",
        "12:00", "16:40", "18:00",
        "22:00", "25:00", "27:00"
    ];

    const results = testTimes.map(time => {
        const [hours, minutes] = time.split(":").map(Number);
        const seconds = hours * 3600 + minutes * 60;

        const positions = computeTrainPositions(
            simulationData.trains,
            seconds
        );

        const moving = positions.filter(
            train => train.status === "Moving"
        ).length;

        return {
            time: time,
            active: positions.length,
            moving: moving,
            stopped: positions.length - moving
        };
    });

    console.table(results);
}


function validateCoordinates() {
    let compared = 0;
    let mismatches = 0;
    let maxError = 0;

    const tolerance = 1e-9;

    for (const [seconds, reference] of Object.entries(
        simulationData.validationReference
    )) {
        const positions = computeTrainPositions(
            simulationData.trains,
            Number(seconds)
        );

        const lookup = new Map(
            positions.map(train => [train.trip_id, train])
        );

        const expectedIds = new Set(
            reference.map(train => train.trip_id)
        );

        for (const expected of reference) {
            compared++;

            const actual = lookup.get(expected.trip_id);

            if (!actual) {
                mismatches++;
                continue;
            }

            const error = Math.max(
                Math.abs(actual.latitude - expected.latitude),
                Math.abs(actual.longitude - expected.longitude)
            );

            maxError = Math.max(maxError, error);

            if (
                error > tolerance ||
                actual.status !== expected.status
            ) {
                mismatches++;
            }
        }

        for (const actual of positions) {
            if (!expectedIds.has(actual.trip_id)) {
                mismatches++;
            }
        }
    }

    console.log({
        compared_positions: compared,
        mismatches: mismatches,
        max_coordinate_error: maxError,
        validation: mismatches === 0 ? "PASSED" : "FAILED"
    });
}
