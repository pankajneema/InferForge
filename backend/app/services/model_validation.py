"""
Model Validation Service

Implements the Processing & Validation Worker layer:
- Validates incoming job data
- Runs data normalization scripts
- Schema validation
- Data integrity checks
- Routes valid jobs to Model Creation Queue
- Routes failed jobs to Repost Queue
"""

from typing import Any
from datetime import datetime, timezone
import json

from app.services.common import insert_audit_log


class ValidationError:
    """Represents a validation error with details."""
    
    def __init__(self, field: str, message: str, error_type: str = "validation"):
        self.field = field
        self.message = message
        self.error_type = error_type
        self.timestamp = datetime.now(timezone.utc).isoformat()
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "message": self.message,
            "type": self.error_type,
            "timestamp": self.timestamp,
        }


class ValidationResult:
    """Result of a validation operation."""
    
    def __init__(self, is_valid: bool = True):
        self.is_valid = is_valid
        self.errors = []
        self.warnings = []
        self.normalized_data = {}
    
    def add_error(self, field: str, message: str) -> None:
        """Add a validation error."""
        self.errors.append(ValidationError(field, message))
    
    def add_warning(self, field: str, message: str) -> None:
        """Add a validation warning."""
        self.warnings.append({
            "field": field,
            "message": message,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "is_valid": self.is_valid,
            "errors": [e.to_dict() for e in self.errors],
            "warnings": self.warnings,
            "normalized_data": self.normalized_data,
        }


class ModelValidationService:
    """
    Validates model creation jobs before processing.
    
    This service:
    1. Checks required fields
    2. Validates data types
    3. Runs normalization scripts
    4. Validates schema conformance
    5. Checks data integrity
    """
    
    # Required fields for model creation
    REQUIRED_FIELDS = [
        "user_id",
        "project_id",
        "model_id",
        "name",
        "learning_type",
        "algorithm",
        "config",
    ]
    
    # Valid learning types
    VALID_LEARNING_TYPES = [
        "supervised",
        "unsupervised",
        "reinforcement",
        "nlp",
        "vision",
    ]
    
    def __init__(self):
        self.validation_rules = self._init_rules()
    
    def validate_job(self, job_data: dict[str, Any]) -> ValidationResult:
        """
        Validate a complete model creation job.
        
        Args:
            job_data: The job data to validate
            
        Returns:
            ValidationResult with validation status and details
        """
        result = ValidationResult()
        
        # Step 1: Check required fields
        self._validate_required_fields(job_data, result)
        if not result.is_valid:
            return result
        
        # Step 2: Validate data types
        self._validate_data_types(job_data, result)
        if not result.is_valid:
            return result
        
        # Step 3: Normalize data
        self._normalize_data(job_data, result)
        if not result.is_valid:
            return result
        
        # Step 4: Validate schema
        self._validate_schema(job_data, result)
        if not result.is_valid:
            return result
        
        # Step 5: Check data integrity
        self._validate_data_integrity(job_data, result)
        
        return result
    
    def _validate_required_fields(
        self, job_data: dict[str, Any], result: ValidationResult
    ) -> None:
        """Validate that all required fields are present."""
        missing_fields = []
        
        for field in self.REQUIRED_FIELDS:
            if field not in job_data or job_data[field] is None:
                missing_fields.append(field)
        
        if missing_fields:
            result.is_valid = False
            result.add_error(
                "required_fields",
                f"Missing required fields: {', '.join(missing_fields)}"
            )
    
    def _validate_data_types(
        self, job_data: dict[str, Any], result: ValidationResult
    ) -> None:
        """Validate data types of fields."""
        type_checks = {
            "user_id": str,
            "project_id": str,
            "model_id": str,
            "name": str,
            "learning_type": str,
            "algorithm": str,
            "config": dict,
        }
        
        for field, expected_type in type_checks.items():
            if field in job_data:
                value = job_data[field]
                if not isinstance(value, expected_type):
                    result.is_valid = False
                    result.add_error(
                        field,
                        f"Expected {expected_type.__name__}, got {type(value).__name__}"
                    )
    
    def _normalize_data(
        self, job_data: dict[str, Any], result: ValidationResult
    ) -> None:
        """Apply data normalization rules."""
        try:
            normalized = job_data.copy()
            
            # Normalize string fields (trim whitespace)
            for field in ["name", "algorithm"]:
                if field in normalized and isinstance(normalized[field], str):
                    normalized[field] = normalized[field].strip()
            
            # Normalize learning_type (lowercase)
            if "learning_type" in normalized:
                normalized["learning_type"] = normalized["learning_type"].lower()
            
            # Ensure config is a dict
            if "config" not in normalized:
                normalized["config"] = {}
            
            result.normalized_data = normalized
            
        except Exception as e:
            result.is_valid = False
            result.add_error("normalization", f"Normalization failed: {str(e)}")
    
    def _validate_schema(
        self, job_data: dict[str, Any], result: ValidationResult
    ) -> None:
        """Validate job data against the schema."""
        learning_type = job_data.get("learning_type", "").lower()
        
        # Validate learning type
        if learning_type not in self.VALID_LEARNING_TYPES:
            result.is_valid = False
            result.add_error(
                "learning_type",
                f"Invalid learning type. Must be one of: {', '.join(self.VALID_LEARNING_TYPES)}"
            )
        
        # Validate name length
        name = job_data.get("name", "")
        if len(name) < 3 or len(name) > 100:
            result.is_valid = False
            result.add_error(
                "name",
                "Model name must be between 3 and 100 characters"
            )
        
        # Validate config structure
        config = job_data.get("config", {})
        if not isinstance(config, dict):
            result.is_valid = False
            result.add_error("config", "Config must be a dictionary")
    
    def _validate_data_integrity(
        self, job_data: dict[str, Any], result: ValidationResult
    ) -> None:
        """Check data integrity and relationships."""
        # Verify UUIDs format
        for uuid_field in ["user_id", "project_id", "model_id"]:
            value = job_data.get(uuid_field, "")
            if not self._is_valid_uuid(value):
                result.add_warning(
                    uuid_field,
                    f"{uuid_field} may not be a valid UUID format"
                )
        
        # Check for suspicious patterns
        config = job_data.get("config", {})
        if config and len(json.dumps(config)) > 10 * 1024 * 1024:  # 10MB limit
            result.is_valid = False
            result.add_error("config", "Config size exceeds 10MB limit")
    
    def _init_rules(self) -> dict[str, Any]:
        """Initialize validation rules."""
        return {
            "learning_type": self.VALID_LEARNING_TYPES,
            "name_min_length": 3,
            "name_max_length": 100,
            "config_max_size": 10 * 1024 * 1024,
        }
    
    @staticmethod
    def _is_valid_uuid(value: str) -> bool:
        """Check if value looks like a UUID."""
        if not isinstance(value, str):
            return False
        # Simple check for UUID format
        parts = value.split("-")
        return len(parts) == 5 and all(len(p) > 0 for p in parts)


class ModelValidationPipeline:
    """
    Complete validation pipeline for model creation.
    
    Orchestrates multiple validation steps and returns
    jobs ready for model creation queue or routes
    failures to the repost queue.
    """
    
    def __init__(self):
        self.validation_service = ModelValidationService()
        self.failed_jobs = []
        self.validated_jobs = []
    
    def process_job(
        self, job_data: dict[str, Any], user_id: str
    ) -> dict[str, Any]:
        """
        Process a job through the complete validation pipeline.
        
        Args:
            job_data: Raw job data from intake
            user_id: User who submitted the job
            
        Returns:
            Dictionary with validation result and routing decision
        """
        # Run validation
        validation_result = self.validation_service.validate_job(job_data)
        
        if validation_result.is_valid:
            # Route to model creation queue
            self.validated_jobs.append(job_data)
            
            insert_audit_log(
                user_id,
                action="model.validated",
                resource_type="model",
                resource_id=job_data.get("model_id"),
                detail={
                    "warnings": validation_result.warnings,
                    "validation_time": datetime.now(timezone.utc).isoformat(),
                },
            )
            
            return {
                "success": True,
                "status": "VALIDATED",
                "message": "Job passed validation and is ready for model creation",
                "route": "model_creation_queue",
                "normalized_data": validation_result.normalized_data,
            }
        else:
            # Route to repost queue for manual inspection
            self.failed_jobs.append({
                "job_data": job_data,
                "validation_result": validation_result.to_dict(),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
            
            insert_audit_log(
                user_id,
                action="model.validation_failed",
                resource_type="model",
                resource_id=job_data.get("model_id"),
                detail={
                    "errors": [e.to_dict() for e in validation_result.errors],
                    "validation_time": datetime.now(timezone.utc).isoformat(),
                },
            )
            
            return {
                "success": False,
                "status": "FAILED",
                "message": "Job failed validation",
                "route": "repost_queue",
                "errors": [e.to_dict() for e in validation_result.errors],
                "warnings": validation_result.warnings,
            }


# Singleton instance
_validation_service = None
_validation_pipeline = None


def get_model_validation_service() -> ModelValidationService:
    """Get or create the model validation service singleton."""
    global _validation_service
    if _validation_service is None:
        _validation_service = ModelValidationService()
    return _validation_service


def get_model_validation_pipeline() -> ModelValidationPipeline:
    """Get or create the model validation pipeline singleton."""
    global _validation_pipeline
    if _validation_pipeline is None:
        _validation_pipeline = ModelValidationPipeline()
    return _validation_pipeline
