# File Vault 🔐

**本地優先的私人雲硬碟** — 檔案存喺自己部機，Google Drive 做異地備份，網頁版隨時拖放上載同分享。
**A local-first personal cloud drive** — files live on your own disk, Google Drive keeps an off-site backup, and a web UI handles drag-and-drop uploads and sharing.

---

## 介紹（繁體中文）

File Vault 係一個為個人 AI 助理環境而設嘅私人檔案金庫。設計原則好簡單：**主儲存喺自己手上，備份去雲端，分享要逐次批准**。

### 三層架構

| 層 | 角色 | 說明 |
|---|---|---|
| 本地 Vault | 主儲存 | 檔案實體存喺本機硬碟，SQLite 索引、SHA256 去重、分類存放 |
| Google Drive | 異地備份 | 按分類鏡像同步，部機出事都唔會全失 |
| 網頁雲盤 | 公網入口 | Filebrowser 經 Cloudflare Tunnel 公開，拖放上載大檔、分享連結加密碼同到期日 |

### 功能

- **分類存放**：漫畫／影片／音樂／圖片／文件／備份／其他，入庫自動判斷
- **SHA256 去重**：相同內容只存一份，入庫逐個驗證完整性
- **配額管理**：自訂上限（預設 60GB），用到八成警告，唔塞爆硬碟
- **回收筒**：刪除先入回收筒，保留 30 日可還原
- **搜尋同標籤**：檔名、分類、標籤快速搵檔
- **Drive 鏡像備份**：增量同步、冪等、失敗可重跑（見 `integrations/`）
- **分享安全**：逐個檔案分享、開分享前批准、隨時撤銷；網頁版分享連結可加密碼同到期日
- **大檔上載**：網頁版用 tus 分片傳輸，穿過 Cloudflare 100MB 單次請求上限

### 快速開始

```bash
git clone https://github.com/<your-account>/muse-file-vault.git
cd muse-file-vault
python3 vault.py init
python3 vault.py add ~/Downloads/example.mp4 --tags "示範"
python3 vault.py list --search example
python3 vault.py stats
python3 vault.py verify
```

### 指令一覽

```bash
python3 vault.py init                          # 初始化資料夾同索引
python3 vault.py add <檔案或資料夾> [--category 分類] [--tags 標籤]
python3 vault.py list [--category 分類] [--search 關鍵字]
python3 vault.py stats                         # 容量、配額、分類統計
python3 vault.py trash <id>                    # 移入回收筒
python3 vault.py restore <id>                  # 由回收筒還原
python3 vault.py export                        # 匯出 JSON 索引
python3 vault.py verify                        # 逐個檔案驗證 SHA256
```

### 設定

複製 `config.example.json` 做 `config.json` 再改：

```json
{
  "quota_gb": 60,
  "trash_days": 30,
  "drive_folder_id": null,
  "drive_folder_name": "File Vault"
}
```

### 安全設計

- 本 repo **唔含任何帳戶、密碼、Token、域名或私人檔案**，全部用佔位符
- `config.json`、索引資料庫、檔案本體全部喺 `.gitignore` 入面，唔會誤推上 GitHub
- 網頁版關閉公開註冊，管理員密碼自己設定，唔好寫入任何檔案或聊天記錄
- 分享預設關閉，逐個檔案、逐次批准先開

### 網頁雲盤部署

見 [`docs/web-drive.md`](docs/web-drive.md)：Filebrowser + Cloudflare Tunnel 嘅通用部署步驟（佔位域名，自行替換）。

---

## Introduction (English)

File Vault is a private file vault built for a personal AI-assistant environment. The design principle is simple: **primary storage stays in your hands, backup goes to the cloud, and sharing always needs explicit approval**.

### Three-layer architecture

| Layer | Role | Description |
|---|---|---|
| Local Vault | Primary storage | Files on your own disk, SQLite index, SHA-256 dedup, category folders |
| Google Drive | Off-site backup | Category-mirrored sync, so a dead machine is not a total loss |
| Web drive | Public entry | Filebrowser behind a Cloudflare Tunnel: drag-and-drop large uploads, password/expiry share links |

### Features

- **Categories**: comics / video / music / images / documents / backups / other, auto-detected on ingest
- **SHA-256 dedup**: identical content stored once, every ingest verified
- **Quota**: configurable cap (60 GB default) with headroom warnings
- **Trash**: deletes go to a 30-day recoverable trash
- **Search & tags**: find files by name, category or tag
- **Drive mirror backup**: incremental, idempotent, safe to re-run (see `integrations/`)
- **Safe sharing**: per-file shares, approval before opening, revocable any time; web share links support passwords and expiry
- **Large uploads**: tus chunked transfer bypasses Cloudflare's 100 MB per-request limit

### Quick start

```bash
git clone https://github.com/<your-account>/muse-file-vault.git
cd muse-file-vault
python3 vault.py init
python3 vault.py add ~/Downloads/example.mp4 --tags "demo"
python3 vault.py list --search example
python3 vault.py stats
python3 vault.py verify
```

### Security

- This repo contains **no accounts, passwords, tokens, domains or personal files** — placeholders only
- `config.json`, the index database and stored files are all in `.gitignore`
- Public sign-up stays disabled on the web drive; set your own admin password and never commit it
- Sharing is off by default and granted per file, per approval

### Web drive deployment

See [`docs/web-drive.md`](docs/web-drive.md) for a generic Filebrowser + Cloudflare Tunnel setup (placeholder domain — replace with your own).

---

## License

MIT — see [LICENSE](LICENSE).
