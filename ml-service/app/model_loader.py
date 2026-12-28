"""
MLFlow model loader for managing model versions.
"""
import mlflow
import mlflow.sklearn
from mlflow.tracking import MlflowClient
from typing import Dict, Any


class ModelLoader:
    """Load and manage ML models from MLFlow registry."""
    
    def __init__(self, mlflow_uri: str, model_name: str, model_stage: str = "Production"):
        """
        Initialize model loader.
        
        Args:
            mlflow_uri: MLFlow tracking server URI
            model_name: Name of registered model
            model_stage: Model stage to load (Production, Staging, None)
        """
        self.mlflow_uri = mlflow_uri
        self.model_name = model_name
        self.model_stage = model_stage
        self.model = None
        self.model_version = None
        self.run_id = None
        self.model_uri = None
        
        # Set MLFlow tracking URI
        mlflow.set_tracking_uri(mlflow_uri)
        self.client = MlflowClient(mlflow_uri)
    
    def load_model(self) -> Any:
        """Resolve a named stage once and only load its exact registered version."""
        if not self.model_stage or self.model_stage == "None":
            raise ValueError("Specify a named model stage")
        versions = self.client.get_latest_versions(
            name=self.model_name, stages=[self.model_stage]
        )
        if len(versions) != 1:
            raise ValueError(f"Expected one {self.model_stage} model")
        selected = versions[0]
        if (selected.current_stage != self.model_stage or selected.status != "READY"
                or not selected.run_id or selected.name != self.model_name):
            raise ValueError("Invalid registered model")
        uri = f"models:/{self.model_name}/{selected.version}"
        model = mlflow.sklearn.load_model(uri)
        # A failed load must leave the previous instance and metadata intact.
        self.model_uri = uri
        self.model_version = str(selected.version)
        self.run_id = selected.run_id
        self.model = model
        return model

    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about currently loaded model.
        
        Returns:
            Dictionary with model information
        """
        if self.model is None:
            return {
                "loaded": False,
                "model_name": self.model_name,
                "model_stage": self.model_stage
            }
        
        return {
            "loaded": True,
            "model_name": self.model_name,
            "model_version": self.model_version,
            "run_id": self.run_id,
            "model_stage": self.model_stage,
            "model_uri": self.model_uri,
            "mlflow_uri": self.mlflow_uri
        }
    
    def reload_model(self) -> Any:
        """
        Reload model from MLFlow (check for updates).
        
        Returns:
            Reloaded model
        """
        print("Reloading model...")
        return self.load_model()

