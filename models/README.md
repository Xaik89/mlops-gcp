# YOLOv8 Model Conversion

Convert YOLOv8 models to ONNX format for CPU inference with Triton.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Place your model.pt in yolov8n/1/
# Convert to ONNX
python convert_to_onnx.py

# Upload to GCS
source ../env
gsutil -m cp -r yolov8n gs://$GCS_BUCKET_NAME/
```

## Model Structure

```
yolov8n/
├── 1/
│   ├── model.pt      # PyTorch weights (not in git)
│   └── model.onnx    # ONNX model (generated, not in git)
└── config.pbtxt      # Triton model configuration
```

## Configuration

Edit `yolov8n/config.pbtxt` to customize:

```protobuf
platform: "onnxruntime_onnx"
max_batch_size: 8

# Adjust instance count for parallelism
instance_group [{ count: 2 kind: KIND_CPU }]

# Enable dynamic batching
dynamic_batching {
  preferred_batch_size: [1, 2, 4, 8]
  max_queue_delay_microseconds: 100
}
```

## Notes

- **ONNX for CPU**: Optimized for CPU nodes (e2-standard-4)
- **FP32 Precision**: Better for CPU than FP16
- **Model Files**: Excluded from git (see `.gitignore`)
- **GPU Support**: Not configured - would require TensorRT conversion

