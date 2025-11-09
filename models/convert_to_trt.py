import os
from pathlib import Path

from ultralytics import YOLO

# Define paths
MODEL_NAME = "yolov8n"
MODEL_PT = Path(f"./{MODEL_NAME}/1/model.pt")  # Path to your downloaded model
EXPORT_DIR = Path(f"./{MODEL_NAME}/1/")
MODEL_PLAN = EXPORT_DIR / "model.plan"

# Create export directory if it doesn't exist
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# NOTE: This script expects your model at models/yolov8n/1/model.pt
# The backend and Triton configuration in this project are configured for a 3-class model.
# Make sure your model.pt file is a custom-trained model with 3 output classes.

# Load your model
if not MODEL_PT.exists():
    raise FileNotFoundError(f"Model file not found at {MODEL_PT}. Please download your model.pt file to this location.")
    
print(f"Loading model from {MODEL_PT}...")
model = YOLO(str(MODEL_PT))


# Export the model to TensorRT format
model.export(format="engine", half=True, device=0)

# Rename the exported file to model.plan for Triton
exported_engine = f"{MODEL_NAME}.engine"
if os.path.exists(exported_engine):
    os.rename(exported_engine, MODEL_PLAN)
    print(f"Successfully converted and moved model to {MODEL_PLAN}")
else:
    print(f"Error: Could not find exported engine file at {exported_engine}")

print("TensorRT model conversion complete.")
