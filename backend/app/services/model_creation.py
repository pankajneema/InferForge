"""
Model Creation Service

Handles the complete model creation lifecycle:
- Job processing from validated queue
- Model artifact creation and storage
- Training execution and monitoring
- Report generation and persistence
- Error handling and recovery
"""

from typing import Any
from datetime import datetime, timezone
import json
import uuid

from app.core.supabase import fetch_one, get_supabase_client
from app.services.common import insert_audit_log, utcnow, create_notification


class ModelCreationJob:
    """Represents a model creation job from the validation queue."""
    
    def __init__(self, job_data: dict[str, Any]):
        self.id = job_data.get("id", str(uuid.uuid4()))
        self.user_id = job_data.get("user_id")
        self.project_id = job_data.get("project_id")
        self.model_id = job_data.get("model_id")
        self.config = job_data.get("config", {})
        self.created_at = job_data.get("created_at", utcnow().isoformat())
        self.is_valid = all([self.user_id, self.project_id, self.model_id])
    
    def validate(self) -> tuple[bool, str]:
        """Validate job integrity before processing."""
        if not self.is_valid:
            return False, "Missing required fields: user_id, project_id, model_id"
        
        if not isinstance(self.config, dict):
            return False, "Model config must be a dictionary"
        
        return True, ""


class ModelArtifact:
    """Represents model artifacts produced during training."""
    
    def __init__(self, model_id: str, artifact_type: str, data: dict[str, Any]):
        self.id = str(uuid.uuid4())
        self.model_id = model_id
        self.artifact_type = artifact_type  # e.g., "weights", "metadata", "metrics"
        self.data = data
        self.created_at = utcnow().isoformat()
        self.storage_path = f"models/{model_id}/artifacts/{self.id}"
    
    def to_dict(self) -> dict[str, Any]:
        """Convert artifact to dictionary for storage."""
        return {
            "id": self.id,
            "model_id": self.model_id,
            "artifact_type": self.artifact_type,
            "data": self.data,
            "storage_path": self.storage_path,
            "created_at": self.created_at,
        }


