"""
FastAPI service for Iris classification with MLFlow model loading.
"""
import os
import time
from typing import List, Dict, Any
import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
from starlette.responses import Response

from .model_loader import ModelLoader
from .preprocessing import preprocess_features
from .evidently_collector import add_prediction, get_drift_stats
from .kafka_producer import get_kafka_producer

# Configuration
MLFLOW_TRACKING_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://mlflow:5000")
MODEL_NAME = os.environ.get("MODEL_NAME", "iris_classifier")
MODEL_STAGE = os.environ.get("MODEL_STAGE", "Production")

app = FastAPI(title="Iris ML Service", version="1.0.0")

# Prometheus metrics
REQUEST_COUNT = Counter('ml_service_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('ml_service_request_duration_seconds', 'Request duration', ['method', 'endpoint'])
PREDICTION_DURATION = Histogram('ml_service_prediction_duration_seconds', 'Prediction duration')
PREDICTION_COUNT = Counter('ml_service_predictions_total', 'Total predictions', ['predicted_class'])
DRIFT_SCORE = Gauge('ml_service_drift_score', 'Current data drift score')
CONCEPT_DRIFT = Gauge('ml_service_concept_drift', 'Concept drift detected (0=no, 1=yes)')

# Initialize model loader
model_loader = ModelLoader(
    mlflow_uri=MLFLOW_TRACKING_URI,
    model_name=MODEL_NAME,
    model_stage=MODEL_STAGE
)


# Pydantic models
class IrisFeatures(BaseModel):
    sepal_length: float = Field(..., ge=0, le=10, description="Sepal length in cm")
    sepal_width: float = Field(..., ge=0, le=10, description="Sepal width in cm")
    petal_length: float = Field(..., ge=0, le=10, description="Petal length in cm")
    petal_width: float = Field(..., ge=0, le=10, description="Petal width in cm")

    class Config:
        schema_extra = {
            "example": {
                "sepal_length": 5.1,
                "sepal_width": 3.5,
                "petal_length": 1.4,
                "petal_width": 0.2
            }
        }


class PredictionResponse(BaseModel):
    predicted_class: int
    predicted_class_name: str
    probabilities: Dict[str, float]
    model_version: str


class BatchPredictionRequest(BaseModel):
    instances: List[IrisFeatures]


@app.on_event("startup")
async def startup_event():
    """Load model on startup."""
    print(f"Loading model from MLFlow: {MLFLOW_TRACKING_URI}")
    try:
        model_loader.load_model()
        print(f"Model loaded successfully: {model_loader.get_model_info()}")
    except Exception as e:
        print(f"Warning: Could not load model on startup: {e}")
        print("Model will be loaded on first prediction request")
    
    # Initialize Kafka producer
    get_kafka_producer()


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    model_loaded = model_loader.model is not None
    # Return OK even if model is not loaded - the service is still healthy
    # Model will be loaded on first prediction request
    return {
        "status": "ok",
        "model_loaded": model_loaded,
        "mlflow_uri": MLFLOW_TRACKING_URI
    }


@app.get("/metrics")
async def metrics():
    """Prometheus metrics endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/model-info")
async def model_info():
    """Get current model information."""
    if not model_loader.model:
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    info = model_loader.get_model_info()
    return JSONResponse(content=info)


@app.post("/model/reload")
async def reload_model():
    """Reload model from MLFlow registry."""
    try:
        model_loader.load_model()
        info = model_loader.get_model_info()
        return JSONResponse(content={
            "status": "success",
            "message": "Model reloaded",
            "model_info": info
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reload model: {str(e)}")


@app.post("/predict", response_model=PredictionResponse)
async def predict(features: IrisFeatures):
    """
    Make a prediction for a single Iris sample.
    """
    start_time = time.time()
    
    try:
        # Ensure model is loaded
        if not model_loader.model:
            model_loader.load_model()
        
        # Prepare features
        feature_dict = features.dict()
        df = pd.DataFrame([feature_dict])
        
        # Preprocess
        X = preprocess_features(df)
        
        # Predict
        pred_start = time.time()
        prediction = model_loader.model.predict(X)[0]
        probabilities = model_loader.model.predict_proba(X)[0]
        pred_duration = time.time() - pred_start
        
        # Map to class names
        class_names = {0: 'setosa', 1: 'versicolor', 2: 'virginica'}
        predicted_class_name = class_names[prediction]
        
        # Prepare response
        response = {
            "predicted_class": int(prediction),
            "predicted_class_name": predicted_class_name,
            "probabilities": {
                class_names[i]: float(prob) 
                for i, prob in enumerate(probabilities)
            },
            "model_version": model_loader.model_version or "unknown"
        }
        
        # Collect prediction for drift monitoring
        prediction_data = {
            **feature_dict,
            'predicted_class': int(prediction),
            'predicted_class_name': predicted_class_name,
            'confidence': float(max(probabilities))
        }
        add_prediction(prediction_data)
        
        # Send prediction event to Kafka
        kafka_producer = get_kafka_producer()
        kafka_producer.send_prediction_event(
            features=feature_dict,
            predicted_class=int(prediction),
            predicted_class_name=predicted_class_name,
            probabilities=response["probabilities"],
            confidence=float(max(probabilities)),
            model_version=model_loader.model_version
        )
        
        # Record metrics
        PREDICTION_DURATION.observe(pred_duration)
        PREDICTION_COUNT.labels(predicted_class=predicted_class_name).inc()
        REQUEST_COUNT.labels(method='POST', endpoint='/predict', status='200').inc()
        REQUEST_DURATION.labels(method='POST', endpoint='/predict').observe(time.time() - start_time)
        
        return JSONResponse(content=response)
    
    except Exception as e:
        REQUEST_COUNT.labels(method='POST', endpoint='/predict', status='500').inc()
        REQUEST_DURATION.labels(method='POST', endpoint='/predict').observe(time.time() - start_time)
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@app.post("/predict/batch")
async def predict_batch(request: BatchPredictionRequest):
    """
    Make predictions for multiple Iris samples.
    """
    start_time = time.time()
    
    try:
        # Ensure model is loaded
        if not model_loader.model:
            model_loader.load_model()
        
        # Prepare features
        features_list = [instance.dict() for instance in request.instances]
        df = pd.DataFrame(features_list)
        
        # Preprocess
        X = preprocess_features(df)
        
        # Predict
        predictions = model_loader.model.predict(X)
        probabilities = model_loader.model.predict_proba(X)
        
        # Map to class names
        class_names = {0: 'setosa', 1: 'versicolor', 2: 'virginica'}
        
        # Prepare responses
        results = []
        for i, (pred, probs) in enumerate(zip(predictions, probabilities)):
            predicted_class_name = class_names[pred]
            result = {
                "predicted_class": int(pred),
                "predicted_class_name": predicted_class_name,
                "probabilities": {
                    class_names[j]: float(prob) 
                    for j, prob in enumerate(probs)
                },
                "model_version": model_loader.model_version or "unknown"
            }
            results.append(result)
            
            # Collect prediction for drift monitoring
            prediction_data = {
                **features_list[i],
                'predicted_class': int(pred),
                'predicted_class_name': predicted_class_name,
                'confidence': float(max(probs))
            }
            add_prediction(prediction_data)
            
            # Record metrics
            PREDICTION_COUNT.labels(predicted_class=predicted_class_name).inc()
        
        # Record metrics
        REQUEST_COUNT.labels(method='POST', endpoint='/predict/batch', status='200').inc()
        REQUEST_DURATION.labels(method='POST', endpoint='/predict/batch').observe(time.time() - start_time)
        
        return JSONResponse(content={"predictions": results})
    
    except Exception as e:
        REQUEST_COUNT.labels(method='POST', endpoint='/predict/batch', status='500').inc()
        REQUEST_DURATION.labels(method='POST', endpoint='/predict/batch').observe(time.time() - start_time)
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")


@app.get("/drift/stats")
async def drift_stats():
    """Get drift detection statistics."""
    try:
        stats = get_drift_stats()
        
        # Update Prometheus metrics
        if stats.get("status") == "success":
            drift_score = stats.get("data_drift_score", 0.0)
            concept_drift = stats.get("concept_drift", False)
            
            DRIFT_SCORE.set(drift_score)
            CONCEPT_DRIFT.set(1.0 if concept_drift else 0.0)
            
            # Send drift alert to Kafka if drift is detected
            if drift_score > 0.2 or concept_drift:  # Alert threshold
                kafka_producer = get_kafka_producer()
                kafka_producer.send_drift_alert(
                    drift_score=drift_score,
                    concept_drift=concept_drift,
                    n_drifted_features=stats.get("n_drifted_features", 0),
                    n_features=stats.get("n_features", 4),
                    current_samples=stats.get("current_samples", 0),
                    reference_samples=stats.get("reference_samples", 0),
                    drifted_features=stats.get("drifted_features", [])
                )
        
        return JSONResponse(content=stats)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get drift stats: {str(e)}")


@app.post("/drift/reference")
async def set_drift_reference():
    """Set reference data for drift detection from collected predictions."""
    from .evidently_collector import set_reference_data, get_prediction_buffer
    
    try:
        buffer = get_prediction_buffer()
        
        if len(buffer) < 30:
            raise HTTPException(
                status_code=400,
                detail=f"Need at least 30 samples for reference, got {len(buffer)}"
            )
        
        reference_df = pd.DataFrame(list(buffer))
        set_reference_data(reference_df)
        
        return JSONResponse(content={
            "status": "success",
            "message": "Reference data set successfully",
            "samples": len(reference_df)
        })
    
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to set reference: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8080)

