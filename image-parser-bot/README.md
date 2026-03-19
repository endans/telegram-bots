# 🔍 Image Parser Bot

Bot Telegram yang membaca gambar formulir menggunakan **OCR (Tesseract)**, mengekstrak data terstruktur, dan menyimpannya otomatis ke file **CSV**.

## ✨ Fitur

- OCR gambar menggunakan Tesseract
- Parsing data pelanggan dari formulir foto
- Penyimpanan otomatis ke CSV
- Mendukung berbagai format gambar

## 📋 Field yang Diekstrak

| Field | Keterangan |
|-------|------------|
| Nama Pelanggan | Nama lengkap dari formulir |
| Customer ID | ID unik pelanggan |
| Nomor Telepon | Nomor kontak |
| Email | Alamat email |
| Tanggal Registrasi | Tanggal pendaftaran |

*(sesuaikan dengan field aktual di `bot.py`)*

## 🚀 Cara Pakai

### Prasyarat Tambahan

Install Tesseract OCR di sistem:

```bash
# Ubuntu/Debian
sudo apt install tesseract-ocr tesseract-ocr-ind

# Windows
# Download installer dari: https://github.com/UB-Mannheim/tesseract/wiki
```

### Setup

```bash
pip install -r requirements.txt
cp ../_shared/.env.example .env
# Isi BOT_TOKEN dan CSV_FILE di .env
python bot.py
```

### Penggunaan Bot

```
1. Kirim foto formulir ke bot
2. Bot memproses OCR secara otomatis
3. Data terstruktur disimpan ke CSV
4. Bot mengirim konfirmasi hasil parsing
```

## ⚙️ Konfigurasi `.env`

```env
BOT_TOKEN=your_token_here
CSV_FILE=output_data.csv
```

## 📦 Dependencies

```
python-telegram-bot>=20.0
Pillow
pytesseract
pandas
python-dotenv
```