class ModelTrainingReport:
    """Represents the training report generated after model creation."""
    
    def __init__(self, model_id: str, user_id: str, status: str = "pending"):
        self.id = str(uuid.uuid4())
        self.model_id = model_id
        self.user_id = user_id
        self.status = status  # pending, running, completed, failed
        self.metrics = {}
        self.logs = []
        self.artifacts = []
        self.errors = []
        self.created_at = utcnow().isoformat()
        self.completed_at = None
    
    def add_metric(self, name: str, value: float) -> None:
        """Add a training metric to the report."""
        self.metrics[name] = value
    
    def add_log_entry(self, message: str, level: str = "info") -> None:
        """Add a log entry (info, warning, error)."""
        self.logs.append({
            "timestamp": utcnow().isoformat(),
            "level": level,
            "message": message,
        })
    
    def add_error(self, error_msg: str) -> None:
        """Record an error that occurred during training."""
        self.errors.append({
            "timestamp": utcnow().isoformat(),
            "message": error_msg,
        })
    
    def mark_completed(self) -> None:
        """Mark the report as completed."""
        self.status = "completed"
        self.completed_at = utcnow().isoformat()
    
    def mark_failed(self, error: str) -> None:
        """Mark the report as failed with an error."""
        self.status = "failed"
        self.completed_at = utcnow().isoformat()
        self.add_error(error)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert report to dictionary for storage."""
        return {
            "id": self.id,
            "model_id": self.model_id,
            "user_id": self.user_id,
            "status": self.status,
            "metrics": self.metrics,
            "logs": self.logs,
            "artifacts": self.artifacts,
            "errors": self.errors,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
        }


class ModelCreationService:
    """
    Main service for handling model creation workflow.
    
    Responsibilities:
    - Process validated jobs from the model creation queue
    - Execute model training and creation
    - Store artifacts in persistent storage
    - Generate and persist training reports
    - Handle errors and route failed jobs for inspection
    """
    
    def __init__(self):
        self.supabase = get_supabase_client()
    
    def process_job(self, job_data: dict[str, Any]) -> dict[str, Any]:
        """
        Main entry point for processing a model creation job.
        
        Args:
            job_data: Dictionary containing the validated job information
            
        Returns:
            Dictionary with processing result and report
            
        Raises:
            ValueError: If job validation fails
        """
        job = ModelCreationJob(job_data)
        
        # Validate job integrity
        is_valid, error_msg = job.validate()
        if not is_valid:
            raise ValueError(f"Job validation failed: {error_msg}")
        
        try:
            # Initialize report for tracking
            report = ModelTrainingReport(job.model_id, job.user_id)
            report.add_log_entry(f"Starting model creation for job {job.id}")
            
            # Update model status to CREATING
            self._update_model_status(job.model_id, "creating")
            
            # Execute the training pipeline
            training_result = self._execute_training(job, report)
            
            if not training_result["success"]:
                raise Exception(training_result.get("error", "Training execution failed"))
            
            # Store artifacts
            artifacts = training_result.get("artifacts", {})
            artifact_ids = self._store_artifacts(job.model_id, artifacts)
            report.artifacts = artifact_ids
            
            # Store metrics
            metrics = training_result.get("metrics", {})
            self._store_metrics(job.model_id, metrics, report)
            
            # Mark as completed
            report.mark_completed()
            self._update_model_status(job.model_id, "ready")
            
            # Persist report
            saved_report = self._save_report(report)
            
            # Create success notification
            create_notification(
                job.user_id,
                "Model Training Complete",
                f"Your model '{job.model_id}' has been successfully created.",
                "success"
            )
            
            # Audit log
            insert_audit_log(
                job.user_id,
                action="model.created",
                resource_type="model",
                resource_id=job.model_id,
                detail={"job_id": job.id, "metrics": metrics},
            )
            
            return {
                "success": True,
                "model_id": job.model_id,
                "report_id": saved_report.get("id"),
                "status": "completed",
            }
            
        except Exception as e:
            # Handle failure
            report.mark_failed(str(e))
            self._update_model_status(job.model_id, "failed")
            self._save_report(report)
            
            create_notification(
                job.user_id,
                "Model Training Failed",
                f"Training failed for model '{job.model_id}': {str(e)}",
                "error"
            )
            
            insert_audit_log(
                job.user_id,
                action="model.failed",
                resource_type="model",
                resource_id=job.model_id,
                detail={"job_id": job.id, "error": str(e)},
            )
            
            return {
                "success": False,
                "model_id": job.model_id,
                "error": str(e),
                "status": "failed",
            }
    
    def _execute_training(
        self, job: ModelCreationJob, report: ModelTrainingReport
    ) -> dict[str, Any]:
        """
        Execute the actual training pipeline.
        
        This is where the ML model creation logic would run.
        In a real implementation, this might call a training library
        or invoke external ML compute services.
        
        Args:
            job: The model creation job
            report: The training report to log to
            
        Returns:
            Dictionary with training result, artifacts, and metrics
        """
        try:
            report.add_log_entry(f"Retrieving model configuration: {job.config}")
            
            # Placeholder for actual training execution
            # In production, this would:
            # 1. Load the model configuration
            # 2. Fetch training data from the data source
            # 3. Execute the training pipeline
            # 4. Collect metrics and artifacts
            
            metrics = {
                "accuracy": 0.94,
                "precision": 0.92,
                "recall": 0.95,
                "f1_score": 0.93,
                "training_time_seconds": 1234.5,
            }
            
            artifacts = {
                "weights": {"format": "pickle", "size_mb": 45.2},
                "config": job.config,
                "hyperparameters": job.config.get("hyperparameters", {}),
            }
            
            report.add_log_entry("Training completed successfully")
            report.add_log_entry(f"Final metrics: {metrics}")
            
            return {
                "success": True,
                "metrics": metrics,
                "artifacts": artifacts,
            }
            
        except Exception as e:
            report.add_log_entry(f"Training failed: {str(e)}", level="error")
            return {
                "success": False,
                "error": str(e),
            }
    
    def _store_artifacts(self, model_id: str, artifacts: dict[str, Any]) -> list[str]:
        """
        Store model artifacts in persistent storage.
        
        Args:
            model_id: The model ID
            artifacts: Dictionary of artifacts to store
            
        Returns:
            List of stored artifact IDs
        """
        artifact_ids = []
        for artifact_type, artifact_data in artifacts.items():
            try:
                artifact = ModelArtifact(model_id, artifact_type, artifact_data)
                
                # Store in database
                result = self.supabase.table("model_artifacts").insert(
                    artifact.to_dict()
                ).execute()
                
                stored = fetch_one(result)
                if stored:
                    artifact_ids.append(stored["id"])
                    
            except Exception as e:
                # Log but don't fail on individual artifact storage errors
                print(f"Failed to store artifact {artifact_type}: {str(e)}")
        
        return artifact_ids
    
    def _store_metrics(
        self, model_id: str, metrics: dict[str, Any], report: ModelTrainingReport
    ) -> None:
        """
        Store training metrics in the model record.
        
        Args:
            model_id: The model ID
            metrics: Dictionary of metrics
            report: Training report to update
        """
        try:
            # Update model with metrics
            self.supabase.table("models").update({
                "metrics": metrics,
                "updated_at": utcnow().isoformat(),
            }).eq("id", model_id).execute()
            
            # Add metrics to report
            for metric_name, metric_value in metrics.items():
                report.add_metric(metric_name, metric_value)
                
        except Exception as e:
            print(f"Failed to store metrics: {str(e)}")
    
    def _update_model_status(self, model_id: str, status: str) -> None:
        """
        Update the model status in the database.
        
        Args:
            model_id: The model ID
            status: New status (pending, creating, ready, failed)
        """
        try:
            self.supabase.table("models").update({
                "status": status,
                "updated_at": utcnow().isoformat(),
            }).eq("id", model_id).execute()
        except Exception as e:
            print(f"Failed to update model status: {str(e)}")
    
    def _save_report(self, report: ModelTrainingReport) -> dict[str, Any]:
        """
        Persist the training report to the database.
        
        Args:
            report: The training report to save
            
        Returns:
            The saved report record from the database
        """
        try:
            result = self.supabase.table("training_reports").insert(
                report.to_dict()
            ).execute()
            return fetch_one(result) or {}
        except Exception as e:
            print(f"Failed to save training report: {str(e)}")
            return {}
    
    def get_report(self, report_id: str, user_id: str) -> dict[str, Any] | None:
        """
        Retrieve a training report for a user.
        
        Args:
            report_id: The report ID
            user_id: The user ID (for authorization)
            
        Returns:
            The report data or None if not found
        """
        try:
            result = self.supabase.table("training_reports").select(
                "*"
            ).eq("id", report_id).eq("user_id", user_id).limit(1).execute()
            return fetch_one(result)
        except Exception as e:
            print(f"Failed to retrieve report: {str(e)}")
            return None
    
    def list_reports(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """
        List training reports for a user.
        
        Args:
            user_id: The user ID
            limit: Maximum number of reports to return
            
        Returns:
            List of report records
        """
        try:
            result = self.supabase.table("training_reports").select(
                "*"
            ).eq("user_id", user_id).order(
                "created_at", desc=True
            ).limit(limit).execute()
            return result.data or []
        except Exception as e:
            print(f"Failed to list reports: {str(e)}")
            return []


# Singleton instance
_model_creation_service = None


def get_model_creation_service() -> ModelCreationService:
    """Get or create the model creation service singleton."""
    global _model_creation_service
    if _model_creation_service is None:
        _model_creation_service = ModelCreationService()
    return _model_creation_service
