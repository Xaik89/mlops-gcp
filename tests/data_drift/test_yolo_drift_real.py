"""
YOLO Model Data Drift Test with Real Images

This script tests the backend API with real images and collects prediction data
for Evidently monitoring.
"""

import os
import sys
import requests
import numpy as np
from pathlib import Path
import pandas as pd

# Add backend to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

try:
    from backend.app.evidently_collector import extract_prediction_features
except ImportError:
    # Fallback if backend not in path
    def extract_prediction_features(predictions):
        """Extract features from predictions."""
        if not predictions:
            return {
                'num_detections': 0,
                'avg_confidence': 0.0,
                'max_confidence': 0.0,
                'min_confidence': 0.0,
                'std_confidence': 0.0,
                **{f'class_{i}': 0 for i in range(10)},
                'total_area': 0.0,
                'avg_box_size': 0.0,
            }
        
        confidences = [p['confidence'] for p in predictions]
        class_ids = [p['class_id'] for p in predictions]
        boxes = [p['box'] for p in predictions]
        
        areas = []
        for box in boxes:
            x1, y1, x2, y2 = box
            area = abs((x2 - x1) * (y2 - y1)) / (640 * 640)
            areas.append(area)
        
        class_counts = {f'class_{i}': 0 for i in range(10)}
        for cls_id in class_ids:
            if 0 <= cls_id < 10:
                class_counts[f'class_{cls_id}'] += 1
        
        return {
            'num_detections': len(predictions),
            'avg_confidence': float(np.mean(confidences)),
            'max_confidence': float(np.max(confidences)),
            'min_confidence': float(np.min(confidences)),
            'std_confidence': float(np.std(confidences)),
            **class_counts,
            'total_area': float(np.sum(areas)),
            'avg_box_size': float(np.mean(areas)) if areas else 0.0,
        }

# Configuration
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")
REAL_IMAGE_PATH = "/home/andreykh/data/lic/val_per_client/test/2025-09-16T09-26-44-630Z_019951d9-1128-738f-ae01-c0b5715a9d2a_176TP601_004419.jpg"
NUM_REAL_REQUESTS = 30  # Send real image multiple times
NUM_DUMMY_REQUESTS = 20  # Send dummy random image


def create_dummy_image():
    """Create a dummy random image for testing."""
    import cv2
    # Create a random image
    dummy = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
    _, buffer = cv2.imencode('.jpg', dummy)
    return buffer.tobytes()


def send_image_to_backend(image_path_or_bytes, is_file=True):
    """
    Send an image to the backend API.
    
    Args:
        image_path_or_bytes: Path to image file or image bytes
        is_file: True if image_path_or_bytes is a file path
    
    Returns:
        List of predictions from the backend
    """
    if is_file:
        with open(image_path_or_bytes, 'rb') as f:
            files = {'file': f}
            response = requests.post(f"{BACKEND_URL}/invocations", files=files)
    else:
        files = {'file': ('dummy.jpg', image_path_or_bytes, 'image/jpeg')}
        response = requests.post(f"{BACKEND_URL}/invocations", files=files)
    
    if response.status_code == 200:
        return response.json()
    else:
        print(f"Error: {response.status_code} - {response.text}")
        return []


def collect_reference_data():
    """Collect reference data by sending real image multiple times."""
    print("=" * 60)
    print("Collecting Reference Data (Real Image)")
    print("=" * 60)
    
    if not os.path.exists(REAL_IMAGE_PATH):
        print(f"Error: Real image not found at {REAL_IMAGE_PATH}")
        return None
    
    print(f"Sending real image {NUM_REAL_REQUESTS} times to backend...")
    for i in range(NUM_REAL_REQUESTS):
        print(f"  Request {i+1}/{NUM_REAL_REQUESTS}...", end='\r')
        send_image_to_backend(REAL_IMAGE_PATH, is_file=True)
    print(f"\n✅ Sent {NUM_REAL_REQUESTS} requests to backend")
    print("   Backend is collecting prediction data...")
    
    # Return None - backend will handle the data collection
    return None


def collect_current_data():
    """Collect current data: real image + dummy images."""
    print("\n" + "=" * 60)
    print("Collecting Current Data (Real + Dummy Images)")
    print("=" * 60)
    
    # Send real image multiple times
    print(f"Sending real image {NUM_REAL_REQUESTS} times...")
    for i in range(NUM_REAL_REQUESTS):
        print(f"  Real image {i+1}/{NUM_REAL_REQUESTS}...", end='\r')
        send_image_to_backend(REAL_IMAGE_PATH, is_file=True)
    print()
    
    # Send dummy random images
    print(f"Sending {NUM_DUMMY_REQUESTS} dummy random images...")
    for i in range(NUM_DUMMY_REQUESTS):
        print(f"  Dummy image {i+1}/{NUM_DUMMY_REQUESTS}...", end='\r')
        dummy_bytes = create_dummy_image()
        send_image_to_backend(dummy_bytes, is_file=False)
    print()
    
    print("✅ Current data collection complete")
    print("\nThe backend will automatically generate Evidently reports")
    print("Check Evidently UI dashboard to see the reports")


def main():
    """Main function."""
    print("YOLO Model Data Drift Test with Real Images")
    print(f"Backend URL: {BACKEND_URL}")
    print(f"Real image: {REAL_IMAGE_PATH}")
    
    # Check if backend is accessible
    try:
        health = requests.get(f"{BACKEND_URL}/health")
        if health.status_code != 200:
            print(f"Error: Backend health check failed: {health.status_code}")
            return
    except Exception as e:
        print(f"Error: Cannot connect to backend at {BACKEND_URL}: {e}")
        return
    
    # Collect reference data (backend collects it automatically)
    collect_reference_data()
    
    # Wait a moment for backend to process
    import time
    print("\nWaiting for backend to process predictions...")
    time.sleep(2)
    
    # Set reference data in the backend
    print("\nSetting reference data in backend...")
    try:
        ref_response = requests.post(f"{BACKEND_URL}/evidently/reference")
        if ref_response.status_code == 200:
            print(f"✅ {ref_response.json()}")
        else:
            print(f"⚠️  Could not set reference: {ref_response.text}")
    except Exception as e:
        print(f"⚠️  Error setting reference: {e}")
    
    # Collect current data (this will trigger Evidently reports in the backend)
    collect_current_data()
    
    # Check Evidently stats
    try:
        stats = requests.get(f"{BACKEND_URL}/evidently/stats")
        if stats.status_code == 200:
            print("\n📊 Evidently Collection Stats:")
            print(f"   {stats.json()}")
    except Exception as e:
        print(f"\nNote: Could not get Evidently stats: {e}")
    
    print("\n✅ Test complete!")
    print("\nNext steps:")
    print("1. Check Evidently UI dashboard for reports")
    print("2. Reports are generated automatically every 50 predictions")
    print("3. Reference data should be set in the backend for comparison")


if __name__ == "__main__":
    main()

