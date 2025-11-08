import pandas as pd
from evidently.report import Report
from evidently.metric_preset import DataDriftPreset

def test_data_drift():
    """
    A conceptual test for data drift.
    This test creates a reference dataset and a "current" dataset with a noticeable
    shift in one of the features. It then uses Evidently AI to generate a
    data drift report. In a real-world scenario, you would assert specific
    conditions from the report's JSON output to pass or fail the test.
    """
    # Create a reference dataset (e.g., from training data)
    reference_data = {
        'feature1': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        'feature2': [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
        'target':   [0, 0, 0, 0, 0, 1, 1, 1, 1, 1]
    }
    reference_df = pd.DataFrame(reference_data)

    # Create a "current" dataset (e.g., from recent production data)
    # Introduce a drift in 'feature1'
    current_data = {
        'feature1': [5, 6, 7, 8, 9, 10, 11, 12, 13, 14], # Shifted values
        'feature2': [10, 9, 8, 7, 6, 5, 4, 3, 2, 1],
        'target':   [0, 0, 1, 1, 0, 1, 1, 1, 0, 1]
    }
    current_df = pd.DataFrame(current_data)

    # Generate the data drift report
    data_drift_report = Report(metrics=[
        DataDriftPreset(),
    ])
    data_drift_report.run(reference_data=reference_df, current_data=current_df)

    # Save the report to an HTML file for inspection
    report_path = "data_drift_report.html"
    data_drift_report.save_html(report_path)
    print(f"Data drift report saved to {report_path}")

    # In a real CI/CD pipeline, you would check the report's JSON output
    # for drift detection status.
    report_dict = data_drift_report.as_dict()
    
    # Example assertion: check if drift is detected in the dataset
    assert report_dict['metrics'][0]['result']['dataset_drift'] is True, "Data drift was not detected, but it should have been."

    print("Data drift test completed successfully.")

if __name__ == "__main__":
    test_data_drift()
