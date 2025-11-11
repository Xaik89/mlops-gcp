"""
YOLO Model Data Drift Test with Real Images

This script tests the backend API with real images and collects prediction data
for Evidently monitoring.
"""

import os
import requests
import numpy as np
import time
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.util.retry import Retry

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


def send_image_to_backend(image_path_or_bytes, is_file=True, max_retries=3):
    """
    Send an image to the backend API with retry logic.
    
    Args:
        image_path_or_bytes: Path to image file or image bytes
        is_file: True if image_path_or_bytes is a file path
        max_retries: Maximum number of retry attempts
    
    Returns:
        List of predictions from the backend
    """
    # Create session with retry strategy
    session = requests.Session()
    retry_strategy = Retry(
        total=max_retries,
        backoff_factor=0.3,
        status_forcelist=[500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    for attempt in range(max_retries):
        try:
            if is_file:
                with open(image_path_or_bytes, 'rb') as f:
                    files = {'file': f}
                    response = session.post(f"{BACKEND_URL}/invocations", files=files, timeout=30)
            else:
                files = {'file': ('dummy.jpg', image_path_or_bytes, 'image/jpeg')}
                response = session.post(f"{BACKEND_URL}/invocations", files=files, timeout=30)
            
            if response.status_code == 200:
                return response.json()
            else:
                print(f"Error: {response.status_code} - {response.text}")
                if attempt < max_retries - 1:
                    time.sleep(0.5 * (attempt + 1))  # Exponential backoff
                    continue
                return []
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
            if attempt < max_retries - 1:
                print(f"Connection error (attempt {attempt + 1}/{max_retries}), retrying...")
                time.sleep(0.5 * (attempt + 1))
                continue
            else:
                print(f"Error after {max_retries} attempts: {e}")
                return []
    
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
        time.sleep(0.1)  # Small delay to avoid overwhelming the backend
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
        time.sleep(0.1)  # Small delay to avoid overwhelming the backend
    print()
    
    # Send dummy random images
    print(f"Sending {NUM_DUMMY_REQUESTS} dummy random images...")
    for i in range(NUM_DUMMY_REQUESTS):
        print(f"  Dummy image {i+1}/{NUM_DUMMY_REQUESTS}...", end='\r')
        dummy_bytes = create_dummy_image()
        send_image_to_backend(dummy_bytes, is_file=False)
        time.sleep(0.1)  # Small delay to avoid overwhelming the backend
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
    
    # Wait a moment for backend to process predictions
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

