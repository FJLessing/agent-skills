# Servarr API Common Patterns

All Servarr applications (Radarr, Sonarr, Prowlarr) use a similar REST API structure.

## 1. Authentication

- **API Key:** Found in **Settings > General**.
- **Header:** Pass `X-Api-Key: <your_key>` in all requests.
- **Query Param:** Alternatively, use `?apikey=<your_key>`.

## 2. Common Endpoints

### System Status
`GET /api/v3/system/status`
Returns version information, AppData paths, and OS details.

### Health Checks
`GET /api/v3/health`
Returns any active health warnings (e.g., missing indexers, disk space issues).

### Command Execution
`POST /api/v3/command`
Used to trigger background tasks.
**Payload Example:**
```json
{
  "name": "RefreshMovie",
  "movieIds": [123]
}
```

## 3. API Management via CLI (cURL)

### Example: Get Status
```bash
curl -H "X-Api-Key: YOUR_API_KEY" http://localhost:7878/api/v3/system/status
```

### Example: Trigger Search
```bash
curl -X POST -H "X-Api-Key: YOUR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{"name": "MissingMoviesSearch"}' \
     http://localhost:7878/api/v3/command
```

## 4. Error Handling

- **401 Unauthorized:** Missing or invalid API Key.
- **400 Bad Request:** Validation failed (e.g., missing required fields in POST).
- **404 Not Found:** Endpoint or resource ID does not exist.
- **500 Internal Server Error:** Check application logs in AppData/logs.
