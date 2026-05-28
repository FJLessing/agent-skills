# Servarr Linux Administration (Bare-Metal)

This guide covers common administrative tasks for Servarr applications (Radarr, Sonarr, Prowlarr) running on bare-metal Linux.

## 1. The Shared User/Group Principle (CRITICAL)

To avoid permission issues between Radarr, Sonarr, Prowlarr, Plex, and your download clients, **all services should ideally run under the same user and group**, or at minimum, share a common group with write permissions.

- **Check current setup:** Before making changes, check who is running the service: `ps aux | grep -i <appname>`
- **Ask the user:** If you are unsure of the target user/group, **ASK the user** what they have configured.
- **Recommended setup:** Use a dedicated user like `media` for everything.
  - Create group: `sudo groupadd media`
  - Create user: `sudo useradd -r -s /usr/sbin/nologin -g media media`
  - Add your user: `sudo usermod -aG media <your-username>`

## 2. Directory Structure and Logs

Standard paths:
- **Binaries:** `/opt/<AppName>`
- **App Data:** `/var/lib/<AppName>`
- **Logs (Direct Access):** `/var/lib/<AppName>/logs/` (e.g., `sonarr.txt`, `radarr.txt`). **Always check these first** when the UI is down.

## 3. Systemd Service Management

### Template Service File (`/etc/systemd/system/<appname>.service`)
Ensure the `User` and `Group` match your shared setup.
```ini
[Unit]
Description=<AppName> Daemon
After=syslog.target network.target

[Service]
User=media
Group=media
Type=simple
ExecStart=/opt/<AppName>/<AppName> -nobrowser -data=/var/lib/<appname>
TimeoutStopSec=20
KillMode=process
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

## 4. Permissions Troubleshooting

Always use recursive flags and ensure the shared group has write access (`775`).

```bash
# Fix AppData
sudo chown -R media:media /var/lib/<appname>
sudo chmod -R 775 /var/lib/<appname>

# Fix Binaries
sudo chown -R media:media /opt/<AppName>
sudo chmod -R 775 /opt/<AppName>
```

## 5. Updates and Maintenance

### Manual Update Procedure
1. Stop service: `sudo systemctl stop <appname>`
2. Download latest release.
3. Extract to `/opt/<AppName>`.
4. Ensure permissions are correct.
5. Start service: `sudo systemctl start <appname>`

### Database Backups
Backups are stored in `/var/lib/<appname>/Backups/scheduled/`. To manually backup:
```bash
# Example for Sonarr
sudo cp /var/lib/sonarr/sonarr.db /path/to/backup/sonarr_$(date +%F).db
```
