"""
Drift analysis using Evidently for Iris classification.
"""
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset, DataQualityPreset, ClassificationPreset
from evidently.test_suite import TestSuite
from evidently.tests import (
    TestColumnDrift,
    TestShareOfDriftedColumns,
    TestAccuracyScore,
    TestPrecisionScore
)
import argparse
import os


class IrisDriftAnalyzer:
    """Analyze data and concept drift for Iris classification."""
    
    def __init__(self, reference_data: pd.DataFrame):
        """
        Initialize drift analyzer.
        
        Args:
            reference_data: Reference (baseline) data
        """
        self.reference_data = reference_data
        self.feature_columns = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']
        
    def analyze_data_drift(self, current_data: pd.DataFrame) -> dict:
        """
        Analyze data drift between reference and current data.
        
        Args:
            current_data: Current production data
        
        Returns:
            Dictionary with drift analysis results
        """
        # Prepare data
        reference = self.reference_data[self.feature_columns].copy()
        current = current_data[self.feature_columns].copy()
        
        # Create drift report
        report = Report(metrics=[DataDriftPreset()])
        report.run(reference_data=reference, current_data=current)
        
        # Extract results
        report_dict = report.as_dict()
        
        # Parse drift metrics
        drift_metrics = report_dict.get('metrics', [])
        
        n_features = len(self.feature_columns)
        n_drifted = 0
        drifted_features = []
        
        for metric in drift_metrics:
            if metric.get('metric') == 'DatasetDriftMetric':
                result = metric.get('result', {})
                n_drifted = result.get('number_of_drifted_columns', 0)
                drift_by_columns = result.get('drift_by_columns', {})
                
                for col, drift_info in drift_by_columns.items():
                    if drift_info.get('drift_detected', False):
                        drifted_features.append(col)
        
        drift_score = n_drifted / n_features if n_features > 0 else 0.0
        
        results = {
            'drift_detected': n_drifted > 0,
            'drift_score': drift_score,
            'n_drifted_features': n_drifted,
            'n_features': n_features,
            'drifted_features': drifted_features,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"\nData Drift Analysis:")
        print(f"  Drift detected: {results['drift_detected']}")
        print(f"  Drift score: {results['drift_score']:.4f}")
        print(f"  Drifted features: {results['n_drifted_features']}/{results['n_features']}")
        if drifted_features:
            print(f"  Features with drift: {', '.join(drifted_features)}")
        
        return results
    
    def analyze_concept_drift(
        self,
        current_data: pd.DataFrame,
        target_column: str = 'target'
    ) -> dict:
        """
        Analyze concept drift (change in target distribution).
        
        Args:
            current_data: Current production data
            target_column: Name of target column
        
        Returns:
            Dictionary with concept drift analysis
        """
        ref_dist = self.reference_data[target_column].value_counts(normalize=True).sort_index()
        cur_dist = current_data[target_column].value_counts(normalize=True).sort_index()
        
        # Calculate distribution shift
        class_names = {0: 'setosa', 1: 'versicolor', 2: 'virginica'}
        shifts = {}
        
        for class_id in [0, 1, 2]:
            ref_prop = ref_dist.get(class_id, 0)
            cur_prop = cur_dist.get(class_id, 0)
            shift = abs(cur_prop - ref_prop)
            shifts[class_names[class_id]] = {
                'reference_proportion': float(ref_prop),
                'current_proportion': float(cur_prop),
                'shift': float(shift)
            }
        
        # Determine if concept drift exists (threshold: 20% shift in any class)
        max_shift = max(s['shift'] for s in shifts.values())
        concept_drift_detected = max_shift > 0.2
        
        results = {
            'concept_drift_detected': concept_drift_detected,
            'max_distribution_shift': max_shift,
            'class_distribution_shifts': shifts,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"\nConcept Drift Analysis:")
        print(f"  Concept drift detected: {results['concept_drift_detected']}")
        print(f"  Max distribution shift: {results['max_distribution_shift']:.4f}")
        print(f"  Distribution shifts by class:")
        for class_name, shift_info in shifts.items():
            print(f"    {class_name}: {shift_info['shift']:.4f} "
                  f"(ref: {shift_info['reference_proportion']:.3f}, "
                  f"cur: {shift_info['current_proportion']:.3f})")
        
        return results
    
    def analyze_prediction_drift(
        self,
        current_data: pd.DataFrame,
        prediction_column: str = 'predicted_class'
    ) -> dict:
        """
        Analyze drift in model predictions.
        
        Args:
            current_data: Current production data with predictions
            prediction_column: Name of prediction column
        
        Returns:
            Dictionary with prediction drift analysis
        """
        if prediction_column not in self.reference_data.columns:
            return {
                'error': 'Reference data does not contain predictions',
                'timestamp': datetime.now().isoformat()
            }
        
        if prediction_column not in current_data.columns:
            return {
                'error': 'Current data does not contain predictions',
                'timestamp': datetime.now().isoformat()
            }
        
        ref_pred_dist = self.reference_data[prediction_column].value_counts(normalize=True).sort_index()
        cur_pred_dist = current_data[prediction_column].value_counts(normalize=True).sort_index()
        
        class_names = {0: 'setosa', 1: 'versicolor', 2: 'virginica'}
        pred_shifts = {}
        
        for class_id in [0, 1, 2]:
            ref_prop = ref_pred_dist.get(class_id, 0)
            cur_prop = cur_pred_dist.get(class_id, 0)
            shift = abs(cur_prop - ref_prop)
            pred_shifts[class_names[class_id]] = {
                'reference_proportion': float(ref_prop),
                'current_proportion': float(cur_prop),
                'shift': float(shift)
            }
        
        max_shift = max(s['shift'] for s in pred_shifts.values())
        prediction_drift_detected = max_shift > 0.15
        
        results = {
            'prediction_drift_detected': prediction_drift_detected,
            'max_prediction_shift': max_shift,
            'prediction_distribution_shifts': pred_shifts,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"\nPrediction Drift Analysis:")
        print(f"  Prediction drift detected: {results['prediction_drift_detected']}")
        print(f"  Max prediction shift: {results['max_prediction_shift']:.4f}")
        
        return results
    
    def generate_html_report(
        self,
        current_data: pd.DataFrame,
        output_path: str,
        include_target: bool = True
    ):
        """
        Generate comprehensive HTML drift report.
        
        Args:
            current_data: Current production data
            output_path: Path to save HTML report
            include_target: Whether to include target column in report
        """
        # Prepare data
        if include_target and 'target' in current_data.columns:
            reference = self.reference_data[self.feature_columns + ['target']].copy()
            current = current_data[self.feature_columns + ['target']].copy()
        else:
            reference = self.reference_data[self.feature_columns].copy()
            current = current_data[self.feature_columns].copy()
        
        # Create comprehensive report
        report = Report(metrics=[
            DataDriftPreset(),
            DataQualityPreset()
        ])
        
        report.run(reference_data=reference, current_data=current)
        
        # Save report
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        report.save_html(output_path)
        
        print(f"\nHTML report saved to: {output_path}")
    
    def run_drift_tests(self, current_data: pd.DataFrame) -> dict:
        """
        Run drift test suite.
        
        Args:
            current_data: Current production data
        
        Returns:
            Dictionary with test results
        """
        reference = self.reference_data[self.feature_columns].copy()
        current = current_data[self.feature_columns].copy()
        
        # Create test suite
        test_suite = TestSuite(tests=[
            TestShareOfDriftedColumns(lt=0.3),  # Less than 30% columns drifted
            TestColumnDrift(column_name='sepal_length'),
            TestColumnDrift(column_name='petal_length')
        ])
        
        test_suite.run(reference_data=reference, current_data=current)
        
        # Get results
        results = test_suite.as_dict()
        
        # Count passed/failed tests
        tests_results = results.get('tests', [])
        n_passed = sum(1 for t in tests_results if t.get('status') == 'SUCCESS')
        n_failed = sum(1 for t in tests_results if t.get('status') == 'FAIL')
        
        summary = {
            'all_tests_passed': n_failed == 0,
            'n_tests': len(tests_results),
            'n_passed': n_passed,
            'n_failed': n_failed,
            'timestamp': datetime.now().isoformat()
        }
        
        print(f"\nDrift Tests:")
        print(f"  Tests passed: {n_passed}/{len(tests_results)}")
        print(f"  Tests failed: {n_failed}/{len(tests_results)}")
        
        return summary


