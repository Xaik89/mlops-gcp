import os
from pathlib import Path

from ultralytics import YOLO

# Define paths
MODEL_NAME = "yolov8n"
MODEL_PT = f"{MODEL_NAME}.pt"
EXPORT_DIR = Path(f"./{MODEL_NAME}/1/")
MODEL_PLAN = EXPORT_DIR / "model.plan"

# Create export directory if it doesn't exist
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# NOTE: This script uses the standard `yolov8n.pt` model pretrained on the COCO
# dataset (80 classes). The backend and Triton configuration in this project are
# configured for a 3-class model. To make this pipeline work end-to-end,
# replace "yolov8n.pt" with the path to your own custom-trained model that
# has 3 output classes.
#
# For example:
# model = YOLO("path/to/your/custom_3_class_model.pt")

# Load a pretrained YOLOv8n model
if not os.path.exists(MODEL_PT):
    model = YOLO(MODEL_PT)
else:
    model = YOLO(MODEL_PT)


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
