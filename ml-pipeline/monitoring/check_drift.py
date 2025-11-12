"""
Script to check drift from ML service predictions and trigger retraining if needed.
"""
import argparse
import requests
import json
from datetime import datetime


def check_ml_service_drift(service_url: str) -> dict:
    """
    Check drift statistics from ML service.
    
    Args:
        service_url: URL of ML service
    
    Returns:
        Dictionary with drift statistics
    """
    try:
        response = requests.get(f"{service_url}/drift/stats", timeout=10)
        
        if response.status_code == 200:
            stats = response.json()
            return stats
        else:
            print(f"Error fetching drift stats: {response.status_code}")
            return None
    
    except Exception as e:
        print(f"Error connecting to ML service: {e}")
        return None


def evaluate_drift_threshold(stats: dict, data_drift_threshold: float = 0.1) -> dict:
    """
    Evaluate if drift exceeds thresholds.
    
    Args:
        stats: Drift statistics from ML service
        data_drift_threshold: Threshold for data drift score
    
    Returns:
        Dictionary with evaluation results
    """
    status = stats.get('status')
    
    if status != 'success':
        return {
            'needs_retraining': False,
            'reason': f"Cannot evaluate drift: {stats.get('message', 'Unknown error')}",
            'timestamp': datetime.now().isoformat()
        }
    
    data_drift_score = stats.get('data_drift_score', 0.0)
    concept_drift = stats.get('concept_drift', False)
    n_drifted = stats.get('n_drifted_features', 0)
    
    # Determine if retraining is needed
    needs_retraining = False
    reasons = []
    
    if data_drift_score > data_drift_threshold:
        needs_retraining = True
        reasons.append(f"Data drift score {data_drift_score:.4f} exceeds threshold {data_drift_threshold}")
    
    if concept_drift:
        needs_retraining = True
        reasons.append("Concept drift detected")
    
    if n_drifted > 2:  # More than 2 features drifted
        needs_retraining = True
        reasons.append(f"{n_drifted} features have drifted")
    
    result = {
        'needs_retraining': needs_retraining,
        'reasons': reasons,
        'data_drift_score': data_drift_score,
        'concept_drift': concept_drift,
        'n_drifted_features': n_drifted,
        'timestamp': datetime.now().isoformat()
    }
    
    return result


def trigger_retraining(airflow_url: str, dag_id: str = 'iris_model_retraining') -> bool:
    """
    Trigger Airflow DAG for retraining.
    
    Args:
        airflow_url: URL of Airflow webserver
        dag_id: DAG ID to trigger
    
    Returns:
        True if trigger successful
    """
    try:
        # Trigger DAG
        response = requests.post(
            f"{airflow_url}/api/v1/dags/{dag_id}/dagRuns",
            json={"conf": {}},
            timeout=10
        )
        
        if response.status_code in [200, 201]:
            print(f"✓ Triggered retraining DAG: {dag_id}")
            return True
        else:
            print(f"✗ Failed to trigger DAG: {response.status_code}")
            return False
    
    except Exception as e:
        print(f"✗ Error triggering retraining: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description='Check drift and trigger retraining if needed')
    parser.add_argument('--ml-service-url', type=str, default='http://localhost:8080',
                        help='ML service URL')
    parser.add_argument('--airflow-url', type=str, default='http://localhost:8081',
                        help='Airflow webserver URL')
    parser.add_argument('--data-drift-threshold', type=float, default=0.1,
                        help='Data drift threshold')
    parser.add_argument('--trigger-retraining', action='store_true',
                        help='Actually trigger retraining (otherwise just report)')
    parser.add_argument('--output-json', type=str, default=None,
                        help='Save results to JSON file')
    
    args = parser.parse_args()
    
    print("="*60)
    print("DRIFT MONITORING CHECK")
    print("="*60)
    print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Check drift from ML service
    print(f"\nChecking drift from ML service: {args.ml_service_url}")
    stats = check_ml_service_drift(args.ml_service_url)
    
    if stats is None:
        print("✗ Could not fetch drift statistics")
        exit(1)
    
    print(f"\nDrift Statistics:")
    print(f"  Status: {stats.get('status')}")
    print(f"  Data drift score: {stats.get('data_drift_score', 0):.4f}")
    print(f"  Concept drift: {stats.get('concept_drift', False)}")
    print(f"  Drifted features: {stats.get('n_drifted_features', 0)}/{stats.get('n_features', 4)}")
    print(f"  Current samples: {stats.get('current_samples', 0)}")
    print(f"  Reference samples: {stats.get('reference_samples', 0)}")
    
    # Evaluate thresholds
    evaluation = evaluate_drift_threshold(stats, args.data_drift_threshold)
    
    print(f"\nEvaluation:")
    print(f"  Needs retraining: {evaluation['needs_retraining']}")
    if evaluation['reasons']:
        print(f"  Reasons:")
        for reason in evaluation['reasons']:
            print(f"    - {reason}")
    
    # Trigger retraining if needed
    if evaluation['needs_retraining'] and args.trigger_retraining:
        print(f"\nTriggering retraining...")
        if trigger_retraining(args.airflow_url):
            print("✓ Retraining triggered successfully")
        else:
            print("✗ Failed to trigger retraining")
    elif evaluation['needs_retraining']:
        print(f"\n⚠ Retraining recommended but not triggered (use --trigger-retraining flag)")
    else:
        print(f"\n✓ No retraining needed at this time")
    
    # Save results to JSON if requested
    if args.output_json:
        results = {
            'drift_stats': stats,
            'evaluation': evaluation,
            'timestamp': datetime.now().isoformat()
        }
        
        with open(args.output_json, 'w') as f:
            json.dump(results, f, indent=2)
        
        print(f"\nResults saved to: {args.output_json}")
    
    print("\n" + "="*60)


if __name__ == '__main__':
    main()

