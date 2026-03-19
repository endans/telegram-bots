# 📋 Absensi Bot

Bot Telegram untuk sistem absensi teknisi lapangan dengan fitur **anti-fraud** dan pencatatan otomatis ke Excel.

## ✨ Fitur

- Absensi **datang** dan **pulang** dengan bukti foto + lokasi GPS
- 🔒 **Anti-Fraud**: menolak foto yang di-*forward* dari chat lain
- 📊 Rekap otomatis ke file `.xlsx`
- Validasi tipe input ketat (foto asli + GPS share, bukan teks manual)
- Logging semua aktivitas

## 🚀 Cara Pakai

### Setup

```bash
pip install -r requirements.txt
cp ../_shared/.env.example .env
# Isi BOT_TOKEN di .env
python bot.py
```

### Command Bot

| Command | Fungsi |
|---------|--------|
| `/start` | Mulai & lihat panduan |
| `/datang` | Absen masuk (foto + GPS) |
| `/pulang` | Absen keluar (foto + GPS) |
| `/cancel` | Batalkan proses |

### Alur Absensi

```
User ketik /datang
  → Bot minta foto selfie (ASLI, jangan forward)
  → Bot minta share lokasi GPS
  → Data tersimpan ke rekap_absen.xlsx ✅
```

## 📊 Struktur Data Excel

| Tanggal | Jam | Nama | Telegram ID | Username | Jenis | Latitude | Longitude | File ID Foto |
|---------|-----|------|-------------|----------|-------|----------|-----------|-------------|
| 2025-02-06 | 08:30 | John | 123456789 | @john | DATANG | -7.4231 | 109.2354 | AgACBg... |

## 🔒 Mekanisme Anti-Fraud

- Cek `message.forward_origin` — tolak jika foto di-*forward*
- Validasi tipe pesan (harus `photo`, bukan `document` atau teks)
- GPS harus dari fitur *Share Location* Telegram (bukan teks koordinat manual)

## ⚙️ Konfigurasi

Edit konstanta di `bot.py` sesuai kebutuhan:

```python
EXCEL_FILE = "rekap_absen.xlsx"   # nama file output
```

## 📦 Dependencies

```
python-telegram-bot>=20.0
openpyxl
python-dotenv
```
