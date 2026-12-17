#!/usr/bin/env python3
"""Mirror File Vault files to a Google Drive backup folder, by category.
Idempotent: skips files already marked synced, and checks Drive for an
existing file with the same name in the category folder before uploading.
"""
import json, sqlite3, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLI = "/opt/hatch/bin/hatch_gws_cli"
cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
ROOT_FOLDER = cfg["drive_folder_id"]

def run(*args):
    out = subprocess.run([CLI, "drive", *args], capture_output=True, text=True, timeout=600)
    if out.returncode != 0:
        raise RuntimeError(f"{args[0]} failed: {out.stderr[:300]} {out.stdout[:300]}")
    return json.loads(out.stdout) if out.stdout.strip().startswith("{") else {}

def find_folder(name, parent):
    q = (f"name = '{name}' and mimeType = 'application/vnd.google-apps.folder' "
         f"and '{parent}' in parents and trashed=false")
    res = run("files", "list", "--params",
              json.dumps({"q": q, "pageSize": 5, "fields": "files(id,name)"}))
    files = res.get("files", [])
    return files[0]["id"] if files else None

def ensure_folder(name, parent):
    fid = find_folder(name, parent)
    if fid:
        return fid
    res = run("files", "create", "--params", json.dumps({"ignoreDefaultVisibility": True}),
              "--json", json.dumps({"name": name,
                                     "mimeType": "application/vnd.google-apps.folder",
                                     "parents": [parent]}))
    return res["id"]

def find_file(name, parent):
    safe = name.replace("'", "\\'")
    q = f"name = '{safe}' and '{parent}' in parents and trashed=false"
    res = run("files", "list", "--params",
              json.dumps({"q": q, "pageSize": 5, "fields": "files(id,name,size)"}))
    files = res.get("files", [])
    return files[0]["id"] if files else None

def main():
    con = sqlite3.connect(ROOT / "index.db")
    con.row_factory = sqlite3.Row
    rows = list(con.execute(
        "SELECT * FROM files WHERE trashed_at IS NULL AND drive_file_id IS NULL ORDER BY id"))
    print(f"to_sync={len(rows)}", flush=True)
    folders = {}
    done = skipped = failed = 0
    for r in rows:
        try:
            cat = r["category"]
            if cat not in folders:
                folders[cat] = ensure_folder(cat, ROOT_FOLDER)
            existing = find_file(r["name"], folders[cat])
            if existing:
                drive_id = existing; skipped += 1
            else:
                res = run("+upload", str(ROOT / r["vault_path"]),
                          "--parent", folders[cat], "--name", r["name"])
                drive_id = res["id"]; done += 1
            con.execute("UPDATE files SET drive_file_id=?, drive_synced_at=? WHERE id=?",
                        (drive_id, int(time.time()), r["id"]))
            con.commit()
            print(f"[{done+skipped+failed}/{len(rows)}] {r['name']}", flush=True)
        except Exception as e:
            failed += 1
            print(f"FAILED {r['name']}: {e}", flush=True)
    print(json.dumps({"uploaded": done, "already_there": skipped, "failed": failed}))
    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
