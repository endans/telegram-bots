# 📊 ISP Report Bot

Kumpulan bot Telegram untuk query dan monitoring **laporan instalasi** dari beberapa operator ISP.
Setiap subfolder adalah instance bot untuk ISP yang berbeda, berbagi logika yang sama.

## 📁 Struktur

```
isp-report-bot/
├── starlite/     # Bot laporan Starlite
├── oxygen/       # Bot laporan Oxygen
├── asianet/      # Bot laporan Asianet
├── amt/          # Bot laporan AMT
└── README.md
```

## ✨ Fitur Umum

- Query laporan instalasi dari file CSV
- Parse format laporan teks yang dikirim ke bot
- Simpan ke CSV dengan format standar
- Filter dan cari berdasarkan ID atau tanggal

## 🚀 Setup (berlaku untuk semua ISP)

```bash
cd starlite    # atau oxygen / asianet / amt

pip install -r requirements.txt
cp ../../_shared/.env.example .env
# Isi BOT_TOKEN di .env
python bot.py
```

## ⚙️ Konfigurasi Path Laporan

Masing-masing bot membaca file CSV dari path default:

| Bot | Default CSV Path |
|-----|-----------------|
| Starlite | `~/Reports/Starlite_Reports.csv` |
| Oxygen | `~/Reports/Oxy_Reports.csv` |
| Asianet | `~/Reports/Asianet_Reports.csv` |
| AMT | `~/Reports/ikr_installation_report.csv` |

Sesuaikan path di konstanta `CSV_FILE` / `REPORTS_DIR` dalam masing-masing `bot.py`.

## 📊 Format CSV Output

Kolom standar laporan instalasi (contoh Starlite):

| No | Tanggal | Nama Pelanggan | ID | Status | Teknisi |
|----|---------|----------------|-----|--------|---------|

*(lihat `bot.py` masing-masing untuk header yang tepat)*

## 📦 Dependencies

```
python-telegram-bot>=20.0
pandas
python-dotenv
```
