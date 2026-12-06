# Drink Watch

Drink Watch is a prototype computer vision monitoring system for a bar or drink service workspace. It detects segmented people and drink containers, tracks hands and faces, recognizes a bartender zone, applies drink ownership and handoff rules, records review events, and provides a Streamlit dashboard.

Alerts are review cues of theft, tampering, intent, or unsafe behavior. Person reidentification, drink identity, attention, and hand to drink contact need human review.

## Documentation

- [Monitoring requirements](docs/monitoring-requirements.md) records the agreed behavior and current validation limits.
- [Footage evaluation](docs/footage-evaluation.md) explains the annotation format, evaluation command, metrics, and evidence requirements.
- [Footage sources](docs/footage-sources.md) lists public clips and datasets for smoke testing, with access and representativeness limits.
- [GROUND dataset guide](docs/ground-dataset.md) explains how to use the external copy, its splits and annotations, and evaluation limits.
- [Face and interaction datasets](docs/face-and-interaction-datasets.md) surveys public video datasets for social scenes, faces, gaze and drink actions.
- [Additional dataset candidates](docs/additional-dataset-candidates.md) assesses whether candidate datasets can close drink identity, drink-relative attention, and end-to-end validation gaps.
- [Downloaded dataset inventory](docs/downloaded-datasets.md) records the datasets stored on the external USB drives, their contents, and use limits.
- [Camera tracking research](docs/camera-tracking-research.md) summarizes tracking options and practical evaluation recommendations.
- [Glossary](GLOSSARY.md) defines the project's monitoring terms.

## Requirements

- Python 3.10 or another version supported by the pinned dependencies.
- A working camera, or an alternate camera exposed through a camera index.
- Enough disk space for PyTorch, Ultralytics, MediaPipe, ONNX, FFmpeg, snapshots, and clips.
- For the browser preview, a network path that allows the browser and Streamlit server to exchange WebRTC UDP candidates.

## Installation

Run all commands from the repository root. A virtual environment is strongly recommended.

### macOS or Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
mkdir -p config models data
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
New-Item -ItemType Directory -Force config, models, data
```

The requirements install OpenCV, Ultralytics, MediaPipe, Streamlit, pandas, WebRTC support, ONNX runtime, ONNX, and FFmpeg support. The hand and face landmarker `.task` files download automatically on first use.

## Configure camera zones

The monitor uses two four corner polygons stored in `config/zones.json`:

- `till_zone`: the area where a nonbartender hand may trigger a dwell event.
- `bartender_zone`: the area used to classify a person's lower body as bartender/staff.

The recommended method is the dashboard editor. Start it with:

```sh
streamlit run dashboard/app.py
```

On the **Live camera** page, in **Live camera and zones**:

1. Select the camera index. On macOS, camera names may be listed automatically.
2. Click **Start camera** and wait for the preview.
3. Select the till or bartender zone.
4. Click four corners in order, or drag existing corners.
5. Use **Clear selected zone** if the polygon needs to be redrawn.
6. Click **Save zones** to apply both polygons to the running monitor.

The command line calibration tool is also available:

```sh
python src/calibrate_zones.py
```

Use another camera index when needed:

```sh
python src/calibrate_zones.py --camera 0
```

Click four till zone corners followed by four bartender-zone corners, then press `q`. Recalibrate after moving the camera or changing its resolution.

## Run the live monitor

### Command-line mode

```sh
python src/main.py
```

To select a different camera:

```sh
python src/main.py --camera 0
```

The monitor captures frames, runs segmentation/tracking and landmark detection, applies zone and drink rules, draws masks and statuses, and displays the processed frame. Press `q` in the camera window to stop.

### Dashboard mode

```sh
streamlit run dashboard/app.py
```

The dashboard's **Live camera** page provides the WebRTC preview, zone editing, and controls to start and stop the monitor. The **Log and event details** page provides event filtering by type/date, pagination, snapshot thumbnails, clip playback, and review actions.

If the live preview disconnects, stop and restart the camera. Direct WebRTC candidates require the browser and server to reach each other over UDP; some networks may require additional WebRTC/TURN configuration.

## Generated data

The monitor creates runtime data under `data/`:

```text
data/events.db       SQLite event database
data/snapshots/      Event still images
data/clips/          Incident video clips
```

Events and snapshots are saved immediately. The clip recorder samples a rolling buffer and includes up to ten seconds before an alert and five seconds after it. Clips may be shorter when monitoring has just started, the camera stops, inference is slow, or the encoder fails. A failed clip does not remove the event or snapshot.

## Run tests

After installing requirements inside the virtual environment:

```sh
python -m unittest discover -s tests
```

The tests cover monitor lifecycle, segmentation assignment, zones, rules, drink ownership, attention, event recording, clip encoding, dashboard behavior, WebRTC preview, and evaluation metrics.

## Troubleshooting

**Camera cannot open:** confirm the index, close other camera applications, grant permission, and try `--camera 0` or another index.

**Models cannot load:** verify the required files under `models/` and that the virtual environment is active.

**Preview shows no frames:** wait for model initialization, then stop and restart the camera. Check the Streamlit terminal.

**WebRTC disconnects:** verify browser/server UDP reachability; restrictive networks may require TURN.

**No events appear:** confirm both zones have four valid corners, test with a staged interaction, and inspect `data/events.db`.
