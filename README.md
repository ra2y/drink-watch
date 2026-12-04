# Run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
mkdir -p config
python src/calibrate_zones.py
```

## Use an iPhone as the camera

The laptop camera is the default. Add `--camera 0` to use the Continuity Camera:

```sh
python src/calibrate_zones.py
python src/main.py
python src/calibrate_zones.py --camera 0
python src/main.py --camera 0
```

## Roadmap

- [x] Set up the environment and camera zone calibration
- [ ] Add person detection and tracking with YOLOv8 and ByteTrack
- [ ] Add hand tracking with MediaPipe Hands
- [ ] Detect suspicious activity using zones and dwell time
- [ ] Log events in SQLite and save snapshots or video clips
- [ ] Build a Streamlit review dashboard
- [ ] Test the full system and prepare the final demo and write-up

## Edit zones

Open the dashboard with `streamlit run dashboard/app.py`, start the camera under **Live camera and zones**, and select the till or bartender zone. Existing drink zones must be replaced by a bartender zone before monitoring staff. Click four corners in order, or drag existing corners to adjust them. Use **Clear selected zone** to redraw it and **Save zones** to apply both zones while monitoring continues. Moving the camera or changing its resolution may require recalibration.

The dashboard streams the live preview over WebRTC. Install updated dependencies with `python -m pip install -r requirements.txt` and restart Streamlit after updating. The current connection uses direct network candidates; browser and server must be able to reach each other over UDP.

The drink monitoring integration is experimental. Person reidentification uses a pretrained person encoder with unvalidated thresholds. Individual drinks are not reidentified after a new track begins; returning drinks remain unknown until that behavior is evaluated on annotated footage. Attention uses an approximate face-orientation estimate. The face landmarker model is downloaded on first use. Review alerts manually.

See [monitoring requirements](docs/monitoring-requirements.md) for the agreed behavior and current limitations.

Incident clips use a 5 fps camera buffer and include up to 10 seconds before the alert and 5 seconds after it. A clip is shorter when monitoring has just started or stops before the post-alert window ends. The event and snapshot are saved immediately; the clip is attached when recording and encoding finish. A camera interruption can leave the clip incomplete. The clip window is anchored to the capture time of the frame that triggered the alert. Slow inference, camera interruptions, or insufficient buffered history can shorten it.
