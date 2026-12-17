#!/usr/bin/env python3
"""File Vault — a local-first personal file store.

Files live under ./files/<category>/ next to this script.
SQLite index (index.db) tracks sha256 (dedup), size, category, tags,
source path, trash state and Google Drive backup state.
Quota: 60 GB by default (config.json). Trash kept 30 days.
"""
import argparse, hashlib, json, os, shutil, sqlite3, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FILES = ROOT / "files"
TRASH = ROOT / "trash"
EXPORTS = ROOT / "exports"
DB = ROOT / "index.db"
CONFIG = ROOT / "config.json"
CATEGORIES = ["漫畫", "影片", "音樂", "圖片", "文件", "備份", "其他"]
EXT_CATEGORY = {
    ".mp4": "影片", ".mov": "影片", ".mkv": "影片", ".webm": "影片",
    ".mp3": "音樂", ".wav": "音樂", ".m4a": "音樂", ".flac": "音樂", ".ogg": "音樂",
    ".png": "圖片", ".jpg": "圖片", ".jpeg": "圖片", ".webp": "圖片", ".gif": "圖片",
    ".pdf": "文件", ".docx": "文件", ".xlsx": "文件", ".pptx": "文件",
    ".md": "文件", ".txt": "文件", ".csv": "文件", ".json": "文件",
    ".zip": "備份", ".tar": "備份", ".gz": "備份", ".7z": "備份",
}

def load_config():
    if CONFIG.exists():
        return json.loads(CONFIG.read_text(encoding="utf-8"))
    cfg = {"quota_gb": 60, "trash_days": 30, "drive_folder_id": None,
           "drive_folder_name": "File Vault", "created": "2026-12-17"}
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg

def db():
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("""CREATE TABLE IF NOT EXISTS files(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL, category TEXT NOT NULL, tags TEXT DEFAULT '',
        sha256 TEXT UNIQUE NOT NULL, size INTEGER NOT NULL,
        vault_path TEXT NOT NULL, source_path TEXT DEFAULT '',
        added_at INTEGER NOT NULL, trashed_at INTEGER,
        drive_file_id TEXT, drive_synced_at INTEGER)""")
    con.execute("CREATE INDEX IF NOT EXISTS idx_files_name ON files(name)")
    con.execute("CREATE INDEX IF NOT EXISTS idx_files_cat ON files(category)")
    return con

def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def used_bytes(con):
    row = con.execute("SELECT COALESCE(SUM(size),0) s FROM files WHERE trashed_at IS NULL").fetchone()
    return row["s"]

def cmd_init(_):
    cfg = load_config()
    for c in CATEGORIES:
        (FILES / c).mkdir(parents=True, exist_ok=True)
    TRASH.mkdir(exist_ok=True); EXPORTS.mkdir(exist_ok=True)
    db().close()
    print(json.dumps({"ok": True, "root": str(ROOT), "quota_gb": cfg["quota_gb"],
                      "categories": CATEGORIES}, ensure_ascii=False))

def add_one(con, src: Path, category=None, tags=""):
    cfg = load_config()
    size = src.stat().st_size
    digest = sha256_of(src)
    existing = con.execute("SELECT * FROM files WHERE sha256=?", (digest,)).fetchone()
    if existing:
        return {"status": "duplicate", "id": existing["id"], "name": existing["name"],
                "sha256": digest[:12]}
    if used_bytes(con) + size > cfg["quota_gb"] * 10**9:
        return {"status": "quota_exceeded", "name": src.name}
    cat = category or EXT_CATEGORY.get(src.suffix.lower(), "其他")
    if cat not in CATEGORIES:
        cat = "其他"
    dest_dir = FILES / cat / digest[:2]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{digest[:12]}_{src.name}"
    shutil.copy2(src, dest)
    if sha256_of(dest) != digest:
        dest.unlink(missing_ok=True)
        return {"status": "copy_verify_failed", "name": src.name}
    cur = con.execute(
        "INSERT INTO files(name,category,tags,sha256,size,vault_path,source_path,added_at)"
        " VALUES(?,?,?,?,?,?,?,?)",
        (src.name, cat, tags, digest, size, str(dest.relative_to(ROOT)), str(src), int(time.time())))
    con.commit()
    return {"status": "added", "id": cur.lastrowid, "name": src.name, "category": cat,
            "size": size, "sha256": digest[:12]}

def cmd_add(args):
    con = db()
    results = []
    for p in args.paths:
        src = Path(p).expanduser()
        if src.is_dir():
            for f in sorted(src.rglob("*")):
                if f.is_file():
                    results.append(add_one(con, f, args.category, args.tags))
        elif src.is_file():
            results.append(add_one(con, src, args.category, args.tags))
        else:
            results.append({"status": "not_found", "name": p})
    added = sum(1 for r in results if r["status"] == "added")
    dup = sum(1 for r in results if r["status"] == "duplicate")
    print(json.dumps({"added": added, "duplicates_skipped": dup,
                      "total_seen": len(results), "results": results[:20]},
                     ensure_ascii=False, indent=1))

