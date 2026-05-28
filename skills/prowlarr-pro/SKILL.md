---
name: prowlarr-pro
description: Expert skill for administering and managing Prowlarr installations on bare-metal Linux. Triggers when the user asks about indexers, proxy settings, syncing with Radarr/Sonarr, or Prowlarr API usage. Use this for indexer automation and cross-app integration.
---

# prowlarr-pro

A specialized skill for managing Prowlarr, an indexer manager/proxy for the Servarr ecosystem.

## 1. Core Workflow

1. **Integration Focus:** Prowlarr often acts as the central hub for Radarr and Sonarr indexers.
2. **Consult References:**
   - Use `./references/linux-admin.md` for bare-metal service management.
   - Use `./references/api-common.md` for general API patterns.
3. **Execute:** Manage indexers and sync settings via the API (Port `9696`).

## 2. Prowlarr API Endpoints (v1)

Default Port: `9696`

- **Indexers:** `GET /api/v1/indexer` (List), `POST /api/v1/indexer` (Add)
- **Applications:** `GET /api/v1/applications` (List synced apps like Radarr/Sonarr)
- **Search:** `GET /api/v1/search?query={term}`
- **History:** `GET /api/v1/history`

### Adding a Newznab Indexer via cURL (Example)
```bash
curl -X POST -H "X-Api-Key: YOUR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "name": "MyIndexer",
       "enable": true,
       "implementation": "Newznab",
       "configContract": "NewznabSettings",
       "fields": [
         {"name": "baseUrl", "value": "https://api.myindexer.com"},
         {"name": "apiKey", "value": "indexer_api_key"}
       ]
     }' \
     http://localhost:9696/api/v1/indexer
```

## 3. Maintenance and Backups

### The 3-2-1 Backup Rule
Always remind the user to follow the 3-2-1 rule for their indexer database and config:
- **3 copies** of your data.
- **2 different media** types.
- **1 offsite** copy.

**Manual Backup Location:** `/var/lib/prowlarr/Backups/scheduled/`

## 4. Common Troubleshooting (Bare-Metal)

**Note:** This skill is focused on bare-metal Linux. **DO NOT** suggest Docker-specific solutions unless the user explicitly mentions Docker.

- **Check Logs First:** Read `/var/lib/prowlarr/logs/prowlarr.txt` directly.
- **Sync Failures:** Check **System > Tasks** for "Application Indexer Sync". Ensure API keys for Radarr/Sonarr are correct in Prowlarr settings.
- **Proxy Issues:** If using Flaresolverr, verify the connection in **Settings > Indexers**.

## 5. References
- [Servarr Linux Admin](./references/linux-admin.md)
- [Servarr API Common](./references/api-common.md)
