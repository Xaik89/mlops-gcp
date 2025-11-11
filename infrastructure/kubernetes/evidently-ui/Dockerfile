FROM python:3.12-slim

# Install Evidently and dependencies
RUN pip install --no-cache-dir evidently

# Set working directory
WORKDIR /workspace

# Expose Evidently UI port
EXPOSE 8000

# Default command (can be overridden)
CMD ["evidently", "ui", "--host", "0.0.0.0", "--port", "8000", "--demo-projects", "all"]

