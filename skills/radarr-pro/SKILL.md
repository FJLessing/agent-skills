---
name: radarr-pro
description: Expert skill for administering and managing Radarr installations on bare-metal Linux. Triggers when the user asks about installing, configuring, troubleshooting, or interacting with Radarr via CLI or API. Use this for movie management, quality profiles, permission fixes, and API automation.
---

# radarr-pro

A specialized skill for managing Radarr, the movie collection manager for Usenet and BitTorrent users.

## 1. Core Workflow

1. **Understand Request:** Identify if the user wants to perform a Linux system task (e.g., service management) or an application task (e.g., adding a movie via API).
2. **Context Check:** Verify paths (default `/opt/Radarr` and `/var/lib/radarr`) and user permissions.
3. **Execute/Plan:**
   - For **System Tasks**: Refer to `./references/linux-admin.md`.
   - For **API Tasks**: Refer to `./references/api-common.md` and use the Radarr-specific endpoints below.

## 2. Radarr API Endpoints (v3)

Default Port: `7878`

- **Movies:** `GET /api/v3/movie` (List), `POST /api/v3/movie` (Add), `PUT /api/v3/movie` (Update)
- **Quality Profiles:** `GET /api/v3/qualityprofile`
- **Root Folders:** `GET /api/v3/rootfolder`
- **Manual Import:** `POST /api/v3/manualimport`
- **Calendar:** `GET /api/v3/calendar`

### Adding a Movie via cURL (Example)
```bash
curl -X POST -H "X-Api-Key: YOUR_API_KEY" \
     -H "Content-Type: application/json" \
     -d '{
       "title": "Inception",
       "qualityProfileId": 1,
       "titleSlug": "inception-136497",
       "tmdbId": 27205,
       "rootFolderPath": "/data/movies/",
       "monitored": true,
       "addOptions": { "searchForMovie": true }
     }' \
     http://localhost:7878/api/v3/movie
```

## 3. Maintenance and Backups

### The 3-2-1 Backup Rule
Always remind the user to follow the 3-2-1 rule for their media database and config:
- **3 copies** of your data (Original + 2 backups).
- **2 different media** types (e.g., local disk + cloud/NAS).
- **1 offsite** copy (to protect against physical disasters).

**Manual Backup Location:** `/var/lib/radarr/Backups/scheduled/`

## 4. Common Troubleshooting (Bare-Metal)

**Note:** This skill is focused on bare-metal Linux. **DO NOT** suggest Docker-specific solutions (like PUID/PGID) unless the user explicitly mentions Docker.

- **Check Logs First:** Read `/var/lib/radarr/logs/radarr.txt` directly.
- **Service won't start:** Check `systemctl status radarr` and `journalctl -u radarr`.
- **Permission Denied:** Use the shared user/group logic from `./references/linux-admin.md`.

## 5. References
- [Servarr Linux Admin](./references/linux-admin.md)
- [Servarr API Common](./references/api-common.md)
