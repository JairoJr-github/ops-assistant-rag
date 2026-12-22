# Disk almost full runbook

Alert: `HostDiskAlmostFull` (above 85%).

## Find what is using the space

1. `df -h` to confirm the mount point.
2. `sudo du -xh / --max-depth=2 | sort -h | tail -20` to find the biggest folders.
3. The usual suspects, in order: Docker images and build cache, application logs in `/var/log/app`, old database dumps in `/backup/tmp`.

## Free space safely

- Docker: `docker system prune -f` removes stopped containers and dangling images. Do NOT add `--volumes` on database hosts.
- Logs: `sudo journalctl --vacuum-time=7d` and `sudo find /var/log/app -name "*.gz" -mtime +14 -delete`.
- Dumps: only delete files in `/backup/tmp` older than 3 days and only after checking that the nightly upload to object storage succeeded.

## Prevent it

Set log rotation to 14 days and alert at 75% as a warning.
