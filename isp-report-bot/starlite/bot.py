#!/usr/bin/env python3
import os
import csv
import re
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)
from dotenv import load_dotenv

# XLSX support
try:
    from openpyxl import Workbook, load_workbook
except ImportError:
    raise ImportError("openpyxl is required. Install with: pip install openpyxl")

# =======================
#  CONFIG & LOGGING
# =======================
load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# =======================
#  FOLDER & FILE CONFIG
# =======================
REPORT_DIR = os.path.expanduser("~/Reports")
os.makedirs(REPORT_DIR, exist_ok=True)
CSV_FILE = os.path.join(REPORT_DIR, "ikr_installation_report.csv")  # kept for migration
XLSX_FILE = os.path.join(REPORT_DIR, "ikr_installation_report.xlsx")

# Shared header/order
HEADERS = [
    "Tanggal", "Nama Team", "Nama Teknisi", "Waktu Instalasi",
    "Nama Pelanggan", "ID Pelanggan", "Nomor HP", "Jalan/Gang",
    "Desa/Kelurahan", "RT/RW", "Kecamatan", "Kabupaten/Kota",
    "Type WO", "Status", "Merk ONT", "MAC", "SN", "KODE ODP",
    "PORT", "Kecepatan Internet", "Kabel Precon", "Cable Marker",
    "Cable Ties", "Clamp", "S Clamp", "Isolasi", "Paku Beton",
    "Tikor Pelanggan", "Tikor ODP"
]

# =======================
#  INIT XLSX (and migrate CSV)
# =======================
def init_xlsx():
    """
    Ensure XLSX exists with header row. If CSV exists and XLSX doesn't, migrate CSV -> XLSX.
    """
    if os.path.exists(XLSX_FILE):
        logger.info(f"XLSX already exists at: {XLSX_FILE}")
        return

    # If CSV exists, migrate it
    if os.path.exists(CSV_FILE):
        try:
            wb = Workbook()
            ws = wb.active
            ws.append(HEADERS)
            with open(CSV_FILE, "r", encoding="utf-8") as f:
                reader = csv.reader(f)
                # skip csv header if matches; otherwise include rows
                try:
                    csv_headers = next(reader)
                except StopIteration:
                    csv_headers = []
                # If csv_headers differs, attempt to map; simplest: append remaining rows directly
                for row in reader:
                    # pad/truncate to match header length
                    row_to_write = row[: len(HEADERS)] + [""] * max(0, len(HEADERS) - len(row))
                    ws.append(row_to_write)
            wb.save(XLSX_FILE)
            logger.info(f"Migrated CSV to XLSX at: {XLSX_FILE}")
            return
        except Exception:
            logger.exception("Failed to migrate CSV to XLSX; falling back to creating new XLSX")

    # Otherwise, create a new XLSX with header
    wb = Workbook()
    ws = wb.active
    ws.append(HEADERS)
    wb.save(XLSX_FILE)
    logger.info(f"Created new XLSX at: {XLSX_FILE}")

