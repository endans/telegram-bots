#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Bot Absensi Telegram untuk Teknisi
Fitur: Absensi Datang/Pulang dengan Foto dan Lokasi
Anti-Fraud: Deteksi forwarded message dan validasi input
"""

import logging
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()
from typing import Dict

import pandas as pd
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)

# =====================================================================
# KONFIGURASI
# =====================================================================

# Token diambil dari file .env (jangan hardcode di sini!)
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN tidak ditemukan. Buat file .env dan isi BOT_TOKEN=<token_kamu>")

# Nama file Excel untuk menyimpan rekap absensi
EXCEL_FILE = "rekap_absen.xlsx"

# State untuk ConversationHandler
WAITING_PHOTO, WAITING_LOCATION = range(2)

# =====================================================================
# SETUP LOGGING
# =====================================================================

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# =====================================================================
# FUNGSI HELPER - MANAJEMEN EXCEL
# =====================================================================

def init_excel_file():
    """
    Inisialisasi file Excel jika belum ada.
    Membuat file baru dengan struktur kolom yang sudah ditentukan.
    """
    if not os.path.exists(EXCEL_FILE):
        df = pd.DataFrame(columns=[
            'Tanggal',
            'Jam',
            'Nama Teknisi',
            'Telegram ID',
            'Username',
            'Jenis Absen',
            'Latitude',
            'Longitude',
            'File ID Foto'
        ])
        df.to_excel(EXCEL_FILE, index=False, engine='openpyxl')
        logger.info(f"File Excel '{EXCEL_FILE}' berhasil dibuat.")
    else:
        logger.info(f"File Excel '{EXCEL_FILE}' sudah ada.")


def save_to_excel(data: Dict):
    """
    Menyimpan data absensi ke file Excel.
    
    Args:
        data: Dictionary berisi data absensi
    """
    try:
        # Baca file Excel yang ada
        df = pd.read_excel(EXCEL_FILE, engine='openpyxl')
        
        # Tambahkan data baru
        new_row = pd.DataFrame([data])
        df = pd.concat([df, new_row], ignore_index=True)
        
        # Simpan kembali ke Excel
        df.to_excel(EXCEL_FILE, index=False, engine='openpyxl')
        logger.info(f"Data berhasil disimpan: {data['Nama Teknisi']} - {data['Jenis Absen']}")
        
    except Exception as e:
        logger.error(f"Error saat menyimpan data: {e}")
        raise


# =====================================================================
# COMMAND HANDLERS
# =====================================================================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk command /start"""
    user = update.effective_user
    welcome_message = (
        f"👋 Selamat datang, {user.first_name}!\n\n"
        "🤖 *Bot Absensi Teknisi*\n\n"
        "Gunakan command berikut:\n"
        "📍 /datang - Absen datang\n"
        "🏠 /pulang - Absen pulang\n"
        "❓ /help - Bantuan\n\n"
        "Pastikan Anda mengirim foto ASLI (bukan forward) dan lokasi terkini."
    )
    await update.message.reply_text(welcome_message, parse_mode='Markdown')


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk command /help"""
    help_text = (
        "📖 *Cara Menggunakan Bot:*\n\n"
        "1️⃣ Ketik /datang atau /pulang\n"
        "2️⃣ Kirim FOTO selfie/lokasi Anda (JANGAN forward!)\n"
        "3️⃣ Kirim LOKASI dengan Share Location\n"
        "4️⃣ Selesai! Data tersimpan otomatis.\n\n"
        "⚠️ *PENTING:*\n"
        "• Foto harus ASLI, bukan hasil forward\n"
        "• Lokasi harus dari GPS aktual\n"
        "• Pastikan koneksi internet stabil\n\n"
        "Hubungi admin jika ada masalah."
    )
    await update.message.reply_text(help_text, parse_mode='Markdown')


# =====================================================================
# CONVERSATION HANDLER - ABSENSI DATANG
# =====================================================================

async def datang_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Memulai proses absensi DATANG.
    Meminta user untuk mengirim foto.
    """
    user = update.effective_user
    context.user_data['jenis_absen'] = 'DATANG'
    context.user_data['user_name'] = user.first_name or user.username or "Unknown"
    context.user_data['user_id'] = user.id
    context.user_data['username'] = user.username or "No Username"
    
    await update.message.reply_text(
        "📸 *ABSEN DATANG*\n\n"
        "Silakan kirim FOTO selfie/lokasi Anda.\n\n"
        "⚠️ JANGAN kirim foto yang di-forward!\n"
        "Foto harus asli dari kamera atau gallery Anda.",
        parse_mode='Markdown'
    )
    
    return WAITING_PHOTO


