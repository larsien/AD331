# Deploy on an authorized AWS EC2 instance

The local Compose stack is the verified deployment. This runbook assumes access to an existing authorized Ubuntu 24.04 VM with 2–4 vCPUs, 8 GiB RAM and at least 30 GiB of encrypted EBS storage. CPU embeddings need no GPU. Budget separately for the VM and any remote model provider. Point a DNS name you control to the VM.

## Firewall and installation

Allow inbound TCP 80/443 to the Caddy reverse proxy. Restrict SSH to the administrator's IP or use Systems Manager. Keep 6379, 8080, 6006 and 4317 closed in the security group. Keep HTTPS egress for the image registry, model snapshot and configured provider. [AWS EC2 security group examples](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html)

On a fresh Ubuntu VM, install Docker and Compose with Docker's APT repository:

```sh
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
. /etc/os-release
printf 'deb [arch=%s signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu %s stable\n' \
  "$(dpkg --print-architecture)" "$VERSION_CODENAME" | sudo tee /etc/apt/sources.list.d/docker.list
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin caddy
sudo systemctl enable --now docker
```

Use Caddy 2.8 or newer with the `basic_auth` syntax below. Install the current Caddy package from its official repository if the distro package is older. [Docker Ubuntu installation](https://docs.docker.com/engine/install/ubuntu/) · [Caddy installation](https://caddyserver.com/docs/install) · [Caddy basic authentication](https://caddyserver.com/docs/caddyfile/directives/basic_auth)

## Configure and launch

```sh
git clone --branch larsien/LLMOps https://github.com/larsien/AD331.git
cd AD331/production-llmops-engine
umask 077
cp .env.example .env
chmod 600 .env
${EDITOR:-nano} .env
sudo docker compose config --quiet
sudo docker compose up --build -d --wait
sudo docker compose ps
curl -fsS http://127.0.0.1:8080/health
curl -fsS http://127.0.0.1:8080/ready
```

Set `PROVIDER_MODE=live`, a restricted provider key, base URL, model and any verified prices in `.env`. Leave prices unset if unknown. Set `PHOENIX_PUBLIC_URL=http://localhost:6006` for the SSH tunnel described below. The file is gitignored and outside the image build context. Rotate keys through the provider and recreate the API after updating the file. Docker administrators have access to container configuration, including environment variables. Preserve a stable Compose project name so releases continue to use the same Redis and Phoenix volumes.

## TLS and authentication

Run `sudo caddy hash-password` interactively. Replace the hostname, username and hash in `/etc/caddy/Caddyfile`:

```caddyfile
engine.example.com {
    basic_auth {
        reviewer REPLACE_WITH_CADDY_PASSWORD_HASH
    }
    request_body {
        max_size 16KB
    }
    reverse_proxy 127.0.0.1:8080 {
        header_up -Authorization
    }
}
```

```sh
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl enable --now caddy
sudo systemctl reload caddy
curl -i https://engine.example.com/health
curl -fsS -u reviewer https://engine.example.com/ready
```

The first external probe must return HTTP 401. The second prompts for the password and should return readiness over TLS. Share demo credentials privately. Protect provider spend with provider limits, and put SSO and rate limiting at the edge if opening access beyond the assignment reviewers. Keep Phoenix loopback-only and use an SSH tunnel from the reviewer workstation:

```sh
ssh -N -L 6006:127.0.0.1:6006 ubuntu@engine.example.com
```

Users of that tunnel can open the direct trace links. Compose publishes no Redis port, and Redis joins only the internal data network.

## Persistence and rollback

Redis uses AOF on the `redis-data` volume. Phoenix stores its SQLite data in `phoenix-data`. Place the Docker data directory on encrypted persistent disk and snapshot it after quiescing services or use application-consistent backups. Preserve the volumes during rollback.

```sh
git fetch origin
git switch --detach KNOWN_GOOD_COMMIT
sudo docker compose up -d --build --wait
curl -fsS http://127.0.0.1:8080/ready
```

Use the release's compatible volume backup if a future Redis/Phoenix upgrade modifies its storage format. Cache entries expire automatically. Update prompt and knowledge-base versions when their contents change so clients avoid stale responses.
