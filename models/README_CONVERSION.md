# Model Conversion Guide for CPU Nodes

Since we're using CPU nodes, we'll use **ONNX format** instead of TensorRT (which requires GPU for conversion).

## Quick Conversion Steps

### 1. Install Dependencies

```bash
pip install ultralytics
# or
pip3 install ultralytics
```

### 2. Convert to ONNX

```bash
cd models
python convert_to_onnx.py
```

This will:
- Read `models/yolov8n/1/model.pt`
- Convert to ONNX format
- Save as `models/yolov8n/1/model.onnx`

### 3. Upload to GCS

```bash
# From project root
source env  # or set GCS_BUCKET_NAME
gsutil -m cp models/yolov8n/1/model.onnx gs://$GCS_BUCKET_NAME/yolov8n/1/
gsutil -m cp models/yolov8n/config.pbtxt gs://$GCS_BUCKET_NAME/yolov8n/
```

### 4. Restart Triton

```bash
kubectl rollout restart deployment triton
kubectl get pods -l app.kubernetes.io/name=triton
```

## What Changed

- **Config**: Changed from `tensorrt_plan` to `onnxruntime_onnx`
- **Data Type**: Changed from `FP16` to `FP32` (better for CPU)
- **Backend**: Updated to use FP32 instead of FP16

## Notes

- ONNX conversion works **without GPU** - perfect for CPU nodes!
- ONNX models run efficiently on CPU via ONNXRuntime
- The `.pt` file is already uploaded to GCS, you just need to convert it

