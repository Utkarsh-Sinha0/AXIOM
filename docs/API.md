# AXIOM Urban V4.0 - API Documentation

## Overview

The AXIOM Urban API provides RESTful endpoints for traffic corridor analysis, optimization, and management. This document serves as a comprehensive reference for developers integrating with our platform.

## Base URL

- **Production**: `https://api.axiom-urban.com`
- **Development**: `http://localhost:8000`
- **API Version**: v1

All API endpoints are prefixed with `/api/v1/`.

## Authentication

### API Key Authentication

The API uses API key authentication for security. Include your API key in the `Authorization` header:

```http
Authorization: Bearer YOUR_API_KEY
```

### Getting an API Key

1. Sign up for an account at [AXIOM Urban Dashboard](https://dashboard.axiom-urban.com)
2. Navigate to API Settings
3. Generate a new API key
4. Copy the key and store it securely

## Rate Limiting

- **Standard**: 100 requests per minute
- **Premium**: 1000 requests per minute
- **Enterprise**: 5000 requests per minute

Rate limit headers are included in all responses:

```http
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
```

## Common Response Format

All API responses follow this structure:

```json
{
  "success": true,
  "data": {},
  "message": "Operation completed successfully",
  "timestamp": "2024-01-15T10:30:00Z",
  "request_id": "req_123456789"
}
```

## Error Handling

Errors are returned with appropriate HTTP status codes and detailed error information:

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Invalid coordinates provided",
    "details": {
      "latitude": ["Must be between -90 and 90"],
      "longitude": ["Must be between -180 and 180"]
    }
  },
  "timestamp": "2024-01-15T10:30:00Z",
  "request_id": "req_123456789"
}
```

## Error Codes

| Code | Description | HTTP Status |
|------|-------------|-------------|
| `VALIDATION_ERROR` | Request validation failed | 400 |
| `UNAUTHORIZED` | Invalid or missing API key | 401 |
| `FORBIDDEN` | Insufficient permissions | 403 |
| `NOT_FOUND` | Resource not found | 404 |
| `CONFLICT` | Resource conflict | 409 |
| `RATE_LIMIT_EXCEEDED` | Rate limit exceeded | 429 |
| `INTERNAL_ERROR` | Server error | 500 |
| `SERVICE_UNAVAILABLE` | Service temporarily unavailable | 503 |

---

## Endpoints

### Analysis Endpoints

#### Create Analysis Job

Create a new traffic corridor analysis job.

**Endpoint**: `POST /api/v1/analysis`

**Request Body**:
```json
{
  "lat": 40.7128,
  "lon": -74.0060,
  "radius_m": 500,
  "name": "Times Square Analysis",
  "description": "Traffic flow analysis for Times Square area",
  "proposed_improvement_link_id": 12345,
  "document_ids": ["550e8400-e29b-41d4-a716-446655440000"],
  "calibration_id": "550e8400-e29b-41d4-a716-446655440000"
}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "pending",
    "lat": 40.7128,
    "lon": -74.0060,
    "radius_m": 500,
    "created_at": "2024-01-15T10:30:00Z",
    "estimated_completion": "2024-01-15T10:35:00Z"
  }
}
```

**Request Parameters**:
- `lat` (float, required): Latitude of analysis center (-90 to 90)
- `lon` (float, required): Longitude of analysis center (-180 to 180)
- `radius_m` (integer, required): Analysis radius in meters (50 to 1500)
- `name` (string, optional): Human-readable name for the analysis
- `description` (string, optional): Detailed description of the analysis
- `proposed_improvement_link_id` (integer, optional): ID of proposed improvement link
- `document_ids` (array of strings, optional): List of document IDs to include
- `calibration_id` (string, optional): UUID of a completed video calibration run to apply SUMO tuning

#### Get Analysis Job Status

Retrieve the current status and results of an analysis job.

**Endpoint**: `GET /api/v1/analysis/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "completed",
    "progress_percent": 100,
    "lat": 40.7128,
    "lon": -74.0060,
    "radius_m": 2500,
    "created_at": "2024-01-15T10:30:00Z",
    "started_at": "2024-01-15T10:31:00Z",
    "completed_at": "2024-01-15T10:35:00Z",
    "results": {
      "baseline_metrics": {
        "total_delay": 45.2,
        "average_speed": 25.3,
        "congestion_index": 0.72
      },
      "optimization_suggestions": [
        {
          "type": "signal_timing",
          "description": "Adjust signal timing at 5th Ave & Broadway",
          "impact": "Reduces delay by 15%"
        }
      ],
      "braess_paradox_detected": false
    }
  }
}
```

#### List Analysis Jobs

Retrieve a paginated list of analysis jobs for the authenticated user.

**Endpoint**: `GET /api/v1/analysis`

**Query Parameters**:
- `status` (string, optional): Filter by status (pending, running, completed, failed)
- `limit` (integer, optional): Number of results per page (default: 20, max: 100)
- `offset` (integer, optional): Number of results to skip (default: 0)

**Response**:
```json
{
  "success": true,
  "data": {
    "jobs": [
      {
        "job_id": "550e8400-e29b-41d4-a716-446655440000",
        "status": "completed",
        "name": "Times Square Analysis",
        "created_at": "2024-01-15T10:30:00Z",
        "progress_percent": 100
      }
    ],
    "pagination": {
      "total": 1,
      "limit": 20,
      "offset": 0,
      "has_next": false,
      "has_prev": false
    }
  }
}
```

#### Cancel Analysis Job

Cancel a running or pending analysis job.

**Endpoint**: `DELETE /api/v1/analysis/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "cancelled",
    "cancelled_at": "2024-01-15T10:32:00Z"
  }
}
```

---

### Baseline Endpoints

#### Create Baseline Analysis

Create a baseline traffic analysis without optimization.

**Endpoint**: `POST /api/v1/baseline`

**Request Body**:
```json
{
  "lat": 40.7128,
  "lon": -74.0060,
  "radius_m": 2500,
  "document_ids": ["550e8400-e29b-41d4-a716-446655440000"]
}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "550e8400-e29b-41d4-a716-446655440001",
    "status": "pending",
    "type": "baseline",
    "created_at": "2024-01-15T10:30:00Z",
    "estimated_completion": "2024-01-15T10:33:00Z"
  }
}
```

---

### Optimization Endpoints

#### Run Optimization

Run traffic optimization analysis on a completed baseline.

**Endpoint**: `POST /api/v1/optimization/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the baseline job

