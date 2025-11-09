"""
Convert YOLO model to ONNX format for CPU inference.
This works without GPU and is better suited for CPU nodes.
"""
from pathlib import Path
from ultralytics import YOLO

# Define paths
MODEL_NAME = "yolov8n"
MODEL_PT = Path(f"./{MODEL_NAME}/1/model.pt")
EXPORT_DIR = Path(f"./{MODEL_NAME}/1/")
MODEL_ONNX = EXPORT_DIR / "model.onnx"

# Create export directory if it doesn't exist
EXPORT_DIR.mkdir(parents=True, exist_ok=True)

# Load your model
if not MODEL_PT.exists():
    raise FileNotFoundError(f"Model file not found at {MODEL_PT}. Please download your model.pt file to this location.")
    
print(f"Loading model from {MODEL_PT}...")
model = YOLO(str(MODEL_PT))

# Export to ONNX format (works on CPU, no GPU needed)
print("Exporting to ONNX format...")
# Use opset 13 to ensure compatibility with Triton's ONNXRuntime (supports IR version 9 max)
# dynamic=True allows variable batch sizes (required for Triton dynamic batching)
# Ultralytics exports directly to the model directory when given a path
model.export(format="onnx", imgsz=640, half=False, opset=13, dynamic=True)  # Use FP32 for CPU, opset 13 for compatibility, dynamic=True for batching

# Check if the file was created in the expected location
if MODEL_ONNX.exists():
    print(f"Successfully converted model to {MODEL_ONNX}")
else:
    # Sometimes ultralytics exports to current directory with model name
    exported_onnx = Path(f"{MODEL_NAME}.onnx")
    if exported_onnx.exists():
        exported_onnx.rename(MODEL_ONNX)
        print(f"Successfully converted and moved model to {MODEL_ONNX}")
    else:
        # Check for any .onnx files in current directory
        onnx_files = list(Path(".").glob("*.onnx"))
        if onnx_files:
            onnx_files[0].rename(MODEL_ONNX)
            print(f"Successfully converted and moved model to {MODEL_ONNX}")
        else:
            raise FileNotFoundError(f"Could not find exported ONNX file. Checked {MODEL_ONNX} and {exported_onnx}")

print("ONNX model conversion complete.")

