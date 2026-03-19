# 🖼️ JPG to PDF Bot

Bot Telegram untuk mengkonversi foto yang dikirim user menjadi file **PDF** secara otomatis.

## ✨ Fitur

- Terima foto dari Telegram → output file PDF
- Nama file PDF bisa dikustomisasi via **caption** foto
- Penyimpanan otomatis ke direktori lokal
- Support multiple foto (satu per satu)

## 🚀 Cara Pakai

### Setup

```bash
pip install -r requirements.txt
cp ../_shared/.env.example .env
# Isi BOT_TOKEN di .env
python bot.py
```

### Penggunaan Bot

```
1. Kirim foto ke bot
2. (Opsional) Tambahkan caption sebagai nama file
   Contoh caption: "laporan_harian_001"
   Output: laporan_harian_001.pdf

3. Tanpa caption → output: output.pdf
```

## ⚙️ Konfigurasi

```python
SAVE_DIR = os.path.expanduser("~/BALAP")  # folder output PDF
```

Ubah `SAVE_DIR` di `bot.py` sesuai path yang diinginkan.

## 📦 Dependencies

```
python-telegram-bot>=20.0
Pillow
python-dotenv
```
