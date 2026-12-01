# Self-hosting with Docker Compose and Watchtower

This guide runs `personal-memory-server` from the published GitHub Container
Registry image (`ghcr.io/ricard0mat0s/personal-memory:latest`) using
[`compose.yaml`](../compose.yaml) and
[Watchtower](https://github.com/nicholas-fedor/watchtower) for automatic
updates.

## Prerequisites

- Docker Engine with the Compose plugin (`docker compose`)
- A host-level HTTPS reverse proxy, named Cloudflare Tunnel, or Tailscale
  Funnel forwarding a stable public HTTPS URL to `http://127.0.0.1:8000`
- An Auth0 tenant configured for Personal Memory (see
  [Connect ChatGPT and Codex](connect-memory-clients.md))

## 1. Configure `.env`

Copy `.env.example` to `.env` in the directory containing `compose.yaml` and
fill in your Auth0 values:

```bash
cp .env.example .env
```

```dotenv
AUTH0_ISSUER=https://YOUR_TENANT.us.auth0.com/
AUTH0_AUDIENCE=https://memory.example.com/mcp
MCP_RESOURCE_URL=https://memory.example.com/mcp
MCP_HOST=127.0.0.1
AUTH0_ALLOWED_SUBJECTS=auth0|YOUR_USER_ID
```

`compose.yaml` sets `MCP_HOST=0.0.0.0` in the `personal-memory` service's
`environment` block, overriding `.env.example`'s `127.0.0.1` inside the
container while publishing only `127.0.0.1:8000:8000` on the host.

By default, `compose.yaml` mounts `./workspace` to `/workspace`. To use a
different host directory, set `MEMORY_WORKSPACE_PATH` in your shell or `.env`:

```dotenv
MEMORY_WORKSPACE_PATH=/srv/personal-memory/workspace
```

## 2. Initialize the `/workspace` Git repository (UID `1000`)

The container runs as non-root `appuser` (UID `1000`, GID `1000`). The mounted
workspace must be a Git repository with a `memory/` directory and write
permissions for UID `1000` so `apply_update` can write Markdown pages and
create Git commits:

```bash
mkdir -p workspace/memory
git -C workspace init
git -C workspace config user.name "Personal Memory"
git -C workspace config user.email "personal-memory@localhost"
```

Add and commit at least one initial Memory Page under `workspace/memory/`
before calling `apply_update` on an existing page, then ensure UID `1000` owns
the directory:

```bash
sudo chown -R 1000:1000 workspace
```

The container image also configures a fallback system Git identity and
`safe.directory /workspace`, so Git operations succeed even when the host
repository is owned by UID `1000` without per-repo user settings.

## 3. Start the stack and expose HTTPS on the host

Start both services in the background:

```bash
docker compose up -d
```

Check container status and health:

```bash
docker compose ps
```

The `Dockerfile` includes a TCP port `8000` `HEALTHCHECK` using Python's
standard library `socket` module, so `docker compose ps` reports `healthy`
once the server is listening without tripping `TransportSecuritySettings` host
validation.

Because `compose.yaml` binds the container to `127.0.0.1:8000` only, terminate
TLS on the host with a reverse proxy, named Cloudflare Tunnel, or Tailscale
Funnel pointing to `http://127.0.0.1:8000`. See
[Connect ChatGPT and Codex](connect-memory-clients.md) for tunnel and client
setup details.

## 4. Watchtower automatic updates

`compose.yaml` bundles `nickfedor/watchtower:latest` configured with:

- `WATCHTOWER_LABEL_ENABLE=true` — only containers labeled
  `com.centurylinklabs.watchtower.enable=true` are updated (`personal-memory`
  is labeled; `watchtower` itself is not).
- `WATCHTOWER_CLEANUP=true` — removes superseded images after an update.
- `WATCHTOWER_POLL_INTERVAL=300` — checks GHCR for new `:latest` digests every
  5 minutes.

### Pending-proposal restart caveat

Update proposals created by `propose_create` and `propose_update` live in
memory for a short TTL. When Watchtower restarts `personal-memory` to apply an
image update, any unapplied in-memory proposals are cleared. Committed Memory
Pages in `/workspace` are unaffected; simply re-run the proposal after the
container restarts.

### Disabling or removing Watchtower

If you already run Watchtower on the host or prefer manual updates:

- Remove the `watchtower` service from `compose.yaml` (or start only the
  server with `docker compose up -d personal-memory`).
- If an external Watchtower instance monitors all containers by default, set
  `com.centurylinklabs.watchtower.enable=false` on `personal-memory` to opt
  out.

## 5. Manual rollback via `:sha-<shortsha>`

Every merge to `main` publishes both `:latest` and an immutable
`:sha-<shortsha>` tag (for example, `sha-1a2b3c4`) to
`ghcr.io/ricard0mat0s/personal-memory`.

To roll back to a specific commit:

1. Replace the `image:` tag for `personal-memory` in `compose.yaml`:

   ```yaml
   image: ghcr.io/ricard0mat0s/personal-memory:sha-<shortsha>
   ```

2. Change `com.centurylinklabs.watchtower.enable=true` to `false` (or stop the
   `watchtower` service) so Watchtower does not attempt to update the pinned
   container.
3. Recreate the container:

   ```bash
   docker compose up -d personal-memory
   ```

When ready to resume automatic updates, switch the image back to `:latest`,
re-enable the Watchtower label, and run `docker compose up -d`.