# =======================
#  PARSING FUNCTION
# =======================
def parse_message(text: str):
    """Parse the IKR installation report format"""
    patterns = {
        "Tanggal": r"Hari,\s*Tanggal\s*:\s*(.+?)(?=\n|$)",
        "Nama Team": r"Nama\s+Team\s*:\s*(.+?)(?=\n|$)",
        "Nama Teknisi": r"Nama\s+Teknisi\s*:\s*(.+?)(?=\n|$)",
        "Waktu Instalasi": r"Waktu\s+Instalasi\s*:\s*(.+?)(?=\n|$)",
        "Nama Pelanggan": r"Nama\s+Pelanggan\s*:\s*(.+?)(?=\n|$)",
        "ID Pelanggan": r"ID\s+Pelanggan\s*:\s*(.+?)(?=\n|$)",
        "Nomor HP": r"Nomor\s+HP\s*:\s*(.+?)(?=\n|$)",
        "Jalan/Gang": r"Jalan/Gang\s*:\s*(.+?)(?=\n|$)",
        "Desa/Kelurahan": r"Desa/Kelurahan\s*:\s*(.+?)(?=\n|$)",
        "RT/RW": r"RT/RW\s*:\s*(.+?)(?=\n|$)",
        "Kecamatan": r"Kecamatan\s*:\s*(.+?)(?=\n|$)",
        "Kabupaten/Kota": r"Kabupaten/Kota\s*:\s*(.+?)(?=\n|$)",
        "Type WO": r"Type\s+WO\s*:\s*(.+?)(?=\n|$)",
        "Status": r"Status\s*:\s*(.+?)(?=\n|$)",
        "Merk ONT": r"Merk\s+ONT\s*:\s*(.+?)(?=\n|$)",
        "MAC": r"MAC\s*:\s*(.+?)(?=\n|$)",
        "SN": r"SN\s*:\s*(.+?)(?=\n|$)",
        "KODE ODP": r"KODE\s+ODP\s*:\s*(.+?)(?=\n|$)",
        "PORT": r"PORT\s*:\s*(.+?)(?=\n|$)",
        "Kecepatan Internet": r"Kecepatan\s+Internet\s*:\s*(.+?)(?=\n|$)",
        "Kabel Precon": r"Kabel\s+Precon\s*:\s*(.+?)(?=\n|$)",
        "Cable Marker": r"Cable\s+Marker\s*:\s*(.+?)(?=\n|$)",
        "Cable Ties": r"Cable\s+Ties\s*:\s*(.+?)(?=\n|$)",
        "Clamp": r"Clamp\s*:\s*(.+?)(?=\n|$)",
        "S Clamp": r"S\s+Clamp\s*:\s*(.+?)(?=\n|$)",
        "Isolasi": r"Isolasi\s*:\s*(.+?)(?=\n|$)",
        "Paku Beton": r"Paku\s+Beton\s*:\s*(.+?)(?=\n|$)",
        "Tikor Pelanggan": r"Tikor\s+Pelanggan\s*:\s*(.+?)(?=\n|$)",
        "Tikor ODP": r"Tikor\s+ODP\s*:\s*(.+?)(?=\n|$)"
    }

    data = {}
    for key, regex in patterns.items():
        match = re.search(regex, text, re.IGNORECASE | re.MULTILINE)
        data[key] = match.group(1).strip() if match else ""

    return data

# =======================
#  DUPLICATE CHECK (XLSX)
# =======================
def check_duplicates(data: dict):
    """
    Returns tuple (id_exists, sn_exists)
    id_exists: True if ID Pelanggan already in XLSX (case-insensitive, trimmed)
    sn_exists: True if SN already in XLSX (case-insensitive, trimmed)
    """
    id_val = (data.get("ID Pelanggan") or "").strip().lower()
    sn_val = (data.get("SN") or "").strip().lower()
    id_exists = False
    sn_exists = False

    if not os.path.exists(XLSX_FILE):
        return False, False

    try:
        wb = load_workbook(XLSX_FILE, read_only=True, data_only=True)
        ws = wb.active
        rows = ws.iter_rows(values_only=True)
        try:
            headers = [h if h is not None else "" for h in next(rows)]
        except StopIteration:
            return False, False

        # find indices for the two columns; if not found, return no-duplicates
        try:
            id_idx = headers.index("ID Pelanggan")
        except ValueError:
            id_idx = None
        try:
            sn_idx = headers.index("SN")
        except ValueError:
            sn_idx = None

        for r in rows:
            if id_idx is not None:
                existing_id = (str(r[id_idx]) if r and id_idx < len(r) and r[id_idx] is not None else "").strip().lower()
                if id_val and existing_id and id_val == existing_id:
                    id_exists = True
            if sn_idx is not None:
                existing_sn = (str(r[sn_idx]) if r and sn_idx < len(r) and r[sn_idx] is not None else "").strip().lower()
                if sn_val and existing_sn and sn_val == existing_sn:
                    sn_exists = True
            if id_exists and sn_exists:
                break
    except Exception:
        logger.exception("Error checking duplicates in XLSX")
    return id_exists, sn_exists

# =======================
#  SAVE TO XLSX
# =======================
def save_to_xlsx(data: dict):
    # Ensure file exists
    if not os.path.exists(XLSX_FILE):
        init_xlsx()

    try:
        wb = load_workbook(XLSX_FILE)
        ws = wb.active
        row = [data.get(h, "") for h in HEADERS]
        ws.append(row)
        wb.save(XLSX_FILE)
    except Exception:
        logger.exception("Failed to save to XLSX")
        raise

