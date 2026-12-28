"""Review one registered Iris candidate. Run only when no other writer is active."""
import argparse
import sys
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from training.promotion import evaluate_candidate, promote_best_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-name", default="iris_classifier")
    parser.add_argument("--version", type=int, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--stage", choices=["Production", "Staging", "Archived"],
                        default="Production")
    parser.add_argument("--mlflow-uri", default="http://localhost:5000")
    args = parser.parse_args()
    mlflow.set_tracking_uri(args.mlflow_uri)
    client = MlflowClient()
    if args.stage != "Production":
        model = client.get_model_version(args.model_name, str(args.version))
        if model.run_id != args.run_id or model.current_stage == "Production":
            parser.error("Check the run ID and leave the active model in Production")
        client.transition_model_version_stage(args.model_name, str(args.version), args.stage)
        return
    decision = evaluate_candidate(client, args.model_name, args.version, args.run_id)
    print(decision)
    if not promote_best_model(client, decision):
        raise SystemExit("Candidate did not meet the promotion criteria")


if __name__ == "__main__":
    main()
