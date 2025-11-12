"""
MLFlow model loader for managing model versions.
"""
import os
import mlflow
from mlflow.tracking import MlflowClient
from typing import Optional, Dict, Any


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
        self.model_uri = None
        
        # Set MLFlow tracking URI
        mlflow.set_tracking_uri(mlflow_uri)
        self.client = MlflowClient(mlflow_uri)
    
    def load_model(self) -> Any:
        """
        Load model from MLFlow registry.
        
        Returns:
            Loaded model
        """
        try:
            # Get latest model version for the specified stage
            if self.model_stage and self.model_stage != "None":
                model_versions = self.client.get_latest_versions(
                    name=self.model_name,
                    stages=[self.model_stage]
                )
                
                if not model_versions:
                    print(f"No model found in {self.model_stage} stage, trying latest version")
                    model_versions = self.client.search_model_versions(
                        f"name='{self.model_name}'"
                    )
                    
                    if not model_versions:
                        raise ValueError(f"No model versions found for {self.model_name}")
                    
                    # Get latest version
                    model_versions = sorted(
                        model_versions, 
                        key=lambda x: int(x.version), 
                        reverse=True
                    )
                
                model_version = model_versions[0]
            else:
                # Get latest version regardless of stage
                model_versions = self.client.search_model_versions(
                    f"name='{self.model_name}'"
                )
                
                if not model_versions:
                    raise ValueError(f"No model versions found for {self.model_name}")
                
                model_versions = sorted(
                    model_versions,
                    key=lambda x: int(x.version),
                    reverse=True
                )
                model_version = model_versions[0]
            
            self.model_version = model_version.version
            self.model_uri = f"models:/{self.model_name}/{self.model_version}"
            
            print(f"Loading model: {self.model_uri}")
            
            # Load model
            self.model = mlflow.sklearn.load_model(self.model_uri)
            
            print(f"Model loaded successfully: version {self.model_version}")
            
            return self.model
        
        except Exception as e:
            print(f"Error loading model: {e}")
            
            # Try to load a default model if available
            print("Attempting to load any available model...")
            try:
                # Just load latest run's model
                self.model_uri = f"models:/{self.model_name}/latest"
                self.model = mlflow.sklearn.load_model(self.model_uri)
                self.model_version = "latest"
                print("Loaded latest model")
                return self.model
            except:
                raise ValueError(f"Could not load model {self.model_name}: {e}")
    
    def get_model_info(self) -> Dict[str, Any]:
        """
        Get information about currently loaded model.
        
        Returns:
            Dictionary with model information
        """
        if not self.model:
            return {
                "loaded": False,
                "model_name": self.model_name,
                "model_stage": self.model_stage
            }
        
        return {
            "loaded": True,
            "model_name": self.model_name,
            "model_version": self.model_version,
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

