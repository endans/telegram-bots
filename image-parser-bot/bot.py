import os
import pandas as pd
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, MessageHandler, ContextTypes, filters
from PIL import Image
import pytesseract
from parser import parse_ocr_text

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CSV_FILE = os.getenv("CSV_FILE")

COLUMNS = [
    "Nama Pelanggan",
    "Customer ID",
    "Nomor Telepon",
    "Email",
    "Tanggal Registrasi",
    "Nama Sales",
    "Status",
    "Request Tanggal Pemasangan",
    "Paket Internet",
    "Biaya Langganan",
    "Alamat Lengkap",
    "RT / RW",
    "Patokan Alamat"
]

# Buat CSV jika belum ada
if not os.path.exists(CSV_FILE):
    pd.DataFrame(columns=COLUMNS).to_csv(CSV_FILE, index=False)


async def handle_image(update: Update, context: ContextTypes.DEFAULT_TYPE):
    photo = update.message.photo[-1]
    file = await photo.get_file()

    img_path = f"temp_{update.message.message_id}.jpg"
    await file.download_to_drive(img_path)

    # Extract text dengan OCR
    text = pytesseract.image_to_string(Image.open(img_path), lang="eng")
    parsed = parse_ocr_text(text)

    os.remove(img_path)

    # Validasi Customer ID
    if not parsed. get("customer_id"):
        await update.message.reply_text("❌ Parsing gagal:  Customer ID tidak ditemukan.")
        return

    df = pd.read_csv(CSV_FILE)

    # Cek duplikat (case-insensitive)
    existing_ids = df["Customer ID"].astype(str).str.strip().str.upper().values
    if parsed["customer_id"]. upper() in existing_ids:
        await update.message.reply_text(
            f"⚠️ DATA DITOLAK\nCustomer ID {parsed['customer_id']} sudah ada."
        )
        return

    # Map parsed data ke kolom CSV
    row = {
        "Nama Pelanggan": parsed. get("nama_pelanggan", ""),
        "Customer ID":  parsed.get("customer_id", ""),
        "Nomor Telepon": parsed.get("nomor_telepon", ""),
        "Email": parsed.get("email", ""),
        "Tanggal Registrasi": parsed.get("tanggal_registrasi", ""),
        "Nama Sales": parsed. get("nama_sales", ""),
        "Status": parsed.get("status", ""),
        "Request Tanggal Pemasangan": parsed.get("request_pemasangan", ""),
        "Paket Internet": parsed. get("paket_internet", ""),
        "Biaya Langganan": parsed.get("biaya_langganan", ""),
        "Alamat Lengkap": parsed.get("alamat_lengkap", ""),
        "RT / RW": parsed.get("rt_rw", ""),
        "Patokan Alamat": parsed.get("patokan_alamat", "")
    }
    
    df = pd.concat([df, pd.DataFrame([row])], ignore_index=True)
    df. to_csv(CSV_FILE, index=False)

    await update.message.reply_text(
        f"✅ DATA TERSIMPAN\n"
        f"Nama:  {parsed. get('nama_pelanggan')}\n"
        f"Customer ID: {parsed.get('customer_id')}\n"
        f"Paket: {parsed.get('paket_internet')}"
    )


if __name__ == "__main__": 
    app = ApplicationBuilder().token(BOT_TOKEN).build()
    app.add_handler(MessageHandler(filters.PHOTO, handle_image))
    print("🤖 Bot OCR Parsing Aktif")
    app.run_polling()