**Request Body**:
```json
{
  "optimization_type": "signal_timing",
  "target_metrics": ["delay", "throughput", "congestion"],
  "constraints": {
    "budget_limit": 100000,
    "implementation_timeframe": "30_days"
  }
}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "optimization_id": "opt_123456789",
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "status": "running",
    "optimization_type": "signal_timing",
    "started_at": "2024-01-15T10:40:00Z",
    "estimated_completion": "2024-01-15T11:10:00Z"
  }
}
```

---

### Results Endpoints

#### Get Analysis Results

Retrieve detailed results for a completed analysis.

**Endpoint**: `GET /api/v1/results/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Response**:
```json
{
  "success": true,
  "data": {
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "analysis_type": "full",
    "baseline_metrics": {
      "total_delay": 45.2,
      "average_speed": 25.3,
      "congestion_index": 0.72,
      "throughput_vehicles_per_hour": 1200
    },
    "optimized_metrics": {
      "total_delay": 38.4,
      "average_speed": 28.7,
      "congestion_index": 0.58,
      "throughput_vehicles_per_hour": 1350
    },
    "improvements": {
      "delay_reduction": 15.0,
      "speed_increase": 13.4,
      "throughput_increase": 12.5
    },
    "recommendations": [
      {
        "type": "infrastructure",
        "description": "Add dedicated bus lane on Broadway",
        "estimated_cost": 2500000,
        "expected_impact": "High"
      }
    ],
    "geojson": {
      "type": "FeatureCollection",
      "features": [...]
    }
  }
}
```

#### Get Design Alternatives (State Recovery)

Retrieve design alternatives, comparisons, and trial plan metadata for refresh or state recovery.

**Endpoint**: `GET /api/v1/results/{job_id}/designs`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Response**:
```json
{
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "alternatives": [],
  "comparisons": [],
  "trial_plan": null
}
```

#### Export Results

Export analysis results in various formats.

**Endpoint**: `GET /api/v1/results/{job_id}/export`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Query Parameters**:
- `format` (string, optional): Export format (json, csv, geojson, pdf)
- `include_metadata` (boolean, optional): Include analysis metadata

**Response**: Returns file in the requested format with appropriate Content-Type header.

#### Download DXF Drawing

Export an engineering DXF drawing for a stored drawing key.

**Endpoint**: `GET /api/v1/results/{job_id}/dxf/{drawing_key}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job
- `drawing_key` (string, required): Drawing key from report metadata (examples: `J1_existing_osm`, `J1_ddi`)

