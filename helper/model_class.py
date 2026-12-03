from ultralytics import YOLO

model = YOLO("models/yolo26n-seg.pt")
print(model.names)  # e.g., {0: 'road', 1: 'sidewalk', ..., 11: 'person', ...}
