#!/usr/bin/env python3
"""Separate image-storage backup and recovery tool (local filesystem or Supabase Storage).

Supports:
  backup  --out <backup_dir> --manifest <manifest.csv>
  restore --archive <media_backup.tar.gz>

Produces a timestamped tar.gz archive containing all media binaries plus a
SHA-256 checksum manifest (`checksums.json`) and verifies every object on restore.
"""

import argparse
import csv
import hashlib
import json
import os
import pathlib
import sys
import tarfile
import tempfile
from datetime import datetime, timezone

import httpx

ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.storage import storage_backend_name  # noqa: E402


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _supabase_cfg() -> tuple[str, str, str]:
    url = os.getenv("SUPABASE_URL", "").rstrip("/")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    bucket = os.getenv("SUPABASE_STORAGE_BUCKET", "swapnest-media")
    if not url or not key:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for Supabase media backup/restore")
    return url, key, bucket


def _download_object(backend: str, local_dir: pathlib.Path, object_path: str) -> bytes:
    if backend == "supabase":
        url, key, bucket = _supabase_cfg()
        res = httpx.get(
            f"{url}/storage/v1/object/authenticated/{bucket}/{object_path}",
            headers={"Authorization": f"Bearer {key}", "apikey": key},
            timeout=30.0,
        )
        if res.status_code != 200:
            raise RuntimeError(f"Failed to download {object_path}: HTTP {res.status_code}")
        return res.content

    src = (local_dir / object_path).resolve()
    if not str(src).startswith(str(local_dir.resolve())) or not src.is_file():
        raise FileNotFoundError(f"Local media object missing: {object_path}")
    return src.read_bytes()


def _upload_object(backend: str, local_dir: pathlib.Path, object_path: str, data: bytes, mime_type: str) -> None:
    if backend == "supabase":
        url, key, bucket = _supabase_cfg()
        res = httpx.post(
            f"{url}/storage/v1/object/{bucket}/{object_path}",
            headers={
                "Authorization": f"Bearer {key}",
                "apikey": key,
                "Content-Type": mime_type or "application/octet-stream",
                "x-upsert": "true",
            },
            content=data,
            timeout=30.0,
        )
        if res.status_code not in (200, 201):
            raise RuntimeError(f"Failed to restore {object_path} to Supabase: HTTP {res.status_code}")
        return

    dest = (local_dir / object_path).resolve()
    if not str(dest).startswith(str(local_dir.resolve())):
        raise ValueError(f"Invalid object path: {object_path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def backup_media(out_dir: pathlib.Path, manifest_csv: pathlib.Path | None) -> pathlib.Path:
    backend = storage_backend_name()
    local_dir = pathlib.Path(os.getenv("LOCAL_STORAGE_DIR", "./.local_media")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    archive_path = out_dir / f"swapnest_media_{ts}.tar.gz"

    entries: list[dict] = []
    if manifest_csv and manifest_csv.is_file():
        with manifest_csv.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                entries.append(
                    {
                        "object_path": row["object_path"],
                        "mime_type": row.get("mime_type", "application/octet-stream"),
                    }
                )
    elif backend == "local" and local_dir.is_dir():
        for p in sorted(local_dir.rglob("*")):
            if p.is_file():
                rel = p.relative_to(local_dir).as_posix()
                entries.append({"object_path": rel, "mime_type": "application/octet-stream"})
    else:
        raise RuntimeError("Provide --manifest <media_manifest.csv> when backing up Supabase Storage")

    checksums: list[dict] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp)
        objects_root = tmp_path / "objects"
        objects_root.mkdir(parents=True, exist_ok=True)
        for item in entries:
            obj_path = item["object_path"]
            data = _download_object(backend, local_dir, obj_path)
            target = (objects_root / obj_path).resolve()
            if not str(target).startswith(str(objects_root.resolve())):
                raise ValueError(f"Unsafe object path in manifest: {obj_path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            checksums.append(
                {
                    "object_path": obj_path,
                    "mime_type": item["mime_type"],
                    "size_bytes": len(data),
                    "sha256": _sha256(data),
                }
            )

        meta = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "storage_backend": backend,
            "object_count": len(checksums),
            "objects": checksums,
        }
        (tmp_path / "checksums.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        with tarfile.open(archive_path, "w:gz") as tar:
            tar.add(tmp_path / "checksums.json", arcname="checksums.json")
            tar.add(objects_root, arcname="objects")

    print(f"MEDIA_BACKUP_OK archive={archive_path} objects={len(checksums)} backend={backend}")
    return archive_path


def restore_media(archive_path: pathlib.Path) -> int:
    backend = storage_backend_name()
    local_dir = pathlib.Path(os.getenv("LOCAL_STORAGE_DIR", "./.local_media")).resolve()
    if not archive_path.is_file():
        raise FileNotFoundError(f"Archive not found: {archive_path}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = pathlib.Path(tmp).resolve()
        with tarfile.open(archive_path, "r:gz") as tar:
            for member in tar.getmembers():
                if member.issym() or member.islnk() or not (member.isfile() or member.isdir()):
                    raise ValueError(f"Refusing non-regular tar entry: {member.name}")
                member_dest = (tmp_path / member.name).resolve()
                if member_dest != tmp_path and not str(member_dest).startswith(str(tmp_path) + os.sep):
                    raise ValueError(f"Unsafe path in archive: {member.name}")
                if member.isdir():
                    member_dest.mkdir(parents=True, exist_ok=True)
                elif member.isfile():
                    member_dest.parent.mkdir(parents=True, exist_ok=True)
                    extracted = tar.extractfile(member)
                    if extracted is None:
                        raise ValueError(f"Unable to read archive member: {member.name}")
                    member_dest.write_bytes(extracted.read())

        meta = json.loads((tmp_path / "checksums.json").read_text(encoding="utf-8"))
        restored = 0
        for item in meta["objects"]:
            obj_path = item["object_path"]
            src = (tmp_path / "objects" / obj_path).resolve()
            if not src.is_file():
                raise FileNotFoundError(f"Archive missing object: {obj_path}")
            data = src.read_bytes()
            if _sha256(data) != item["sha256"]:
                raise RuntimeError(f"SHA-256 checksum mismatch for {obj_path}")
            if len(data) != int(item["size_bytes"]):
                raise RuntimeError(f"Byte length mismatch for {obj_path}")
            _upload_object(backend, local_dir, obj_path, data, item.get("mime_type", "application/octet-stream"))
            restored += 1

    print(f"MEDIA_RESTORE_OK archive={archive_path} restored={restored} backend={backend}")
    return restored


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_bak = sub.add_parser("backup")
    p_bak.add_argument("--out", required=True)
    p_bak.add_argument("--manifest", default="")
    p_res = sub.add_parser("restore")
    p_res.add_argument("--archive", required=True)
    args = parser.parse_args()

    if args.cmd == "backup":
        manifest = pathlib.Path(args.manifest) if args.manifest else None
        backup_media(pathlib.Path(args.out), manifest)
    else:
        restore_media(pathlib.Path(args.archive))


if __name__ == "__main__":
    main()
