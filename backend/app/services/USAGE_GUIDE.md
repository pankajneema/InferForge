# InferForge Services Usage Guide

## Architecture Overview

InferForge implements a queue-driven model creation pipeline based on the HLD v1.0:

```
UI Client
   ↓
Core API (REST endpoints)
   ↓
[Model Validation] → PASS → [Model Creation] → COMPLETE
   ↓                                            ↓
  FAIL ──────────────────→ [Repost Queue] ← ← ┘
```

---

## 04 - USAGE EXAMPLES

### 4.1 Creating a Model (End-to-End Flow)

```python
from app.services import (
    get_model_validation_pipeline,
    get_model_creation_service,
)

# Example: User submits model creation request via API
user_id = "user-uuid-123"
job_data = {
    "user_id": user_id,
    "project_id": "project-uuid-456",
    "model_id": "model-uuid-789",
    "name": "Customer Churn Predictor v2",
    "learning_type": "supervised",
    "algorithm": "XGBoost",
    "config": {
        "hyperparameters": {
            "n_estimators": 100,
            "max_depth": 10,
            "learning_rate": 0.1,
        },
        "training_params": {
            "test_split": 0.2,
            "random_seed": 42,
            "cv_folds": 5,
        },
    },
}

# STEP 1: Validate the job
validation_pipeline = get_model_validation_pipeline()
validation_result = validation_pipeline.process_job(job_data, user_id)

if validation_result["success"]:
    print(f"✓ Job validated: {validation_result['message']}")
    normalized_job = validation_result["normalized_data"]
    
    # STEP 2: Process the validated job
    model_service = get_model_creation_service()
    creation_result = model_service.process_job(normalized_job)
    
    if creation_result["success"]:
        print(f"✓ Model created: {creation_result['model_id']}")
        print(f"  Report ID: {creation_result['report_id']}")
    else:
        print(f"✗ Model creation failed: {creation_result['error']}")
else:
    print(f"✗ Validation failed:")
    for error in validation_result["errors"]:
        print(f"  - {error['field']}: {error['message']}")
```

### 4.2 Using the Job Queue

```python
from app.services import (
    ModelCreationJobProcessor,
    JobQueue,
    JobMessage,
)

# Initialize processor and queue
processor = ModelCreationJobProcessor()
job_queue = JobQueue(processor)

# Create a job message
job = JobMessage(
    id="job-uuid",
    user_id="user-uuid-123",
    project_id="project-uuid-456",
    model_id="model-uuid-789",
    config={...},
)

# Enqueue the job
job_id = job_queue.enqueue_job(job)
print(f"Enqueued: {job_id}")

# Consume and process the job
result = job_queue.consume_job(job)
print(f"Result: {result}")
```

### 4.3 Direct Validation Usage

```python
from app.services import (
    get_model_validation_service,
)

validation_service = get_model_validation_service()

# Validate job data
job_data = {
    "user_id": "user-123",
    "project_id": "project-456",
    "model_id": "model-789",
    "name": "My Model",
    "learning_type": "supervised",
    "algorithm": "RandomForest",
    "config": {...},
}

result = validation_service.validate_job(job_data)

if result.is_valid:
    print("✓ Valid job")
    print(f"Normalized data: {result.normalized_data}")
else:
    print("✗ Validation errors:")
    for error in result.errors:
        print(f"  {error.field}: {error.message}")
    
    if result.warnings:
        print("\nWarnings:")
        for warning in result.warnings:
            print(f"  {warning['field']}: {warning['message']}")
```

### 4.4 Accessing Training Reports

```python
from app.services import get_model_creation_service

service = get_model_creation_service()

# Get a specific report
report = service.get_report(
    report_id="report-uuid",
    user_id="user-uuid-123"
)
print(f"Report status: {report['status']}")
print(f"Metrics: {report['metrics']}")
print(f"Logs: {report['logs']}")

# List all reports for a user
reports = service.list_reports(
    user_id="user-uuid-123",
    limit=10
)
for report in reports:
    print(f"  - {report['id']}: {report['status']}")
```

---

## 05 - SERVICE INITIALIZATION

Each service can be initialized as a singleton:

```python
from app.services import (
    get_model_creation_service,
    get_model_validation_service,
    get_model_validation_pipeline,
)

# Services are lazily initialized on first call
service1 = get_model_creation_service()
service2 = get_model_creation_service()

# Both reference the same instance
assert service1 is service2
```

---

## 06 - ERROR HANDLING

### Validation Errors

```python
try:
    result = validation_pipeline.process_job(job_data, user_id)
    if not result["success"]:
        errors = result["errors"]
        # Handle validation errors
        for error in errors:
            print(f"Field '{error['field']}': {error['message']}")
except Exception as e:
    print(f"Validation pipeline error: {e}")
```

### Model Creation Errors

```python
try:
    result = model_service.process_job(job_data)
    if not result["success"]:
        print(f"Model creation failed: {result['error']}")
        # Check report for detailed logs
        report = service.get_report(report_id, user_id)
        print(f"Training logs: {report['logs']}")
except Exception as e:
    print(f"Service error: {e}")
```

### Job Queue Failures

