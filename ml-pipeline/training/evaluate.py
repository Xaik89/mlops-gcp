"""
Model evaluation metrics and utilities.
"""
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    roc_auc_score
)
from typing import Dict, Any
import matplotlib.pyplot as plt
import seaborn as sns
import io
import base64


def evaluate_model(model, X_test, y_test) -> Dict[str, Any]:
    """
    Evaluate model and return comprehensive metrics.
    
    Args:
        model: Trained model
        X_test: Test features
        y_test: Test labels
    
    Returns:
        Dictionary with evaluation metrics
    """
    # Predictions
    y_pred = model.predict(X_test)
    y_pred_proba = model.predict_proba(X_test)
    
    # Basic metrics
    metrics = {
        'accuracy': float(accuracy_score(y_test, y_pred)),
        'precision_macro': float(precision_score(y_test, y_pred, average='macro')),
        'precision_weighted': float(precision_score(y_test, y_pred, average='weighted')),
        'recall_macro': float(recall_score(y_test, y_pred, average='macro')),
        'recall_weighted': float(recall_score(y_test, y_pred, average='weighted')),
        'f1_macro': float(f1_score(y_test, y_pred, average='macro')),
        'f1_weighted': float(f1_score(y_test, y_pred, average='weighted')),
    }
    
    # Per-class metrics
    class_names = ['setosa', 'versicolor', 'virginica']
    for i, class_name in enumerate(class_names):
        # Binary mask for this class
        y_test_binary = (y_test == i).astype(int)
        y_pred_binary = (y_pred == i).astype(int)
        
        metrics[f'precision_{class_name}'] = float(precision_score(y_test_binary, y_pred_binary))
        metrics[f'recall_{class_name}'] = float(recall_score(y_test_binary, y_pred_binary))
        metrics[f'f1_{class_name}'] = float(f1_score(y_test_binary, y_pred_binary))
    
    # Confusion matrix
    cm = confusion_matrix(y_test, y_pred)
    metrics['confusion_matrix'] = cm.tolist()
    
    # ROC AUC (one-vs-rest)
    try:
        metrics['roc_auc_ovr'] = float(roc_auc_score(y_test, y_pred_proba, multi_class='ovr'))
    except:
        metrics['roc_auc_ovr'] = None
    
    # Classification report
    metrics['classification_report'] = classification_report(
        y_test, y_pred, 
        target_names=class_names,
        output_dict=True
    )
    
    return metrics


def print_evaluation_report(metrics: Dict[str, Any]):
    """
    Print formatted evaluation report.
    
    Args:
        metrics: Dictionary with evaluation metrics
    """
    print("\n" + "="*50)
    print("MODEL EVALUATION REPORT")
    print("="*50)
    
    print(f"\nOverall Metrics:")
    print(f"  Accuracy:           {metrics['accuracy']:.4f}")
    print(f"  Precision (macro):  {metrics['precision_macro']:.4f}")
    print(f"  Recall (macro):     {metrics['recall_macro']:.4f}")
    print(f"  F1 Score (macro):   {metrics['f1_macro']:.4f}")
    
    if metrics.get('roc_auc_ovr'):
        print(f"  ROC AUC (OvR):      {metrics['roc_auc_ovr']:.4f}")
    
    print(f"\nPer-Class Metrics:")
    for class_name in ['setosa', 'versicolor', 'virginica']:
        print(f"  {class_name.capitalize()}:")
        print(f"    Precision: {metrics[f'precision_{class_name}']:.4f}")
        print(f"    Recall:    {metrics[f'recall_{class_name}']:.4f}")
        print(f"    F1 Score:  {metrics[f'f1_{class_name}']:.4f}")
    
    print(f"\nConfusion Matrix:")
    cm = np.array(metrics['confusion_matrix'])
    print(cm)
    
    print("="*50 + "\n")


def plot_confusion_matrix(cm: np.ndarray, save_path: str = None) -> str:
    """
    Plot confusion matrix and return as base64 string or save to file.
    
    Args:
        cm: Confusion matrix
        save_path: Path to save plot (optional)
    
    Returns:
        Base64 encoded image string (if save_path is None)
    """
    fig, ax = plt.subplots(figsize=(8, 6))
    
    class_names = ['Setosa', 'Versicolor', 'Virginica']
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
                xticklabels=class_names, yticklabels=class_names,
                ax=ax)
    
    ax.set_xlabel('Predicted')
    ax.set_ylabel('Actual')
    ax.set_title('Confusion Matrix')
    
    if save_path:
        plt.savefig(save_path, bbox_inches='tight', dpi=150)
        plt.close()
        return save_path
    else:
        # Convert to base64
        buf = io.BytesIO()
        plt.savefig(buf, format='png', bbox_inches='tight', dpi=150)
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        plt.close()
        return img_base64


def compare_models(model_metrics: Dict[str, Dict[str, Any]]) -> Dict[str, str]:
    """
    Compare multiple models and determine the best one.
    
    Args:
        model_metrics: Dictionary mapping model names to their metrics
    
    Returns:
        Dictionary with comparison results
    """
    if not model_metrics:
        return {"error": "No models to compare"}
    
    # Compare by accuracy
    best_model = max(model_metrics.items(), key=lambda x: x[1]['accuracy'])
    
    comparison = {
        'best_model': best_model[0],
        'best_accuracy': best_model[1]['accuracy'],
        'comparison_table': {}
    }
    
    # Create comparison table
    for model_name, metrics in model_metrics.items():
        comparison['comparison_table'][model_name] = {
            'accuracy': metrics['accuracy'],
            'f1_macro': metrics['f1_macro'],
            'precision_macro': metrics['precision_macro'],
            'recall_macro': metrics['recall_macro']
        }
    
    print("\n" + "="*50)
    print("MODEL COMPARISON")
    print("="*50)
    print(f"\nBest Model: {best_model[0]} (Accuracy: {best_model[1]['accuracy']:.4f})")
    print(f"\nComparison Table:")
    print(f"{'Model':<20} {'Accuracy':<10} {'F1 Macro':<10} {'Precision':<10} {'Recall':<10}")
    print("-" * 60)
    
    for model_name, scores in comparison['comparison_table'].items():
        print(f"{model_name:<20} {scores['accuracy']:<10.4f} {scores['f1_macro']:<10.4f} "
              f"{scores['precision_macro']:<10.4f} {scores['recall_macro']:<10.4f}")
    
    print("="*50 + "\n")
    
    return comparison