def main():
    parser = argparse.ArgumentParser(description='Analyze data drift for Iris model')
    parser.add_argument('--reference-data', type=str, required=True,
                        help='Path to reference data CSV')
    parser.add_argument('--current-data', type=str, required=True,
                        help='Path to current data CSV')
    parser.add_argument('--output-report', type=str, default='/tmp/drift_report.html',
                        help='Path to save HTML report')
    parser.add_argument('--analyze-concept-drift', action='store_true',
                        help='Analyze concept drift (requires target column)')
    
    args = parser.parse_args()
    
    print("="*60)
    print("DRIFT ANALYSIS")
    print("="*60)
    
    # Load data
    print(f"\nLoading reference data from: {args.reference_data}")
    reference_df = pd.read_csv(args.reference_data)
    
    print(f"Loading current data from: {args.current_data}")
    current_df = pd.read_csv(args.current_data)
    
    print(f"\nReference data: {len(reference_df)} samples")
    print(f"Current data: {len(current_df)} samples")
    
    # Initialize analyzer
    analyzer = IrisDriftAnalyzer(reference_df)
    
    # Analyze data drift
    data_drift_results = analyzer.analyze_data_drift(current_df)
    
    # Analyze concept drift if requested
    if args.analyze_concept_drift:
        if 'target' in current_df.columns:
            concept_drift_results = analyzer.analyze_concept_drift(current_df)
        else:
            print("\nWarning: Cannot analyze concept drift, 'target' column not found")
    
    # Run drift tests
    test_results = analyzer.run_drift_tests(current_df)
    
    # Generate HTML report
    analyzer.generate_html_report(
        current_df,
        args.output_report,
        include_target='target' in current_df.columns
    )
    
    # Summary
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Data drift detected: {data_drift_results['drift_detected']}")
    print(f"Drift score: {data_drift_results['drift_score']:.4f}")
    print(f"All tests passed: {test_results['all_tests_passed']}")
    print(f"Report saved to: {args.output_report}")


if __name__ == '__main__':
    main()

