#!/usr/bin/env python3
"""
Asianet installation report bot (single-file).
- Flexible regex-based parser tuned to the sample report you provided.
- Saves parsed reports to CSV (dedupe by Customer ID).
- Basic Telegram bot commands: /start, inline menu (count, download, delete, clear, help).
"""

import os
import re
import csv
import logging
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

# Load env
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# Files / constants
REPORTS_DIR = os.path.expanduser("~/Reports")
CSV_FILE = os.path.join(REPORTS_DIR, "Asianet_Reports.csv")
os.makedirs(REPORTS_DIR, exist_ok=True)

CSV_HEADERS = [
    "Date",
    "Nama Teknisi",
    "Customer ID",
    "Customer Name",
    "Jenis ONT",
    "SN",
    "MAC",
    "Cable Precon",
    "Raw Report",
    "Timestamp",
]


class AsianetParser:
    """
    Flexible parser using permissive regex patterns and normalization helpers.
    Designed to handle variations of the sample report.
    """

    def __init__(self):
        # Patterns are intentionally permissive and use DOTALL to capture blocks.
        # We capture groups robustly and normalize after extraction.
        self.patterns = {
            # HARI/TANGGAL: 2/09/25  or 02/09/2025  etc.
            "date": r"(?:HARI\s*\/\s*TANGGAL|HARI\s*\/TANGGAL|HARI\s*TANGGAL)\s*[:\-]?\s*([0-9]{1,2}[\/\-][0-9]{1,2}[\/\-][0-9]{2,4})",
            # NAMA TEKNISI: followed by lines with "- NAME" or single-line name(s)
            "nama_teknisi": r"NAMA\s+TEKNISI\s*[:\-]?\s*(.*?)(?=\n\S.*?:|\n={3,}|\nPELANGGAN|\nNO\s+WO|\nTYPE\s+WO|\n$)",
            # PELANGGAN ID : 11768137
            "customer_id": r"(?:PELANGGAN\s*ID|ID\s*PELANGGAN|ID\s*Pelanggan)\s*[:\-]?\s*(\d{4,20})",
            # NAMA PELANGGAN : text until newline
            "customer_name": r"NAMA\s+PELANGGAN\s*[:\-]?\s*([^\n\r]+)",
            # JENIS ONT : NOKIA-1254-B
            "jenis_ont": r"JENIS\s*ONT\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-\s\/]{0,40})",
            # SN : ALCLB4226CE1  (allow variable length but trim)
            "sn": r"\bSN\s*[:\-]?\s*([A-Z0-9\-]{4,32})",
            # MAC : ECA2A0E52180  (accept separators)
            "mac": r"\bMAC(?:\s*ID)?\s*[:\-]?\s*([A-F0-9\:\.\-]{8,20})",
            # CABLE PRECON : 200 m  (capture rest of line)
            "cable_precon": r"CABLE\s*PRECON\s*[:\-]?\s*([^\n\r]+)",
            # Optional: capture NO WO
            "no_wo": r"(?:NO\s*WO|NO\.)\s*[:\-]?\s*([A-Z0-9\-]+)",
        }

        # Order of precedence when normalizing: preferred fields to validate
        self.preferred = ["date", "nama_teknisi", "customer_id", "customer_name", "jenis_ont", "sn", "mac", "cable_precon"]

    def _try_parse_date(self, raw):
        raw = raw.strip()
        # try common formats
        candidates = ["%d/%m/%y", "%d/%m/%Y", "%d-%m-%y", "%d-%m-%Y", "%d/%m/%y", "%d/%m/%Y"]
        for fmt in candidates:
            try:
                d = datetime.strptime(raw, fmt)
                return d.strftime("%d-%m-%Y")
            except Exception:
                continue
        # fallback: try to zero-pad dd/mm/yy style like "2/09/25"
        m = re.match(r"^(\d{1,2})[\/\-](\d{1,2})[\/\-](\d{2})$", raw)
        if m:
            dd, mm, yy = m.groups()
            year = 2000 + int(yy)
            try:
                dt = datetime(year, int(mm), int(dd))
                return dt.strftime("%d-%m-%Y")
            except Exception:
                pass
        # if not parsable return original trimmed
        return raw

    def _normalize_mac(self, raw):
        if not raw:
            return ""
        # remove common separators and non-hex characters
        cleaned = re.sub(r"[^A-Fa-f0-9]", "", raw)
        cleaned = cleaned.upper()
        return cleaned

    def _normalize_sn(self, raw):
        if not raw:
            return ""
        return re.sub(r"\s+", "", raw).upper()

    def _normalize_technicians(self, raw_block):
        """
        Input block may contain:
        "- ANGGI\n- FAJAR" or "ANGGI, FAJAR" or mixed.
        Return joined string "ANGGI / FAJAR" (uppercase).
        """
        if not raw_block:
            return ""
        # split lines, remove bullets and empty lines
        lines = []
        for ln in raw_block.splitlines():
            ln = ln.strip()
            # remove leading bullets
            ln = re.sub(r'^[\-\u2022\*\s]+', "", ln)
            if not ln:
                continue
            # also if the line contains ":" (maybe it's a header), skip
            if re.match(r"^[A-Za-z ]+\s*[:\-]?$", ln) and len(ln.split()) <= 3:
                # might be stray header, keep but trimmed
                pass
            # split if multiple names separated by comma or slash
            parts = re.split(r"[,\/;]+", ln)
            for p in parts:
                p = p.strip()
                if p:
                    lines.append(p.upper())
        # dedupe while preserving order
        seen = set()
        out = []
        for name in lines:
            if name not in seen:
                seen.add(name)
                out.append(name)
        return " / ".join(out)

    def extract(self, text):
        """
        Returns dict with fields (possibly empty strings if not found):
        date, nama_teknisi, customer_id, customer_name, jenis_ont, sn, mac, cable_precon, no_wo
        """
        t = text if isinstance(text, str) else ""
        # Normalize common unicode spaces
        t = t.replace("\u00A0", " ")
        extracted = {}
        for key, pattern in self.patterns.items():
            m = re.search(pattern, t, flags=re.IGNORECASE | re.DOTALL | re.MULTILINE)
            if m:
                extracted[key] = m.group(1).strip()
            else:
                extracted[key] = ""

        # Post-normalization
        if extracted.get("date"):
            extracted["date"] = self._try_parse_date(extracted["date"])
        else:
            # fallback: find any date-like near top of file
            m = re.search(r"(^|\n)\s*([0-9]{1,2}[\/\-][0-9]{1,2}[\/\-][0-9]{2,4})", t)
            if m:
                extracted["date"] = self._try_parse_date(m.group(2).strip())

        extracted["mac"] = self._normalize_mac(extracted.get("mac", ""))
        extracted["sn"] = self._normalize_sn(extracted.get("sn", ""))

        # technician block normalization: try to find the block after NAMA TEKNISI if not captured well
        tech_raw = extracted.get("nama_teknisi", "")
        if not tech_raw:
            # look for "NAMA TEKNISI" and capture following 6-12 lines max
            m2 = re.search(r"NAMA\s+TEKNISI\s*[:\-]?\s*(?:\n\s*)([\s\S]{0,300}?)\n\s*\n", t, flags=re.IGNORECASE)
            if m2:
                tech_raw = m2.group(1).strip()
        extracted["nama_teknisi"] = self._normalize_technicians(tech_raw)

        # cable precon: trim
        if extracted.get("cable_precon"):
            extracted["cable_precon"] = extracted["cable_precon"].strip()

        # customer name cleanup
        if extracted.get("customer_name"):
            extracted["customer_name"] = re.sub(r"\s+", " ", extracted["customer_name"]).strip()

        # ensure customer id is just digits
        if extracted.get("customer_id"):
            extracted["customer_id"] = re.sub(r"[^\d]", "", extracted["customer_id"])

        # final return (include raw body for reference)
        extracted["raw"] = text.strip()
        return extracted

    def validate(self, data):
        """
        Return list of validation errors; empty list if OK.
        We are permissive: only require minimal fields.
        """
        errors = []
        if not data.get("customer_id"):
            errors.append("Customer ID is required")
        if not data.get("customer_name"):
            errors.append("Customer Name is required")
        if not data.get("nama_teknisi"):
            errors.append("Nama Teknisi is required")
        # SN and MAC are helpful but not mandatory; warn if missing
        if not data.get("sn"):
            errors.append("SN not found")
        if not data.get("mac"):
            errors.append("MAC not found")
        if not data.get("cable_precon"):
            errors.append("Cable Precon not found")
        return errors


