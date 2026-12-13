# Production deployment

This deployment runs the website on an always-on Linux VPS. It does not depend on your Windows computer being on. Docker Compose runs PostgreSQL, the API, the frontend, scheduled database backups, and Caddy for HTTPS.

## Before you start

- A Linux VPS with Docker Engine and the Docker Compose plugin installed.
- A domain name with an `A` record pointing to the VPS public IP. Allow inbound TCP ports 80 and 443 in the VPS firewall.
- A strong URL-safe PostgreSQL password. Use a random hexadecimal value so it can safely appear in the database URL, for example `openssl rand -hex 32`.
- Keep `.env` private. It contains the JWT signing key and database password.

## Deploy

1. Copy the project to the VPS. Do not upload `.env`, database dumps, or personal backups from your development computer.
2. Create the server environment file:

   ```sh
   cp .env.example .env
   openssl rand -hex 32
   openssl rand -hex 32
   chmod 600 .env
   ```

   Edit `.env`: use the first random value as `SECRET_KEY`, the second as `POSTGRES_PASSWORD`, set `DOMAIN` to your real hostname, keep `APP_ENV=production` and `DEBUG=false`, and leave `ALLOW_REGISTRATION=false`. Use a new, empty PostgreSQL volume for a new hosted deployment.

3. Start the production stack:

   ```sh
   docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build -d
   ```

   The backend runs Alembic migrations before starting. Caddy obtains and renews the HTTPS certificate after DNS points at the VPS and port 80 is reachable.

4. Open `https://<your-domain>` and create your first account. With registration disabled, the API permits registration only while the database has no users. After the first account exists, further registration is blocked. Login and registration requests are also rate-limited at the frontend proxy.

5. Verify service status and recent backup files:

   ```sh
   docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
   docker compose -f docker-compose.yml -f docker-compose.prod.yml logs --tail=100 backend caddy backup
   ls -lh backups
   ```

## Updating the website

Copy the new application files to the VPS, preserve its `.env` and database volume, then run the same `docker compose ... up --build -d` command. Back up the database before deploying application changes.

## Data protection and limits

- PostgreSQL data persists in the `postgres_data` Docker volume. Scheduled SQL dumps are stored in `./backups` and old dumps are removed after the configured retention period.
- Those dumps are on the same VPS as the database. Configure an encrypted off-site backup and periodically test restoring it before relying on this for financial records.
- Keep VPS security updates enabled and restrict SSH access. Only Caddy publishes public ports; the database, backend, and frontend host ports bind to loopback.
- API documentation is disabled in production. The application still uses its own email/password login; use a unique password and HTTPS.
- A VPS and domain have ongoing costs. The site remains available while that server is running and the domain stays active; it is not a managed hosted service.
