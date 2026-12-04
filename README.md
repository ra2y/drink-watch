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

Open the dashboard with `streamlit run dashboard/app.py`, start the camera under **Live camera and zones**, and select a zone. Click four corners in order, or drag existing corners to adjust them. Use **Clear selected zone** to redraw it and **Save zones** to apply both zones while monitoring continues. Moving the camera or changing its resolution may require recalibration.

The dashboard streams the live preview over WebRTC. Install updated dependencies with `python -m pip install -r requirements.txt` and restart Streamlit after updating. The current connection uses direct network candidates; browser and server must be able to reach each other over UDP.
