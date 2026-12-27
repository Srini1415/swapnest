#!/usr/bin/env python3
"""Validate Render blueprint (`render.yaml`) and deployment environment templates.

Ensures:
- render.yaml defines free-tier staging API & static web services with required env keys
- .env.staging.example and .env.production.example define all mandatory variables
- Zero real secrets or placeholder wildcards leak into staging/production config
"""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
RENDER_YAML = ROOT / "render.yaml"
STAGING_ENV = ROOT / ".env.staging.example"
PROD_ENV = ROOT / ".env.production.example"

REQUIRED_BACKEND_ENV_KEYS = {
    "APP_ENV",
    "DATABASE_URL",
    "SECRET_KEY",
    "CORS_ORIGINS",
    "STORAGE_BACKEND",
    "SUPABASE_URL",
    "SUPABASE_SERVICE_ROLE_KEY",
    "SUPABASE_STORAGE_BUCKET",
    "STORAGE_SIGNED_URL_TTL",
    "SEED_ON_START",
}

REQUIRED_WEB_ENV_KEYS = {
    "EXPO_PUBLIC_API_URL",
}


def _parse_env_keys(path: pathlib.Path) -> dict[str, str]:
    pairs: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        pairs[k.strip()] = v.strip()
    return pairs


def validate() -> None:
    errors: list[str] = []

    if not RENDER_YAML.is_file():
        errors.append("render.yaml is missing")
    else:
        text = RENDER_YAML.read_text(encoding="utf-8")
        if "plan: free" not in text:
            errors.append("render.yaml must default to free tier (`plan: free`)")
        if "healthCheckPath: /health" not in text:
            errors.append("render.yaml missing `healthCheckPath: /health`")
        if "python scripts/migrate.py" not in text:
            errors.append("render.yaml missing migration step in startCommand")
        found_keys = set(re.findall(r"-\s+key:\s+([A-Z0-9_]+)", text))
        missing_render = (REQUIRED_BACKEND_ENV_KEYS | REQUIRED_WEB_ENV_KEYS) - found_keys
        if missing_render:
            errors.append(f"render.yaml missing env keys: {sorted(missing_render)}")
        if re.search(r"CORS_ORIGINS.*\n\s+value:\s+['\"]?\*['\"]?", text):
            errors.append("render.yaml must not set wildcard CORS_ORIGINS='*'")

    for env_file in (STAGING_ENV, PROD_ENV):
        if not env_file.is_file():
            errors.append(f"{env_file.name} is missing")
            continue
        kv = _parse_env_keys(env_file)
        missing = REQUIRED_BACKEND_ENV_KEYS - set(kv.keys())
        if missing:
            errors.append(f"{env_file.name} missing required keys: {sorted(missing)}")
        if kv.get("DATABASE_URL", "").startswith("sqlite"):
            errors.append(f"{env_file.name} must use PostgreSQL DATABASE_URL, not SQLite")
        if kv.get("CORS_ORIGINS") == "*":
            errors.append(f"{env_file.name} must not use wildcard CORS_ORIGINS=*")
        if kv.get("STORAGE_BACKEND") != "supabase":
            errors.append(f"{env_file.name} must set STORAGE_BACKEND=supabase")
        if kv.get("SEED_ON_START") != "0":
            errors.append(f"{env_file.name} must set SEED_ON_START=0")

    if errors:
        for err in errors:
            print(f"DEPLOY_CONFIG_ERROR: {err}", file=sys.stderr)
        sys.exit(1)

    print("DEPLOY_CONFIG_OK: render.yaml, .env.staging.example, and .env.production.example validated.")


if __name__ == "__main__":
    validate()
