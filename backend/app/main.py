import os
import time
import cv2
import numpy as np
import tritonclient.http as httpclient
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import JSONResponse
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response
from .evidently_collector import add_prediction

TRITON_URL = os.environ.get("TRITON_URL", "localhost:8000")
MODEL_NAME = "yolov8n"
INPUT_SHAPE = (640, 640)
CONF_THRESHOLD = 0.25
NMS_THRESHOLD = 0.45


app = FastAPI()

# Prometheus metrics
REQUEST_COUNT = Counter('backend_requests_total', 'Total number of requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('backend_request_duration_seconds', 'Request duration in seconds', ['method', 'endpoint'])
INFERENCE_DURATION = Histogram('backend_inference_duration_seconds', 'Inference duration in seconds')
TRITON_ERRORS = Counter('backend_triton_errors_total', 'Total number of Triton errors')

triton_client = httpclient.InferenceServerClient(url=TRITON_URL)

def preprocess(image_bytes: bytes):
    """Preprocess the input image."""
    # Decode image
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    original_shape = image.shape
    
    # Resize and pad to keep aspect ratio
    h, w, _ = original_shape
    scale = min(INPUT_SHAPE[0] / h, INPUT_SHAPE[1] / w)
    resized_w, resized_h = int(w * scale), int(h * scale)
    pad_w = (INPUT_SHAPE[1] - resized_w) // 2
    pad_h = (INPUT_SHAPE[0] - resized_h) // 2

    resized_image = cv2.resize(image, (resized_w, resized_h))
    
    # Create a blank canvas and paste the resized image
    padded_image = np.full((INPUT_SHAPE[0], INPUT_SHAPE[1], 3), 114, dtype=np.uint8)
    padded_image[pad_h:pad_h + resized_h, pad_w:pad_w + resized_w] = resized_image

    # Convert BGR to RGB, scale, and transpose
    image_rgb = padded_image[:, :, ::-1]
    image_transposed = np.transpose(image_rgb, (2, 0, 1))
    image_scaled = image_transposed / 255.0
    
    # Add batch dimension and convert to FP32 (ONNX on CPU uses FP32)
    processed_image = np.expand_dims(image_scaled, axis=0).astype(np.float32)
    
    return processed_image, original_shape, scale, (pad_w, pad_h)


def postprocess(results, original_shape, scale, pads):
    """Postprocess the model output."""
    output_data = results.as_numpy("output0")
    
    # Transpose and squeeze the output
    predictions = np.squeeze(output_data).T

    # Filter out detections with low confidence
    scores = np.max(predictions[:, 4:], axis=1)
    predictions = predictions[scores > CONF_THRESHOLD, :]
    scores = scores[scores > CONF_THRESHOLD]
    
    if predictions.shape[0] == 0:
        return []

    # Get the class with the highest score
    class_ids = np.argmax(predictions[:, 4:], axis=1)

    # Get bounding boxes for NMS
    boxes = predictions[:, :4]

    # Rescale boxes to original image dimensions
    pad_w, pad_h = pads
    boxes -= np.array([pad_w, pad_h, 0, 0])
    boxes /= scale
    
    # Convert boxes from (cx, cy, w, h) to (x, y, w, h) for NMS
    boxes_for_nms = boxes.copy()
    boxes_for_nms[:, 0] = boxes[:, 0] - boxes[:, 2] / 2
    boxes_for_nms[:, 1] = boxes[:, 1] - boxes[:, 3] / 2
    
    # Apply Non-Maximum Suppression
    indices = cv2.dnn.NMSBoxes(boxes_for_nms.tolist(), scores.tolist(), CONF_THRESHOLD, NMS_THRESHOLD)
    
    if len(indices) == 0:
        return []

    final_boxes = []
    for i in indices.flatten():
        # Convert box back to (x1, y1, x2, y2)
        x1 = int(boxes[i, 0] - boxes[i, 2] / 2)
        y1 = int(boxes[i, 1] - boxes[i, 3] / 2)
        x2 = int(boxes[i, 0] + boxes[i, 2] / 2)
        y2 = int(boxes[i, 1] + boxes[i, 3] / 2)
        
        final_boxes.append({
            "box": [x1, y1, x2, y2],
            "confidence": float(scores[i]),
            "class_id": int(class_ids[i]),
        })
    
    return final_boxes


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}

@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/evidently/stats")
async def evidently_stats():
    """Get Evidently collection statistics."""
    from .evidently_collector import get_current_stats
    return JSONResponse(content=get_current_stats())

@app.post("/evidently/reference")
async def set_reference():
    """Set reference data for drift detection from collected predictions."""
    from .evidently_collector import set_reference_data, _prediction_buffer, _buffer_lock
    import pandas as pd
    
    with _buffer_lock:
        if len(_prediction_buffer) < 10:
            return JSONResponse(
                status_code=400,
                content={"error": f"Need at least 10 samples, got {len(_prediction_buffer)}"}
            )
        
        reference_df = pd.DataFrame(list(_prediction_buffer))
        set_reference_data(reference_df)
        
        return JSONResponse(content={
            "message": "Reference data set successfully",
            "samples": len(reference_df)
        })

@app.post("/invocations")
async def invocations(file: UploadFile = File(...)):
    """Prediction endpoint."""
    start_time = time.time()
    image_bytes = await file.read()
    
    # Preprocess
    preprocessed_image, original_shape, scale, pads = preprocess(image_bytes)

    # Prepare Triton inputs
    inputs = [httpclient.InferInput("images", preprocessed_image.shape, "FP32")]
    inputs[0].set_data_from_numpy(preprocessed_image)

    # Prepare Triton outputs
    outputs = [httpclient.InferRequestedOutput("output0")]

    # Send request to Triton
    inference_start = time.time()
    try:
        results = triton_client.infer(model_name=MODEL_NAME, inputs=inputs, outputs=outputs)
        inference_duration = time.time() - inference_start
        INFERENCE_DURATION.observe(inference_duration)
    except Exception as e:
        TRITON_ERRORS.inc()
        REQUEST_COUNT.labels(method='POST', endpoint='/invocations', status='500').inc()
        REQUEST_DURATION.labels(method='POST', endpoint='/invocations').observe(time.time() - start_time)
        return JSONResponse(status_code=500, content={"error": str(e)})

    # Postprocess
    response = postprocess(results, original_shape, scale, pads)
    
    # Send prediction data to Evidently collector
    try:
        add_prediction(response)
    except Exception as e:
        # Don't fail the request if Evidently collection fails
        print(f"Warning: Failed to collect Evidently data: {e}")
    
    # Record metrics
    total_duration = time.time() - start_time
    REQUEST_COUNT.labels(method='POST', endpoint='/invocations', status='200').inc()
    REQUEST_DURATION.labels(method='POST', endpoint='/invocations').observe(total_duration)
    
    return JSONResponse(status_code=200, content=response)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)