**Response**:
- `200 OK`: DXF file (`Content-Type: application/dxf`)
- `404 Not Found`: drawing key not available for the job
- `409 Conflict`: prerequisite geometry not available to regenerate the DXF

---

### Documents Endpoints

#### Upload Document

Upload a traffic study document for analysis.

**Endpoint**: `POST /api/v1/documents`

**Request**: `multipart/form-data`
- `file` (file, required): Document file (PDF, DOC, DOCX, CSV)
- `title` (string, required): Document title
- `description` (string, optional): Document description
- `tags` (array of strings, optional): Document tags

**Response**:
```json
{
  "success": true,
  "data": {
    "document_id": "doc_123456789",
    "title": "Times Square Traffic Study 2024",
    "filename": "traffic_study.pdf",
    "size_bytes": 2048576,
    "content_type": "application/pdf",
    "uploaded_at": "2024-01-15T10:30:00Z",
    "processed": false
  }
}
```

#### Get Document

Retrieve document details and processing status.

**Endpoint**: `GET /api/v1/documents/{document_id}`

**Path Parameters**:
- `document_id` (string, required): UUID of the document

**Response**:
```json
{
  "success": true,
  "data": {
    "document_id": "doc_123456789",
    "title": "Times Square Traffic Study 2024",
    "description": "Comprehensive traffic flow analysis",
    "filename": "traffic_study.pdf",
    "size_bytes": 2048576,
    "content_type": "application/pdf",
    "uploaded_at": "2024-01-15T10:30:00Z",
    "processed": true,
    "processing_completed_at": "2024-01-15T10:35:00Z",
    "extracted_data": {
      "page_count": 45,
      "charts": 12,
      "tables": 8
    }
  }
}
```

---

### Calibration Endpoints

Async video calibration pipeline (upload video, compute observed flow, optionally fit SUMO vtype params).

#### Upload Calibration Video

**Endpoint**: `POST /api/v1/calibration/upload`

**Request**: `multipart/form-data`
- `video` (file, required): Video file (mp4/mov/avi)
- `sample_seconds` (integer, optional): Seconds to sample for counting (default 60)
- `max_fps` (integer, optional): Downsample cap (default 10)
- `lat` (float, optional): Latitude for optional SUMO fitting
- `lon` (float, optional): Longitude for optional SUMO fitting
- `radius_m` (integer, optional): Radius for optional SUMO fitting

**Response**:
```json
{
  "calibration_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "pending"
}
```

#### Get Calibration Status

**Endpoint**: `GET /api/v1/calibration/{calibration_id}`

**Path Parameters**:
- `calibration_id` (string, required): UUID of the calibration run

**Response**:
```json
{
  "calibration_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "completed",
  "observed_flow_vph": 1450.0,
  "error_message": null
}
```

---

### Reports Endpoints

#### Generate Report

Generate a comprehensive analysis report.

**Endpoint**: `POST /api/v1/reports/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Request Body**:
```json
{
  "format": "pdf",
  "include_sections": [
    "executive_summary",
    "methodology",
    "results",
    "recommendations",
    "appendices"
  ],
  "template": "executive"
}
```

**Response**:
```json
{
  "success": true,
  "data": {
    "report_id": "report_123456789",
    "job_id": "550e8400-e29b-41d4-a716-446655440000",
    "format": "pdf",
    "status": "generating",
    "created_at": "2024-01-15T10:45:00Z",
    "estimated_completion": "2024-01-15T10:50:00Z"
  }
}
```

#### Download Report

Download a generated report.

**Endpoint**: `GET /api/v1/reports/{report_id}/download`

**Path Parameters**:
- `report_id` (string, required): UUID of the report

**Response**: Returns the report file with appropriate Content-Type header.

---

### Agent Thoughts Endpoints

#### Get Agent Thoughts

Retrieve the reasoning process and insights from the AI agent.

**Endpoint**: `GET /api/v1/thoughts/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Response**:
```json
{
  "success": true,
  "data": {
    "thoughts": [
      {
        "id": "thought_123456789",
        "timestamp": "2024-01-15T10:32:15Z",
        "type": "analysis",
        "content": "Initial traffic flow analysis shows high congestion on Broadway during peak hours",
        "confidence": 0.85,
        "data_sources": ["traffic_sensors", "historical_patterns"]
      },
      {
        "id": "thought_123456790",
        "timestamp": "2024-2024-01-15T10:33:45Z",
        "type": "optimization",
        "content": "Signal retiming at 5th Ave could reduce delays by 15%",
        "confidence": 0.92,
        "supporting_data": {
          "simulation_results": "sim_abc123"
        }
      }
    ]
  }
}
```