# =====================================================================
# CONVERSATION HANDLER - ABSENSI PULANG
# =====================================================================

async def pulang_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Memulai proses absensi PULANG.
    Meminta user untuk mengirim foto.
    """
    user = update.effective_user
    context.user_data['jenis_absen'] = 'PULANG'
    context.user_data['user_name'] = user.first_name or user.username or "Unknown"
    context.user_data['user_id'] = user.id
    context.user_data['username'] = user.username or "No Username"
    
    await update.message.reply_text(
        "📸 *ABSEN PULANG*\n\n"
        "Silakan kirim FOTO selfie/lokasi Anda.\n\n"
        "⚠️ JANGAN kirim foto yang di-forward!\n"
        "Foto harus asli dari kamera atau gallery Anda.",
        parse_mode='Markdown'
    )
    
    return WAITING_PHOTO


# =====================================================================
# HANDLER FOTO - DENGAN VALIDASI ANTI-FRAUD
# =====================================================================

async def receive_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Menerima foto dari user dengan validasi anti-fraud.
    
    ANTI-FRAUD CHECK:
    1. Cek apakah foto adalah forwarded message
    2. Jika forward, tolak dan minta kirim ulang
    3. Jika valid, simpan file_id dan lanjut ke tahap lokasi
    """
    message = update.message
    
    # ============================================================
    # VALIDASI ANTI-FRAUD #1: CEK FORWARDED MESSAGE
    # ============================================================
    if message.forward_date is not None:
        # Foto ini adalah pesan yang di-forward!
        logger.warning(
            f"User {context.user_data['user_name']} (ID: {context.user_data['user_id']}) "
            f"mencoba mengirim foto forward. DITOLAK!"
        )
        
        await message.reply_text(
            "❌ *FOTO DITOLAK!*\n\n"
            "Anda mengirim foto yang di-FORWARD dari chat lain.\n"
            "Ini tidak diperbolehkan untuk mencegah kecurangan.\n\n"
            "Silakan kirim foto ASLI dari kamera atau gallery Anda.",
            parse_mode='Markdown'
        )
        
        # Tetap di state WAITING_PHOTO, user harus kirim ulang
        return WAITING_PHOTO
    
    # ============================================================
    # FOTO VALID - SIMPAN FILE_ID
    # ============================================================
    
    # Ambil file_id dari foto dengan resolusi tertinggi
    photo = message.photo[-1]
    file_id = photo.file_id
    
    # Simpan ke context untuk digunakan nanti
    context.user_data['photo_file_id'] = file_id
    
    logger.info(
        f"Foto diterima dari {context.user_data['user_name']} "
        f"(ID: {context.user_data['user_id']}) - File ID: {file_id}"
    )
    
    # Minta user mengirim lokasi
    await message.reply_text(
        "✅ Foto diterima!\n\n"
        "📍 Sekarang silakan kirim LOKASI Anda.\n"
        "Gunakan fitur 'Share Location' di Telegram.",
        parse_mode='Markdown'
    )
    
    return WAITING_LOCATION


# =====================================================================
# HANDLER LOKASI - VALIDASI DAN SIMPAN DATA
# =====================================================================

