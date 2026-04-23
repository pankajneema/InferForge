# InferForge Services Architecture

Complete backend services implementation based on InferForge HLD v1.0.

## Overview

InferForge implements a queue-driven model creation pipeline:

```
[UI Client] 
    ↓ (REST API)
[Validation Pipeline]
    ├─ PASS ──→ [Model Creation Queue]
    │              ↓
    │          [Training Execution]
    │          ├─ SUCCESS ──→ [Report Store] + [Artifacts]
    │          └─ FAILURE ──→ [Repost Queue]
    │
    └─ FAIL ──→ [Repost Queue]
               (for manual inspection & retry)
```

## Services

### 1. Model Creation Service (`model_creation.py`)

Handles the complete model creation lifecycle from validated job to completed training report.

**Key Classes:**
- `ModelCreationJob` - Represents a validated job from the queue
- `ModelArtifact` - Encapsulates model artifacts (weights, metadata, metrics)
- `ModelTrainingReport` - Tracks training execution and outcomes
- `ModelCreationService` - Main service orchestrating the workflow

**Workflow:**
1. `process_job(job_data)` receives validated job
2. `_execute_training()` runs model training pipeline
3. `_store_artifacts()` persists model weights and config
4. `_store_metrics()` saves performance metrics
5. `_save_report()` persists training report to database
6. Notifications and audit logs created

### 2. Model Validation Service (`model_validation.py`)

Validates incoming model creation requests before processing.

**Key Classes:**
- `ValidationError` - Represents a single validation failure
- `ValidationResult` - Aggregates validation errors and warnings
- `ModelValidationService` - Core validation logic
- `ModelValidationPipeline` - Orchestrates complete validation workflow

**Validation Pipeline:**
1. Required Fields Check
2. Data Type Validation
3. Data Normalization
4. Schema Validation
5. Data Integrity Check

**Routing:**
- ✓ VALID → Model Creation Queue
- ✗ FAILED → Repost Queue (dead-letter)

### 3. Job Queue Service (`model_creation_queue.py`)

Manages model creation job lifecycle and queue operations.

**Key Classes:**
- `JobMessage` - Represents a message in the job queue
- `JobStatus` - Enumeration: QUEUED, PROCESSING, COMPLETED, FAILED, REPOSTED
- `JobQueue` - Abstract base for queue operations
- `ModelCreationJobProcessor` - Executes model creation jobs
- `RabbitMQJobQueue` - Production implementation with RabbitMQ

**Status Transitions:**
```
QUEUED → PROCESSING → COMPLETED
                   ↓
                 FAILED → REPOSTED → PROCESSING (retry)
```

## Usage Examples

### Basic Model Creation

```python
from services import (
    get_model_validation_pipeline,
    get_model_creation_service,
)

# Validate job
pipeline = get_model_validation_pipeline()
validation = pipeline.process_job(job_data, user_id)

if validation["success"]:
    # Create model
    service = get_model_creation_service()
    result = service.process_job(validation["normalized_data"])
    print(f"Model created: {result['model_id']}")
```

### Using Job Queue

```python
from services import (
    ModelCreationJobProcessor,
    JobQueue,
    JobMessage,
)

processor = ModelCreationJobProcessor()
queue = JobQueue(processor)

job = JobMessage(
    id="job-uuid",
    user_id="user-uuid",
    project_id="project-uuid",
    model_id="model-uuid",
    config={...},
)

result = queue.consume_job(job)
```

## Database Requirements

The services expect these tables in Supabase:

```sql
-- Models (existing)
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
    status TEXT DEFAULT 'pending',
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
    artifact_type TEXT NOT NULL,
    data JSONB,
    storage_path TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

## Environment Variables

```bash
# Supabase
SUPABASE_URL=<your-supabase-url>
SUPABASE_KEY=<your-supabase-key>

# RabbitMQ (production)
RABBITMQ_URL=amqp://guest:guest@localhost/
RABBITMQ_CREATION_QUEUE=model_creation_queue
```

## Troubleshooting

**Validation fails but creation should succeed:**
- Check data loading in `_execute_training`
- Verify config format matches expectations

**Report not saved:**
- Verify `training_reports` table exists
- Check Supabase permissions

**Jobs queue but don't process:**
- Check worker is running
- Verify queue connection

See [USAGE_GUIDE.md](USAGE_GUIDE.md) for more details.