---

### WebSocket Endpoints

#### Real-time Updates

Connect to receive real-time updates about analysis progress.

**Endpoint**: `WS /api/v1/ws/{job_id}`

**Path Parameters**:
- `job_id` (string, required): UUID of the analysis job

**Message Format**:
```json
{
  "type": "progress_update",
  "job_id": "550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2024-01-15T10:32:00Z",
  "data": {
    "progress_percent": 45,
    "current_step": "Analyzing traffic patterns",
    "estimated_remaining": "3 minutes"
  }
}
```

**Message Types**:
- `progress_update`: Job progress updates
- `status_change`: Status changes (pending → running → completed)
- `error`: Error notifications
- `result_available`: Results ready for download

---

## SDKs and Libraries

### Python SDK

```bash
pip install axiom-urban-python
```

```python
from axiom_urban import AXIOMUrban

# Initialize client
client = AXIOMUrban(api_key="your_api_key")

# Create analysis
job = client.create_analysis(
    lat=40.7128,
    lon=-74.0060,
    radius_m=2500,
    name="NYC Analysis"
)

# Get results
results = client.get_results(job.job_id)
```

### JavaScript SDK

```bash
npm install axiom-urban-js
```

```javascript
import { AXIOMUrban } from 'axiom-urban-js';

const client = new AXIOMUrban({ apiKey: 'your_api_key' });

// Create analysis
const job = await client.createAnalysis({
  lat: 40.7128,
  lon: -74.0060,
  radiusM: 2500,
  name: 'NYC Analysis'
});

// Get results
const results = await client.getResults(job.jobId);
```

### cURL Examples

```bash
# Create analysis
curl -X POST https://api.axiom-urban.com/api/v1/analysis \
  -H "Authorization: Bearer YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "lat": 40.7128,
    "lon": -74.0060,
    "radius_m": 2500,
    "name": "Times Square Analysis"
  }'

# Get job status
curl -X GET https://api.axiom-urban.com/api/v1/analysis/550e8400-e29b-41d4-a716-446655440000 \
  -H "Authorization: Bearer YOUR_API_KEY"

# Get results
curl -X GET https://api.axiom-urban.com/api/v1/results/550e8400-e29b-41d4-716-446655440000 \
  -H "Authorization: Bearer YOUR_API_KEY"
```

---

## Testing

### Sandbox Environment

For testing purposes, use our sandbox environment:

- **Base URL**: `https://sandbox-api.axiom-urban.com`
- **API Key**: `test_key_123456789`
- **Rate Limit**: 1000 requests per hour

### Test Data

We provide sample test data for common NYC locations:

```json
{
  "times_square": {
    "lat": 40.7580,
    "lon": -73.9855,
    "radius_m": 500
  },
  "central_park": {
    "lat": 40.7829,
    "lon": -73.9652,
    "radius_m": 1000
  },
  "wall_street": {
    "lat": 40.7074,
    "lon": -74.0113,
    "radius_m": 300
  }
}
```

---

## Support

### Documentation Updates

This API documentation is continuously updated. Check the [API Changelog](https://docs.axiom-urban.com/api/changelog) for the latest updates.

### Contact Support

- **Email**: api-support@axiom-urban.com
- **Documentation**: [docs.axiom-urban.com](https://docs.axiom-urban.com)
- **Status Page**: [status.axiom-urban.com](https://status.axiom-urban.com)

### Community

Join our developer community:
- **GitHub**: [github.com/axiom-urban](https://github.com/axiom-urban)
- **Discord**: [discord.gg/axiom-urban](https://discord.gg/axiom-urban)
- **Stack Overflow**: Questions tagged with `axiom-urban`

---

## Version History

### v4.0.0 (Current)
- Added comprehensive analysis endpoints
- Enhanced error handling and validation
- Improved real-time WebSocket support
- Added batch processing capabilities

### v2.0.0
- Initial API release
- Basic analysis endpoints
- Simple authentication system

---

*Last updated: February 9, 2026*