async def receive_location(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Menerima lokasi dari user dan menyimpan semua data ke Excel.
    
    ANTI-FRAUD CHECK:
    1. Pastikan lokasi adalah data GPS asli (bukan text/manual)
    """
    message = update.message
    location = message.location
    
    # ============================================================
    # VALIDASI: Pastikan lokasi valid
    # ============================================================
    if location is None:
        await message.reply_text(
            "❌ Data lokasi tidak valid!\n\n"
            "Silakan gunakan fitur 'Share Location' di Telegram.",
            parse_mode='Markdown'
        )
        return WAITING_LOCATION
    
    # Ambil koordinat
    latitude = location.latitude
    longitude = location.longitude
    
    # ============================================================
    # SIAPKAN DATA UNTUK DISIMPAN
    # ============================================================
    now = datetime.now()
    
    data = {
        'Tanggal': now.strftime('%Y-%m-%d'),
        'Jam': now.strftime('%H:%M:%S'),
        'Nama Teknisi': context.user_data['user_name'],
        'Telegram ID': context.user_data['user_id'],
        'Username': context.user_data['username'],
        'Jenis Absen': context.user_data['jenis_absen'],
        'Latitude': latitude,
        'Longitude': longitude,
        'File ID Foto': context.user_data['photo_file_id']
    }
    
    # ============================================================
    # SIMPAN KE EXCEL
    # ============================================================
    try:
        save_to_excel(data)
        
        # Kirim konfirmasi ke user
        konfirmasi = (
            f"✅ *ABSENSI {context.user_data['jenis_absen']} BERHASIL!*\n\n"
            f"👤 Nama: {data['Nama Teknisi']}\n"
            f"📅 Tanggal: {data['Tanggal']}\n"
            f"🕐 Jam: {data['Jam']}\n"
            f"📍 Lokasi: {latitude}, {longitude}\n\n"
            f"Data sudah tersimpan di sistem."
        )
        
        await message.reply_text(konfirmasi, parse_mode='Markdown')
        
        logger.info(f"Absensi {context.user_data['jenis_absen']} berhasil: {data['Nama Teknisi']}")
        
    except Exception as e:
        logger.error(f"Error saat menyimpan: {e}")
        await message.reply_text(
            "❌ Terjadi kesalahan saat menyimpan data.\n"
            "Silakan hubungi admin atau coba lagi.",
            parse_mode='Markdown'
        )
    
    # Clear user data
    context.user_data.clear()
    
    # Akhiri conversation
    return ConversationHandler.END


# =====================================================================
# HANDLER CANCEL
# =====================================================================

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Membatalkan proses absensi"""
    await update.message.reply_text(
        "❌ Proses absensi dibatalkan.\n\n"
        "Ketik /datang atau /pulang untuk memulai lagi.",
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END


# =====================================================================
# HANDLER UNTUK INPUT YANG SALAH
# =====================================================================

async def invalid_photo_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler ketika user mengirim selain foto saat diminta foto"""
    await update.message.reply_text(
        "⚠️ Anda harus mengirim FOTO, bukan teks atau file lain.\n\n"
        "Silakan kirim foto selfie/lokasi Anda, atau /cancel untuk membatalkan."
    )
    return WAITING_PHOTO


async def invalid_location_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler ketika user mengirim selain lokasi saat diminta lokasi"""
    await update.message.reply_text(
        "⚠️ Anda harus mengirim LOKASI menggunakan Share Location.\n\n"
        "Silakan kirim lokasi Anda, atau /cancel untuk membatalkan."
    )
    return WAITING_LOCATION


# =====================================================================
# MAIN - SETUP BOT
# =====================================================================

def main():
    """Fungsi utama untuk menjalankan bot"""
    
    # Inisialisasi file Excel
    init_excel_file()
    
    # Buat Application
    application = Application.builder().token(BOT_TOKEN).build()
    
    # ============================================================
    # CONVERSATION HANDLER UNTUK ABSENSI DATANG
    # ============================================================
    datang_conv_handler = ConversationHandler(
        entry_points=[CommandHandler('datang', datang_start)],
        states={
            WAITING_PHOTO: [
                MessageHandler(filters.PHOTO, receive_photo),
                MessageHandler(~filters.PHOTO & ~filters.COMMAND, invalid_photo_input)
            ],
            WAITING_LOCATION: [
                MessageHandler(filters.LOCATION, receive_location),
                MessageHandler(~filters.LOCATION & ~filters.COMMAND, invalid_location_input)
            ],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    
    # ============================================================
    # CONVERSATION HANDLER UNTUK ABSENSI PULANG
    # ============================================================
    pulang_conv_handler = ConversationHandler(
        entry_points=[CommandHandler('pulang', pulang_start)],
        states={
            WAITING_PHOTO: [
                MessageHandler(filters.PHOTO, receive_photo),
                MessageHandler(~filters.PHOTO & ~filters.COMMAND, invalid_photo_input)
            ],
            WAITING_LOCATION: [
                MessageHandler(filters.LOCATION, receive_location),
                MessageHandler(~filters.LOCATION & ~filters.COMMAND, invalid_location_input)
            ],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )
    
    # Tambahkan handlers ke application
    application.add_handler(CommandHandler('start', start_command))
    application.add_handler(CommandHandler('help', help_command))
    application.add_handler(datang_conv_handler)
    application.add_handler(pulang_conv_handler)
    
    # Jalankan bot
    logger.info("🤖 Bot Absensi Telegram dimulai...")
    logger.info(f"📁 File rekap: {EXCEL_FILE}")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == '__main__':
    main()
