# Verifikasi paket

Pemeriksaan pada 6 Desember 2026 untuk format katalog 2 (folder `catalog/` + `toolkit.json`, menggantikan `payload.zip`).

| Pemeriksaan | Hasil |
|---|---|
| Suite installer (`test_install.py`) | PASSED: 14/14 tes |
| Template path home (`/`, `\`, `\`) bolak-balik tepat | PASSED |
| Pemindaian secret dan path pribadi pada seluruh `catalog/` | PASSED |
| Instalasi global: skill + junction per agent, idempoten | PASSED (home sementara) |
| Konflik file berubah ditolak tanpa `--update` | PASSED |
| MCP: format Claude/Codex/Antigravity, tidak menduplikasi server dengan nama lain | PASSED |
| Hooks digabung tanpa duplikasi; pengaturan pengguna dipertahankan | PASSED |
| MCP Gemini CLI (`httpUrl`) dan Copilot (`tools`); plugin via CLI atau catatan `/plugin` | PASSED |
| Mode `--project`: salinan nyata, `.mcp.json`, `.codex/config.toml`, `.agents/mcp_config.json` | PASSED |
| Dry run global pada PC pemelihara | PASSED: tanpa konflik |

## Menjalankan pemeriksaan

```powershell
python -m unittest -v test_install.py
python install.py --dry-run
```

Tes memakai profil dan folder sementara. Hasil ini bukan sertifikasi dari penyedia aplikasi. Setelah pemasangan, tinjau izin hooks native (Codex: `/hooks`) dan sambungkan akun layanan yang diperlukan.
