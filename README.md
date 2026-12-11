# Leave Request API (Assessment BE-020)

A small standalone backend prototype that allows employees to request leave and prevents overlapping approved leave periods.

## Tools and Technologies

- Python 3.10+
- FastAPI
- SQLite (`sqlite3`)
- Pydantic
- Pytest
- Git

## How It Works

1. `POST /leaves` creates a leave request with status `pending`.
2. `POST /leaves/{id}/approve` approves a request only if it does not overlap with an already approved leave of the same employee.
3. If an overlap exists, the API returns `409 OVERLAP`.

**Overlap rule:** Leave dates are inclusive.

`new_start <= existing_end AND new_end >= existing_start`

## Key Features

- Request and response schemas using Pydantic.
- Input validation for employee ID and leave dates.
- Prevents overlapping approved leave periods for the same employee.
- Consistent JSON error responses.
- SQLite database persistence.
- Database path configurable through an environment variable.
- API key authentication using an environment variable.
- Repeated approval requests are handled safely.
- Database transaction locking during approval.
- 20 automated tests covering success, invalid input, boundary conditions, authentication, and API endpoints.

## Project Setup

### 1. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

For Mac/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 2. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

Copy `.env.example` to `.env`.

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Mac/Linux:

```bash
cp .env.example .env
```

Edit `.env` and configure:

```env
API_KEY=test-key
DATABASE_PATH=leaves.db
```

Use your own private API key for deployment. Never commit the actual `.env` file to GitHub.

### 4. Start the application

```bash
uvicorn app.main:app --reload
```

Interactive API documentation:

http://127.0.0.1:8000/docs

### 5. Run automated tests

```bash
python -m pytest
```

## API Endpoints

| Method | Path | Purpose | Success |
|---|---|---|---|
| POST | `/leaves` | Create a leave request | 201 |
| GET | `/leaves` | List all leave requests | 200 |
| GET | `/leaves?employee_id=ravi` | Filter by employee ID | 200 |
| GET | `/leaves/{id}` | Get a specific leave request | 200 |
| POST | `/leaves/{id}/approve` | Approve a leave request | 200 |

All endpoints require the `X-API-Key` header.

## Request Body Example

```json
{
  "employee_id": "test_employee",
  "start_date": "2026-12-20",
  "end_date": "2026-12-22",
  "reason": "Personal work"
}
```

## Error Handling

Errors follow a consistent JSON structure:

```json
{
  "error": {
    "code": "OVERLAP",
    "message": "Leave overlaps with an already approved leave"
  }
}
```

| Error Code | HTTP Status | Description |
|---|---:|---|
| VALIDATION_ERROR | 422 | Invalid request data |
| UNAUTHORIZED | 401 | Missing or invalid API key |
| NOT_FOUND | 404 | Leave request not found |
| OVERLAP | 409 | Overlapping approved leave |
| SERVER_MISCONFIGURED | 500 | API key is not configured |
| HTTP_ERROR | Varies | HTTP-related error |
| INTERNAL_SERVER_ERROR | 500 | Unexpected server error |

## Database

The application uses SQLite to store leave requests.

The database stores:

- Leave ID
- Employee ID
- Start date
- End date
- Reason
- Approval status

The database file path is configured using `DATABASE_PATH`.

## Security and Configuration

- API keys are read from environment variables.
- `.env` contains local configuration and must not be committed.
- `.env.example` provides placeholder configuration.
- `.gitignore` excludes environment files, database files, cache folders, and virtual environments.

## Testing

Automated tests cover:

- Creating and approving leave requests.
- Overlapping leave requests.
- Boundary date conditions.
- Single-day leave requests.
- Different employees requesting the same dates.
- Invalid dates and employee IDs.
- Missing API keys.
- Repeated approval requests.
- Listing and filtering leave requests.
- Retrieving individual leave requests.