```python
result = job_queue.consume_job(job)

if result["status"] == "failed":
    print(f"Job failed: {result['error']}")
    print(f"Retry count: {result['retry_count']}")
    if result["status"] == "reposted":
        print(f"Reposted to: {result['repost_id']}")

elif result["status"] == "reposted":
    print(f"Job will be retried")
```

---

## 07 - DATABASE SCHEMA REQUIREMENTS

These services expect the following tables in Supabase:

```sql
-- Models table (existing)
CREATE TABLE models (
    id UUID PRIMARY KEY,
    project_id UUID NOT NULL,
    user_id UUID NOT NULL,
    name TEXT NOT NULL,
    status TEXT DEFAULT 'pending',
    metrics JSONB,
    config JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

-- Training reports (new)
CREATE TABLE training_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id),
    user_id UUID NOT NULL,
    status TEXT DEFAULT 'pending',  -- pending, running, completed, failed
    metrics JSONB DEFAULT '{}',
    logs JSONB DEFAULT '[]',
    artifacts JSONB DEFAULT '[]',
    errors JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ
);

-- Model artifacts (new)
CREATE TABLE model_artifacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    model_id UUID NOT NULL REFERENCES models(id),
    artifact_type TEXT NOT NULL,  -- weights, metadata, metrics, config
    data JSONB,
    storage_path TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- Audit logs (existing)
CREATE TABLE audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    action TEXT NOT NULL,
    resource_type TEXT,
    resource_id UUID,
    detail JSONB,
    timestamp TIMESTAMPTZ DEFAULT NOW()
);

-- Notifications (existing)
CREATE TABLE notifications (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    title TEXT NOT NULL,
    message TEXT,
    type TEXT DEFAULT 'info',  -- info, success, warning, error
    read BOOLEAN DEFAULT false,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 08 - ENVIRONMENT CONFIGURATION

The services rely on these environment variables:

```bash
# Supabase
SUPABASE_URL=<your-supabase-url>
SUPABASE_KEY=<your-supabase-key>

# RabbitMQ (for production queue implementation)
RABBITMQ_URL=amqp://guest:guest@localhost/
RABBITMQ_INGESTION_QUEUE=model_ingestion_queue
RABBITMQ_CREATION_QUEUE=model_creation_queue
RABBITMQ_REPOST_QUEUE=model_repost_queue
```

---

## 09 - PRODUCTION DEPLOYMENT

### Scaling Recommendations

1. **Validation Worker**: Run 2-4 instances
   - CPU-light, I/O-bound
   - Horizontally scalable

2. **Model Creation Worker**: Run 1-2 instances per GPU
   - CPU/memory-heavy
   - May require GPU access

3. **RabbitMQ**: Run with clustering
   - Ensure high availability
   - Monitor queue depth

4. **Database**: Use connection pooling
   - Pgbouncer recommended
   - Monitor connection count

### Monitoring

Monitor these metrics:

- Queue depth in each stage
- Job processing latency per stage
- Error rate and failure types
- Model training time distribution
- Database query performance
- Worker utilization

---

## 10 - BEST PRACTICES

1. **Always validate before processing**
   - Use validation pipeline for all inputs
   - Catch errors early

2. **Log comprehensively**
   - Use report.add_log_entry() for tracking
   - Maintain audit trail with audit logs

3. **Handle failures gracefully**
   - Implement retry logic
   - Route to repost queue for inspection

4. **Notify users**
   - Create notifications on success/failure
   - Provide actionable error messages

5. **Monitor performance**
   - Track processing times
   - Alert on anomalies

6. **Test thoroughly**
   - Unit test each service
   - Integration test the pipeline
   - Load test queue processing

---

## 11 - DEVELOPMENT NOTES

### Adding a New Validation Rule

```python
class ModelValidationService:
    def _validate_custom_field(self, job_data, result):
        """Custom validation for specific field."""
        value = job_data.get("custom_field")
        if not is_valid_custom_value(value):
            result.is_valid = False
            result.add_error("custom_field", "Invalid custom field")
    
    def validate_job(self, job_data):
        # ... existing validation steps ...
        self._validate_custom_field(job_data, result)
        return result
```

### Extending Model Creation Logic

```python
class ModelCreationService:
    def _execute_training(self, job, report):
        # Add preprocessing step
        preprocessed_data = self._preprocess_data(job)
        
        # Add custom training logic
        training_result = self._train_model(preprocessed_data, job.config)
        
        # Add postprocessing step
        final_artifacts = self._postprocess_artifacts(training_result)
        
        return final_artifacts
```

---

## 12 - TROUBLESHOOTING

### Common Issues

**Issue**: Validation passes but model creation fails
- Check data loading in _execute_training
- Verify config format matches expectations
- Check computation resources (memory, disk)

**Issue**: Report not saved
- Verify training_reports table exists
- Check Supabase permissions
- Review error logs in database

**Issue**: Jobs queue up but don't process
- Check worker is running
- Verify queue connection
- Monitor queue consumer heartbeat

**Issue**: High latency in creation stage
- Profile _execute_training method
- Check resource utilization
- Consider scaling workers

---

For more details, see the ARCHITECTURE.md file.
