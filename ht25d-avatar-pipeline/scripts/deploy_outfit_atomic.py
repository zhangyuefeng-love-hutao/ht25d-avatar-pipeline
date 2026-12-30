"""Atomically replace a production digital_human_outfits HT25D package and verify SHA256.

Usage:
  python .agents/skills/ht25d-avatar-pipeline/scripts/deploy_outfit_atomic.py \
      --outfit-id 1 \
      --zip output/hutao-swimsuit-25d/hutao-luxury-bikini-25d.zip \
      --build-dir output/hutao-swimsuit-25d/ht25d_build \
      --expect-version 8
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO_ROOT / "tools/deploy"))
import memory_account_v5_remote as rem  # noqa: E402


def compute_local_hashes(build_dir: Path, files: tuple[str, ...]) -> dict[str, str]:
    hashes: dict[str, str] = {}
    for rel in files:
        p = build_dir / rel
        if p.is_file():
            hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return hashes


def main() -> None:
    parser = argparse.ArgumentParser(description="Atomically replace a live HT25D outfit package on production")
    parser.add_argument("--outfit-id", type=int, required=True, help="Row id in digital_human_outfits")
    parser.add_argument("--zip", required=True, help="Path to new HT25D .zip package")
    parser.add_argument("--build-dir", required=True, help="Local unpacked HT25D build directory for SHA256 check")
    parser.add_argument("--expect-version", type=int, default=None, help="Expected manifest.version integer")
    parser.add_argument("--container", default="backend-container", help="Backend Docker container name")
    parser.add_argument("--health-url", default="https://your-domain.example/api/health", help="Public health endpoint")
    args = parser.parse_args()

    local_zip = Path(args.zip)
    build_dir = Path(args.build_dir)
    assert local_zip.is_file(), f"Missing zip: {local_zip}"
    assert (build_dir / "avatar25d.json").is_file(), f"Missing build manifest in {build_dir}"

    verify_files = ("layers/arm_l.png", "layers/arm_r.png", "layers/character.png", "avatar25d.json")
    local_hashes = compute_local_hashes(build_dir, verify_files)
    print("Local hashes:", local_hashes)

    py_inside = f"""
import hashlib, json, shutil, sqlite3, tempfile
from pathlib import Path
from app.services.model_archive import extract_model
from app.services.model_motion_manifest import build_motion_manifest

outfit_id = {args.outfit_id}
zip_path = Path("/tmp/ht25d_swap.zip")
outfits_root = Path("/app/uploads/digital-human-outfits")
conn = sqlite3.connect("/app/data/app.db")
row = conn.execute("SELECT model_url FROM digital_human_outfits WHERE id = ?", (outfit_id,)).fetchone()
assert row and row[0], f"Outfit {{outfit_id}} not found"
model_url = str(row[0]).strip()
prefix = "/uploads/digital-human-outfits/"
assert model_url.startswith(prefix), f"Unexpected model_url: {{model_url}}"
folder_name = model_url[len(prefix):].split("/", 1)[0]
target_dir = outfits_root / folder_name

tmp_dir = Path(tempfile.mkdtemp(prefix="ht25d_swap_", dir=str(outfits_root)))
try:
    entry = extract_model(zip_path, tmp_dir)
    manifest_json = json.loads(entry.read_text(encoding="utf-8"))
    motion_manifest = build_motion_manifest(entry, tmp_dir)
    rel_entry = entry.relative_to(tmp_dir).as_posix()
    backup_dir = outfits_root / f"_prev_{{folder_name}}"
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    if target_dir.exists():
        target_dir.rename(backup_dir)
    tmp_dir.rename(target_dir)
    if backup_dir.exists():
        shutil.rmtree(backup_dir)
    mm_str = motion_manifest if isinstance(motion_manifest, str) else json.dumps(motion_manifest, ensure_ascii=False)
    conn.execute("UPDATE digital_human_outfits SET motion_manifest = ? WHERE id = ?", (mm_str, outfit_id))
    conn.commit()
    parsed_mm = json.loads(mm_str)
    verify_files = {list(local_hashes.keys())!r}
    hashes = {{
        rel: hashlib.sha256((target_dir / rel).read_bytes()).hexdigest()[:16]
        for rel in verify_files
        if (target_dir / rel).is_file()
    }}
    print(json.dumps({{
        "ok": True,
        "outfit_id": outfit_id,
        "folder": folder_name,
        "version": manifest_json.get("version"),
        "rel_entry": rel_entry,
        "motions": len(parsed_mm.get("motions", [])),
        "hashes": hashes,
    }}, ensure_ascii=False))
finally:
    conn.close()
    if tmp_dir.exists():
        shutil.rmtree(tmp_dir, ignore_errors=True)
    zip_path.unlink(missing_ok=True)
"""

    remote_tmp = f"/tmp/ht25d_outfit_{args.outfit_id}.zip"
    with rem.connect() as client:
        with client.open_sftp() as sftp:
            sftp.put(str(local_zip), remote_tmp)
        _, o, e = client.exec_command(
            f"docker cp {remote_tmp} {args.container}:/tmp/ht25d_swap.zip && rm -f {remote_tmp}",
            timeout=60,
        )
        assert o.channel.recv_exit_status() == 0, e.read().decode(errors="replace")
        i, o, e = client.exec_command(
            f"docker exec -i -e PYTHONPATH=/app {args.container} python -",
            timeout=60,
        )
        i.write(py_inside)
        i.channel.shutdown_write()
        out = o.read().decode("utf-8", errors="replace").strip()
        err = e.read().decode("utf-8", errors="replace").strip()
        rc = o.channel.recv_exit_status()
        assert rc == 0, f"rc={rc} err={err} out={out}"
        remote = json.loads(out)
        print("Remote result:", remote)
        if args.expect_version is not None:
            assert remote["version"] == args.expect_version, (remote["version"], args.expect_version)
        assert remote["hashes"] == local_hashes, (remote["hashes"], local_hashes)
        print("SHA256 MATCH VERIFIED 100%!")

    with urllib.request.urlopen(args.health_url, timeout=15) as r:
        print("Public health:", r.status, r.read().decode("utf-8"))


if __name__ == "__main__":
    main()