# =======================
#  COMMAND: /start
# =======================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Hi! Send installation report with the following format:\n\n"
        "*REPORT INSTALASI BARU IKR*\n"
        "====================\n"
        "Hari, Tanggal: Senin, 12 Januari 2026\n"
        "Nama Team: Satria 1\n"
        "Nama Teknisi: Ade dan Yusrin\n"
        "Waktu Instalasi: 15.00-15.45\n"
        "====================\n"
        "Nama Pelanggan: Agus Suprihno\n"
        "ID Pelanggan: T8973\n"
        "Nomor HP: 081277727335\n"
        "...(and so on)\n\n"
        "The bot will automatically parse and save it to XLSX.\n\n"
        "To download the Excel file, use /download (or /getxlsx)."
    )

# =======================
#  COMMAND: /status
# =======================
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Show current XLSX file location and row count"""
    if os.path.exists(XLSX_FILE):
        try:
            wb = load_workbook(XLSX_FILE, read_only=True, data_only=True)
            ws = wb.active
            row_count = 0
            for _ in ws.iter_rows(min_row=2, values_only=True):
                row_count += 1
            await update.message.reply_text(
                f"📊 Status:\n"
                f"📁 File: `{XLSX_FILE}`\n"
                f"📝 Total records: {row_count}",
                parse_mode="Markdown"
            )
        except Exception:
            logger.exception("Failed to read XLSX for status")
            await update.message.reply_text("⚠️ Gagal membaca file XLSX.")
    else:
        await update.message.reply_text("⚠️ Tidak ada file XLSX. Kirim laporan instalasi terlebih dahulu.")

# =======================
#  COMMAND: /download (SEND XLSX)
# =======================
async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Send the XLSX file as a document so users can download it"""
    if os.path.exists(XLSX_FILE):
        try:
            # Open file in binary mode and send as document
            with open(XLSX_FILE, "rb") as f:
                await update.message.reply_document(document=f, filename=os.path.basename(XLSX_FILE))
        except Exception:
            logger.exception("Failed to send XLSX file")
            await update.message.reply_text("❌ Gagal mengirim file. Coba lagi nanti.")
    else:
        await update.message.reply_text("⚠️ Tidak ada file XLSX. Kirim laporan instalasi terlebih dahulu.")

# =======================
#  HANDLE TEXT MESSAGE
# =======================
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text

    # Check if message contains the report header
    if "REPORT INSTALASI" not in text.upper():
        await update.message.reply_text(
            "⚠️ Message doesn't appear to be an installation report.\n"
            "Please send a message starting with '*REPORT INSTALASI BARU IKR*'"
        )
        return

    data = parse_message(text)

    # Define required fields (most important ones)
    required_fields = [
        "Tanggal", "Nama Pelanggan", "ID Pelanggan",
        "MAC", "SN", "Status"
    ]

    missing = [field for field in required_fields if not data.get(field)]

    if missing:
        await update.message.reply_text(
            f"⚠️ Incomplete report. Missing required fields:\n"
            f"{', '.join(missing)}\n\n"
            f"Please check your message format."
        )
        return

    # Check duplicates (ID Pelanggan and SN) before saving
    id_exists, sn_exists = check_duplicates(data)
    if id_exists or sn_exists:
        reasons = []
        if id_exists:
            reasons.append("ID Pelanggan sudah ada")
        if sn_exists:
            reasons.append("SN sudah ada")
        await update.message.reply_text(
            f"⛔ Laporan ditolak: {', '.join(reasons)} di file.\n"
            f"Jika ini bukan duplikat, periksa kembali ID atau SN atau hubungi admin."
        )
        return

    # If no duplicates, save
    try:
        save_to_xlsx(data)
        await update.message.reply_text(
            f"✅ Installation report saved successfully!\n\n"
            f"📋 Summary:\n"
            f"• Pelanggan: {data['Nama Pelanggan']}\n"
            f"• ID: {data['ID Pelanggan']}\n"
            f"• Status: {data['Status']}\n"
            f"• Lokasi: {data['Kecamatan']}, {data['Kabupaten/Kota']}\n\n"
            f"📁 Saved to: `{XLSX_FILE}`",
            parse_mode="Markdown"
        )
    except Exception:
        await update.message.reply_text("❌ Gagal menyimpan laporan. Cek log server.")

# =======================
#  MAIN FUNCTION
# =======================
def main():
    init_xlsx()
    app = Application.builder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("download", download))
    app.add_handler(CommandHandler("getxlsx", download))  # alias
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print(f"🤖 Bot is running...")
    print(f"📁 XLSX File: {XLSX_FILE}")
    app.run_polling()

if __name__ == "__main__":
    main()
