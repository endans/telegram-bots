# 🤖 Telegram Bots Collection

Kumpulan Telegram bot utilitas yang dikembangkan untuk kebutuhan operasional tim teknisi ISP.
Masing-masing bot berdiri sendiri dan dapat dijalankan secara independen.

![Python](https://img.shields.io/badge/Python-3.9+-blue?logo=python)
![python-telegram-bot](https://img.shields.io/badge/python--telegram--bot-v20+-orange)
![License](https://img.shields.io/badge/License-MIT-yellow)

---

## 📁 Daftar Bot

| Folder | Bot | Deskripsi |
|--------|-----|-----------|
| [`absensi-bot/`](./absensi-bot) | 📋 Absensi Bot | Sistem absensi teknisi via foto selfie + GPS, anti-fraud |
| [`jpg-to-pdf-bot/`](./jpg-to-pdf-bot) | 🖼️ JPG to PDF Bot | Konversi foto kiriman user menjadi file PDF |
| [`image-parser-bot/`](./image-parser-bot) | 🔍 Image Parser Bot | OCR gambar formulir dan parsing data ke CSV otomatis |
| [`isp-report-bot/`](./isp-report-bot) | 📊 ISP Report Bot | Query laporan instalasi dari CSV untuk beberapa ISP (Starlite, Oxygen, Asianet, AMT) |

---

## ⚙️ Setup Umum

Semua bot menggunakan pola setup yang sama:

### 1. Prasyarat
- Python 3.9+
- pip atau pip3

### 2. Clone repo

```bash
git clone https://github.com/<username>/telegram-bots.git
cd telegram-bots
```

### 3. Pilih bot yang ingin dijalankan

```bash
cd absensi-bot     # atau folder bot lainnya
```

### 4. Install dependencies

```bash
pip install -r requirements.txt
```

### 5. Konfigurasi environment

```bash
cp ../_shared/.env.example .env
# Edit .env dan isi BOT_TOKEN dengan token dari @BotFather
```

### 6. Jalankan

```bash
python bot.py
```

---

## 🔐 Keamanan

> ⚠️ **PENTING**: File `.env` berisi token bot yang sensitif.
> File ini sudah di-exclude via `.gitignore` dan **tidak boleh di-commit ke Git**.

Gunakan `.env.example` sebagai template, lalu salin ke `.env` secara lokal.

---

## 🧰 Tech Stack

- [python-telegram-bot v20+](https://python-telegram-bot.org/) — async Telegram bot framework
- [Pillow](https://pillow.readthedocs.io/) — image processing
- [pytesseract](https://github.com/madmaze/pytesseract) — OCR (image-parser-bot)
- [openpyxl](https://openpyxl.readthedocs.io/) — baca/tulis Excel
- [pandas](https://pandas.pydata.org/) — manipulasi data CSV
- [python-dotenv](https://github.com/theskumar/python-dotenv) — manajemen environment variable

---

## 📄 Lisensi

[MIT License](LICENSE)