def cmd_list(args):
    con = db()
    q = "SELECT * FROM files WHERE trashed_at IS NULL"
    params = []
    if args.category:
        q += " AND category=?"; params.append(args.category)
    if args.search:
        q += " AND (name LIKE ? OR tags LIKE ?)"; params += [f"%{args.search}%"] * 2
    q += " ORDER BY added_at DESC LIMIT ?"; params.append(args.limit)
    rows = [dict(r) for r in con.execute(q, params)]
    for r in rows:
        r["size_mb"] = round(r["size"] / 1e6, 2)
        r["sha256"] = r["sha256"][:12]
    print(json.dumps(rows, ensure_ascii=False, indent=1))

def cmd_stats(_):
    con = db(); cfg = load_config()
    used = used_bytes(con)
    total_disk = shutil.disk_usage(ROOT)
    by_cat = [dict(r) for r in con.execute(
        "SELECT category, COUNT(*) n, COALESCE(SUM(size),0) bytes FROM files"
        " WHERE trashed_at IS NULL GROUP BY category ORDER BY bytes DESC")]
    counts = con.execute(
        "SELECT COUNT(*) n, SUM(CASE WHEN drive_file_id IS NOT NULL THEN 1 ELSE 0 END) synced"
        " FROM files WHERE trashed_at IS NULL").fetchone()
    print(json.dumps({
        "vault_used_gb": round(used / 1e9, 3), "quota_gb": cfg["quota_gb"],
        "quota_pct": round(used / (cfg["quota_gb"] * 1e9) * 100, 2),
        "disk_total_gb": round(total_disk.total / 1e9, 1),
        "disk_free_gb": round(total_disk.free / 1e9, 1),
        "files": counts["n"], "drive_synced_files": counts["synced"] or 0,
        "by_category": by_cat}, ensure_ascii=False, indent=1))

def cmd_trash(args):
    con = db()
    row = con.execute("SELECT * FROM files WHERE id=? AND trashed_at IS NULL", (args.id,)).fetchone()
    if not row:
        print(json.dumps({"ok": False, "error": "not found"})); return
    src = ROOT / row["vault_path"]
    dest = TRASH / f"{row['id']}_{row['name']}"
    if src.exists():
        shutil.move(str(src), str(dest))
    con.execute("UPDATE files SET trashed_at=?, vault_path=? WHERE id=?",
                (int(time.time()), str(dest.relative_to(ROOT)), args.id))
    con.commit()
    print(json.dumps({"ok": True, "trashed": row["name"],
                      "restore_within_days": load_config()["trash_days"]}, ensure_ascii=False))

def cmd_restore(args):
    con = db()
    row = con.execute("SELECT * FROM files WHERE id=? AND trashed_at IS NOT NULL", (args.id,)).fetchone()
    if not row:
        print(json.dumps({"ok": False, "error": "not in trash"})); return
    src = ROOT / row["vault_path"]
    dest_dir = FILES / row["category"] / row["sha256"][:2]
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f"{row['sha256'][:12]}_{row['name']}"
    if src.exists():
        shutil.move(str(src), str(dest))
    con.execute("UPDATE files SET trashed_at=NULL, vault_path=? WHERE id=?",
                (str(dest.relative_to(ROOT)), args.id))
    con.commit()
    print(json.dumps({"ok": True, "restored": row["name"]}, ensure_ascii=False))

def cmd_export(_):
    con = db()
    rows = [dict(r) for r in con.execute("SELECT * FROM files ORDER BY id")]
    out = EXPORTS / "vault-index.json"
    out.write_text(json.dumps({"exported_at": int(time.time()), "files": rows},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "index": str(out), "files": len(rows)}, ensure_ascii=False))

def cmd_verify(_):
    con = db(); bad = []; missing = []
    for r in con.execute("SELECT * FROM files WHERE trashed_at IS NULL"):
        p = ROOT / r["vault_path"]
        if not p.exists():
            missing.append(r["name"]); continue
        if sha256_of(p) != r["sha256"]:
            bad.append(r["name"])
    print(json.dumps({"ok": not bad and not missing, "corrupt": bad, "missing": missing},
                     ensure_ascii=False))

def cmd_mark_synced(args):
    con = db()
    con.execute("UPDATE files SET drive_file_id=?, drive_synced_at=? WHERE id=?",
                (args.drive_id, int(time.time()), args.id))
    con.commit()
    print(json.dumps({"ok": True, "id": args.id}, ensure_ascii=False))

def main():
    ap = argparse.ArgumentParser(description="Muse File Vault")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    a = sub.add_parser("add"); a.add_argument("paths", nargs="+")
    a.add_argument("--category"); a.add_argument("--tags", default=""); a.set_defaults(fn=cmd_add)
    l = sub.add_parser("list"); l.add_argument("--category"); l.add_argument("--search")
    l.add_argument("--limit", type=int, default=50); l.set_defaults(fn=cmd_list)
    sub.add_parser("stats").set_defaults(fn=cmd_stats)
    t = sub.add_parser("trash"); t.add_argument("id", type=int); t.set_defaults(fn=cmd_trash)
    r = sub.add_parser("restore"); r.add_argument("id", type=int); r.set_defaults(fn=cmd_restore)
    sub.add_parser("export").set_defaults(fn=cmd_export)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    m = sub.add_parser("mark-synced"); m.add_argument("id", type=int)
    m.add_argument("drive_id"); m.set_defaults(fn=cmd_mark_synced)
    args = ap.parse_args()
    args.fn(args)

if __name__ == "__main__":
    main()
