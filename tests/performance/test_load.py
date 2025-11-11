from locust import HttpUser, task, between

class APIUser(HttpUser):
    wait_time = between(1, 5)  # wait for 1-5 seconds between tasks

    @task
    def predict(self):
        """
        Simulate a user sending an image for prediction.
        """
        import os
        # Use test image from environment variable or create dummy
        image_path = os.environ.get("TEST_IMAGE_PATH", None)
        
        if image_path and os.path.exists(image_path):
            with open(image_path, "rb") as f:
                image_bytes = f.read()
        else:
            # Create a dummy image for testing
            import numpy as np
            import cv2
            dummy_img = np.random.randint(0, 255, (640, 640, 3), dtype=np.uint8)
            _, buffer = cv2.imencode('.jpg', dummy_img)
            image_bytes = buffer.tobytes()

        self.client.post(
            "/invocations",
            files={"file": ("dummy_image.jpg", image_bytes, "image/jpeg")}
        )

    def on_start(self):
        """ on_start is called when a Locust start before they start-up """
        pass

# To run this test:
# 1. Make sure the FastAPI backend is running.
# 2. Run from the terminal: locust -f tests/performance/test_load.py --host http://localhost:8080
# 3. Open your browser to http://localhost:8089 and start the test.
