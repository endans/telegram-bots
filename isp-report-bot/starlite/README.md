# 📊 STARLITE Report Bot

Bot Telegram untuk menerima, menyimpan, dan mengquery laporan instalasi **STARLITE**.

## ✨ Fitur

- Terima laporan via pesan Telegram, parse otomatis dengan regex
- Simpan ke CSV lokal
- Query data berdasarkan ID atau tanggal
- Download rekap CSV langsung dari bot

## 🚀 Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# Isi BOT_TOKEN di .env
python bot.py
```

## ⚙️ Konfigurasi

| Variabel | Keterangan |
|----------|-----------|
| `BOT_TOKEN` | Token dari @BotFather |

Edit path output CSV di konstanta `CSV_FILE` / `REPORTS_DIR` dalam `bot.py`.

## 📦 Dependencies

```
python-telegram-bot>=20.0
pandas>=2.0.0
python-dotenv>=1.0.0
```