class AsianetDB:
    def __init__(self, csv_file=CSV_FILE):
        self.csv_file = csv_file
        self._init_csv()

    def _init_csv(self):
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(CSV_HEADERS)

    def customer_exists(self, customer_id):
        if not customer_id:
            return False
        if not os.path.exists(self.csv_file):
            return False
        with open(self.csv_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("Customer ID", "").strip() == customer_id.strip():
                    return True
        return False

    def add(self, data):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(self.csv_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                [
                    data.get("date", ""),
                    data.get("nama_teknisi", ""),
                    data.get("customer_id", ""),
                    data.get("customer_name", ""),
                    data.get("jenis_ont", ""),
                    data.get("sn", "").upper(),
                    data.get("mac", "").upper(),
                    data.get("cable_precon", ""),
                    data.get("raw", ""),
                    timestamp,
                ]
            )

    def count(self):
        if not os.path.exists(self.csv_file):
            return 0
        with open(self.csv_file, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)
            return sum(1 for _ in reader)

    def delete_by_customer(self, customer_id):
        if not os.path.exists(self.csv_file):
            return False
        rows = []
        deleted = False
        with open(self.csv_file, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            headers = next(reader)
            rows.append(headers)
            for r in reader:
                if len(r) > 2 and r[2].strip() == customer_id.strip():
                    deleted = True
                    continue
                rows.append(r)
        if deleted:
            with open(self.csv_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerows(rows)
        return deleted

    def clear_all(self):
        with open(self.csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(CSV_HEADERS)


# instantiate parser & db
parser = AsianetParser()
db = AsianetDB(CSV_FILE)


def get_main_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("📊 Count Reports", callback_data="count"),
            InlineKeyboardButton("📥 Download CSV", callback_data="download"),
        ],
        [
            InlineKeyboardButton("🗑️ Delete by Customer ID", callback_data="delete"),
            InlineKeyboardButton("🧹 Clear All", callback_data="clear"),
        ],
        [InlineKeyboardButton("❓ Help", callback_data="help")],
    ]
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🤖 Asianet Installation Report Bot\n\n"
        "Kirimkan laporan instalasi sebagai satu pesan (teks). Bot akan mengekstrak data penting."
    )
    await update.message.reply_text(text, reply_markup=get_main_keyboard())


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "count":
        c = db.count()
        await query.edit_message_text(f"📊 Total laporan: {c}", reply_markup=get_main_keyboard())

    elif data == "download":
        if os.path.exists(CSV_FILE) and db.count() > 0:
            await query.edit_message_text("📥 Menyiapkan CSV...")
            with open(CSV_FILE, "rb") as f:
                await context.bot.send_document(
                    chat_id=query.message.chat_id,
                    document=f,
                    filename=f"asianet_reports_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    caption="📊 Asianet reports",
                )
        else:
            await query.edit_message_text("❌ Tidak ada laporan untuk didownload.", reply_markup=get_main_keyboard())

    elif data == "delete":
        await query.edit_message_text("Kirimkan Customer ID yang ingin dihapus.", reply_markup=get_main_keyboard())
        context.user_data["waiting_delete"] = True

    elif data == "clear":
        await query.edit_message_text(
            "⚠️ Hapus semua laporan? Konfirmasi:",
            reply_markup=InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton("✅ Ya, hapus semua", callback_data="confirm_clear"),
                        InlineKeyboardButton("❌ Batal", callback_data="cancel"),
                    ]
                ]
            ),
        )

    elif data == "confirm_clear":
        db.clear_all()
        await query.edit_message_text("✅ Semua laporan dihapus.", reply_markup=get_main_keyboard())

    elif data == "cancel":
        await query.edit_message_text("Dibatalkan.", reply_markup=get_main_keyboard())

    elif data == "help":
        help_text = (
            "Format yang dikenali (contoh):\n\n"
            "HARI/TANGGAL: 2/09/25\n"
            "NAMA TEKNISI :\n- ANGGI\n- FAJAR\nPELANGGAN ID : 11768137\nNAMA PELANGGAN : ISCHAK SURYO NUGROHO\nJENIS ONT : NOKIA-1254-B\nSN : ALCLB4226CE1\nMAC : ECA2A0E52180\nCABLE PRECON : 200 m\n\nDuplikat dicek berdasarkan Customer ID."
        )
        await query.edit_message_text(help_text, reply_markup=get_main_keyboard())


