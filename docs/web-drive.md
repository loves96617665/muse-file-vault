# 網頁雲盤部署 / Web Drive Deployment

用 [Filebrowser](https://filebrowser.org/) 做公網入口，經 Cloudflare Tunnel 公開，
唔使開任何入站端口。以下全部係佔位符，換返你自己嘅域名同帳戶。

A public entry point with [Filebrowser](https://filebrowser.org/) behind a
Cloudflare Tunnel — no inbound ports needed. All values below are
placeholders; replace them with your own domain and account.

## 步驟 / Steps

1. **下載 Filebrowser**（官方 release，驗證 SHA256）
   Download the official Filebrowser release and verify its SHA256.

2. **初始化設定**
   ```bash
   mkdir -p /opt/file-vault-web/files
   filebrowser -d /opt/file-vault-web/filebrowser.db config init
   filebrowser -d /opt/file-vault-web/filebrowser.db config set \
     --address 127.0.0.1 --port 8088 \
     --root /opt/file-vault-web/files \
     --auth.method json --signup false \
     --branding.name "File Vault"
   ```

3. **建立管理員**（密碼自己設定，唔好寫入檔案或聊天記錄）
   ```bash
   filebrowser -d /opt/file-vault-web/filebrowser.db users add <admin-username> '<your-password>' --perm.admin
   ```

4. **大檔上載**：tus 分片設 50MB，穿過 Cloudflare Free 100MB/request 上限
   ```bash
   filebrowser -d /opt/file-vault-web/filebrowser.db config set --tus.chunkSize 52428800
   ```

5. **Cloudflare Tunnel**：ingress 加一條
   ```yaml
   - hostname: vault.example.com
     service: http://127.0.0.1:8088
   ```
   再喺 DNS 加 CNAME 指向隧道。改設定前先備份，改完驗證其他 hostname 無受影響。

6. **鏡像檔案**：將本地 Vault 嘅 `files/<分類>/` 同步過去，驗證數量同總大小對得上。

7. **驗收**：登入頁 200、API 登入成功、上載測試檔、開分享連結（密碼＋到期）驗證下載、刪測試檔。

## 注意 / Notes

- Filebrowser 經典版唔支援 WebDAV，手機同步要用網頁版。
  Classic Filebrowser has no WebDAV; use the web UI on mobile.
- 公開註冊必須關閉（`--signup false`）。
  Keep public sign-up disabled.
- 網頁版新上載嘅檔案唔會自動同步返本地 Vault／Drive，要另外建同步機制。
  Web uploads do not auto-sync back to the local vault or Drive; add a sync job if you need one.
- 改密碼：服務運行中 CLI 改唔到 DB（BoltDB 鎖），先停服務再
  `filebrowser users update <admin-username> --password '<new-password>'`，之後重啟。
