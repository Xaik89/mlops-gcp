from locust import HttpUser, task, between

class APIUser(HttpUser):
    wait_time = between(1, 5)  # wait for 1-5 seconds between tasks

    @task
    def predict(self):
        """
        Simulate a user sending an image for prediction.
        """
        # Use the actual test image
        image_path = "/home/andreykh/data/lic/val_per_client/test/2025-09-16T09-26-44-630Z_019951d9-1128-738f-ae01-c0b5715a9d2a_176TP601_004419.jpg"
        try:
            with open(image_path, "rb") as f:
                image_bytes = f.read()
        except FileNotFoundError:
            # Fallback: create a dummy image if test image doesn't exist
            import numpy as np
            import cv2
            dummy_img = np.zeros((100, 100, 3), dtype=np.uint8)
            image_path = "dummy_image.jpg"
            cv2.imwrite(image_path, dummy_img)
            with open(image_path, "rb") as f:
                image_bytes = f.read()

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