async def message_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text or ""
    # If waiting for deletion, treat incoming text as id to delete
    if context.user_data.get("waiting_delete"):
        context.user_data["waiting_delete"] = False
        cid = re.sub(r"[^\d]", "", text.strip())
        if not cid:
            await update.message.reply_text("ID Pelanggan tidak valid.", reply_markup=get_main_keyboard())
            return
        if db.delete_by_customer(cid):
            await update.message.reply_text(f"✅ Laporan dengan Customer ID {cid} dihapus.", reply_markup=get_main_keyboard())
        else:
            await update.message.reply_text(f"❌ Tidak ditemukan laporan dengan Customer ID {cid}.", reply_markup=get_main_keyboard())
        return

    # Parse incoming message
    try:
        extracted = parser.extract(text)
        errors = parser.validate(extracted)
        if errors:
            # show helpful message but still display parsed results so user can see what was found
            err_msg = "❌ Parsing - ditemukan kekurangan:\n" + "\n".join(f"- {e}" for e in errors)
            # show parsed partial values
            parsed_preview = (
                f"\n\nParsed (partial):\n"
                f"• Date: {extracted.get('date','')}\n"
                f"• Teknis: {extracted.get('nama_teknisi','')}\n"
                f"• Customer ID: {extracted.get('customer_id','')}\n"
                f"• Nama: {extracted.get('customer_name','')}\n"
                f"• JENIS ONT: {extracted.get('jenis_ont','')}\n"
                f"• SN: {extracted.get('sn','')}\n"
                f"• MAC: {extracted.get('mac','')}\n"
                f"• Cable Precon: {extracted.get('cable_precon','')}\n"
            )
            await update.message.reply_text(err_msg + parsed_preview + "\n\nPerbaiki laporan atau kirim seperti contoh.", reply_markup=get_main_keyboard())
            return

        # Duplicate check by Customer ID
        cid = extracted.get("customer_id", "")
        if db.customer_exists(cid):
            await update.message.reply_text(f"❌ Duplikat: Customer ID {cid} sudah ada.", reply_markup=get_main_keyboard())
            return

        # Save
        db.add(extracted)

        # Confirmation summary
        summary = (
            "✅ Laporan tersimpan\n\n"
            f"• Date: {extracted.get('date','')}\n"
            f"• Teknisi: {extracted.get('nama_teknisi','')}\n"
            f"• Customer ID: {extracted.get('customer_id','')}\n"
            f"• Nama Pelanggan: {extracted.get('customer_name','')}\n"
            f"• Jenis ONT: {extracted.get('jenis_ont','')}\n"
            f"• SN: {extracted.get('sn','')}\n"
            f"• MAC: {extracted.get('mac','')}\n"
            f"• Cable Precon: {extracted.get('cable_precon','')}\n\n"
            f"📊 Total laporan: {db.count()}"
        )
        await update.message.reply_text(summary, reply_markup=get_main_keyboard())

    except Exception as e:
        logger.exception("Error processing message")
        await update.message.reply_text("❌ Terjadi error saat memproses laporan.", reply_markup=get_main_keyboard())


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN not set in environment (.env with BOT_TOKEN=<token>)")
    application = Application.builder().token(BOT_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(callback_handler))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, message_handler))
    logger.info("Starting Asianet bot...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()