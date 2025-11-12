"""
Model promotion script for transitioning models between stages.
"""
import argparse
from mlflow.tracking import MlflowClient
import mlflow


def get_model_metrics(client: MlflowClient, run_id: str) -> dict:
    """
    Get metrics for a specific run.
    
    Args:
        client: MLFlow client
        run_id: Run ID
    
    Returns:
        Dictionary of metrics
    """
    run = client.get_run(run_id)
    return run.data.metrics


def compare_models(client: MlflowClient, model_name: str, candidate_version: int, production_version: int = None):
    """
    Compare candidate model with production model.
    
    Args:
        client: MLFlow client
        model_name: Model name
        candidate_version: Candidate model version
        production_version: Production model version (None = no comparison)
    
    Returns:
        Dictionary with comparison results
    """
    # Get candidate model
    candidate = client.get_model_version(model_name, candidate_version)
    candidate_metrics = get_model_metrics(client, candidate.run_id)
    
    if production_version is None:
        return {
            'promote': True,
            'reason': 'No production model exists',
            'candidate_accuracy': candidate_metrics.get('accuracy', 0)
        }
    
    # Get production model
    production = client.get_model_version(model_name, production_version)
    production_metrics = get_model_metrics(client, production.run_id)
    
    # Compare metrics
    candidate_accuracy = candidate_metrics.get('accuracy', 0)
    production_accuracy = production_metrics.get('accuracy', 0)
    
    improvement = candidate_accuracy - production_accuracy
    
    return {
        'promote': improvement > 0.01,  # 1% improvement threshold
        'reason': f'Improvement: {improvement:.4f}',
        'candidate_accuracy': candidate_accuracy,
        'production_accuracy': production_accuracy,
        'improvement': improvement
    }


def promote_model(
    model_name: str,
    version: int = None,
    stage: str = "Production",
    mlflow_uri: str = "http://localhost:5000",
    auto_promote: bool = False
):
    """
    Promote a model to a specific stage.
    
    Args:
        model_name: Name of registered model
        version: Version to promote (None = latest)
        stage: Stage to promote to (Production, Staging, Archived)
        mlflow_uri: MLFlow tracking URI
        auto_promote: Automatically promote if better than current
    
    Returns:
        True if promotion successful
    """
    mlflow.set_tracking_uri(mlflow_uri)
    client = MlflowClient(mlflow_uri)
    
    try:
        # Get all versions
        versions = client.search_model_versions(f"name='{model_name}'")
        
        if not versions:
            print(f"No versions found for model {model_name}")
            return False
        
        # Sort by version number
        versions = sorted(versions, key=lambda x: int(x.version), reverse=True)
        
        # Determine version to promote
        if version is None:
            candidate_version = versions[0]
            print(f"No version specified, using latest: {candidate_version.version}")
        else:
            candidate_version = next((v for v in versions if int(v.version) == version), None)
            if not candidate_version:
                print(f"Version {version} not found")
                return False
        
        # Get current production model
        production_versions = [v for v in versions if v.current_stage == "Production"]
        production_version = production_versions[0] if production_versions else None
        
        # Auto-promote check
        if auto_promote and production_version:
            comparison = compare_models(
                client,
                model_name,
                int(candidate_version.version),
                int(production_version.version)
            )
            
            print(f"\nModel Comparison:")
            print(f"  Candidate v{candidate_version.version} accuracy: {comparison['candidate_accuracy']:.4f}")
            print(f"  Production v{production_version.version} accuracy: {comparison['production_accuracy']:.4f}")
            print(f"  Improvement: {comparison['improvement']:.4f}")
            
            if not comparison['promote']:
                print(f"\nSkipping promotion: {comparison['reason']}")
                return False
            
            print(f"\nPromotion approved: {comparison['reason']}")
        
        # Archive old production model if exists
        if production_version and stage == "Production":
            print(f"\nArchiving old production model v{production_version.version}...")
            client.transition_model_version_stage(
                name=model_name,
                version=production_version.version,
                stage="Archived"
            )
        
        # Promote new model
        print(f"\nPromoting model v{candidate_version.version} to {stage}...")
        client.transition_model_version_stage(
            name=model_name,
            version=candidate_version.version,
            stage=stage
        )
        
        print(f"\n✓ Successfully promoted model v{candidate_version.version} to {stage}")
        
        return True
    
    except Exception as e:
        print(f"Error promoting model: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Promote MLFlow model to different stages')
    parser.add_argument('--model-name', type=str, default='iris_classifier',
                        help='Model name in registry')
    parser.add_argument('--version', type=int, default=None,
                        help='Model version to promote (default: latest)')
    parser.add_argument('--stage', type=str, default='Production',
                        choices=['Staging', 'Production', 'Archived'],
                        help='Stage to promote to')
    parser.add_argument('--mlflow-uri', type=str, default='http://localhost:5000',
                        help='MLFlow tracking URI')
    parser.add_argument('--auto-promote', action='store_true',
                        help='Automatically promote if better than current production')
    
    args = parser.parse_args()
    
    print("="*60)
    print("MODEL PROMOTION")
    print("="*60)
    
    success = promote_model(
        model_name=args.model_name,
        version=args.version,
        stage=args.stage,
        mlflow_uri=args.mlflow_uri,
        auto_promote=args.auto_promote
    )
    
    if success:
        print("\n✓ Promotion completed successfully")
    else:
        print("\n✗ Promotion failed")
        exit(1)


if __name__ == '__main__':
    main()

