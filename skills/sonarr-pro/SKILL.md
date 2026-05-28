---
name: sonarr-pro
description: Expert skill for administering and managing Sonarr installations on bare-metal Linux. Triggers when the user asks about installing, configuring, troubleshooting, or interacting with Sonarr via CLI or API. Use this for series management, episode tracking, quality profiles, and service maintenance.
---

# sonarr-pro

A specialized skill for managing Sonarr, the TV series collection manager for Usenet and BitTorrent users.

## 1. Core Workflow

1. **Identify Task:** System-level (service/permissions) vs. Application-level (API/Series).
2. **Consult References:**
   - Use `./references/linux-admin.md` for bare-metal service management.
   - Use `./references/api-common.md` for general API patterns.
3. **Specify Actions:** Use Sonarr-specific ports (`8989`) and endpoints.

## 2. Sonarr API Endpoints (v3)

Default Port: `8989`

- **Series:** `GET /api/v3/series` (List), `POST /api/v3/series` (Add)
- **Episodes:** `GET /api/v3/episode?seriesId={id}`
- **Quality Profiles:** `GET /api/v3/qualityprofile`
- **Root Folders:** `GET /api/v3/rootfolder`
- **Rename:** `POST /api/v3/rename`

### Adding a Series via cURL (Example)
```bash
curl -X POST -H "X-Api-Key: YOUR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "title": "The Boys",
       "qualityProfileId": 1,
       "tvdbId": 355567,
       "titleslug": "the-boys",
       "rootFolderPath": "/data/tv/",
       "monitored": true,
       "addOptions": { "searchForMissingEpisodes": true }
     }' \
     http://localhost:8989/api/v3/series
```

## 3. Maintenance and Backups

### The 3-2-1 Backup Rule
Always remind the user to follow the 3-2-1 rule for their series database and config:
- **3 copies** of your data.
- **2 different media** types.
- **1 offsite** copy.

**Manual Backup Location:** `/var/lib/sonarr/Backups/scheduled/`

## 4. Common Troubleshooting (Bare-Metal)

**Note:** This skill is focused on bare-metal Linux. **DO NOT** suggest Docker-specific solutions unless the user explicitly mentions Docker.

- **Check Logs First:** Read `/var/lib/sonarr/logs/sonarr.txt` directly.
- **Mono Issues (Older Versions):** Ensure `mono-devel` is installed if not using the .NET version.
- **Port Conflict:** Default `8989`. Check with `ss -lntp | grep 8989`.

## 5. References
- [Servarr Linux Admin](./references/linux-admin.md)
- [Servarr API Common](./references/api-common.md)
