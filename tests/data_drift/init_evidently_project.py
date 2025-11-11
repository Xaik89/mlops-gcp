"""
Initialize Evidently Project in Workspace

This script creates a project in the Evidently workspace so it appears in the UI.
"""

import os
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '../../'))

WORKSPACE = os.environ.get("EVIDENTLY_WORKSPACE", "/workspace")
PROJECT_ID = "019a71e6-4f8e-72b0-a561-ecf6758139fd"
PROJECT_NAME = "Yolo-Detection-ex"

def create_project():
    """Create Evidently project using workspace API."""
    try:
        from evidently.ui.workspace import Workspace
        
        workspace_dir = Path(WORKSPACE)
        workspace_dir.mkdir(parents=True, exist_ok=True)
        
        # Create workspace
        ws = Workspace(str(workspace_dir))
        
        # Create or get project
        try:
            project = ws.create_project(PROJECT_NAME)
            project.description = "YOLO model data drift monitoring"
            project.save()
            print(f"✅ Created project: {PROJECT_NAME} (ID: {project.id})")
        except Exception as e:
            # Project might already exist
            projects = ws.list_projects()
            project = next((p for p in projects if p.name == PROJECT_NAME), None)
            if project:
                print(f"✅ Project already exists: {PROJECT_NAME} (ID: {project.id})")
            else:
                print(f"⚠️  Error creating project: {e}")
                raise
        
        # List all projects
        print("\n📋 Projects in workspace:")
        for p in ws.list_projects():
            print(f"   - {p.name} (ID: {p.id})")
        
    except ImportError:
        print("Error: Evidently not installed. Install with: pip install evidently")
        sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    create_project()

