#!/usr/bin/env python3

import os
import csv
import re
import logging
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Constants
REPORTS_DIR = os.path.expanduser('~/Reports')
CSV_FILE = os.path.join(REPORTS_DIR, 'Oxy_Reports.csv')
BOT_TOKEN = os.getenv('BOT_TOKEN')

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN not found in environment variables")

# Ensure reports directory exists
os.makedirs(REPORTS_DIR, exist_ok=True)

# Updated CSV headers to include new fields
CSV_HEADERS = ['Date', 'WO No', 'Customer ID', 'Customer Name', 'Address', 'SN', 'MAC', 'Cable Precon', 'Team', 'Timestamp']

class ReportParser:
    def __init__(self):
        # Updated regex patterns for the new format (case-insensitive; use DOTALL for multiline captures)
        self.patterns = {
            # Date pattern - accept dd-MM-YYYY or dd-MMM-YYYY (e.g., 11-AUG-2025 or 02-08-2025)
            'date': r'(?:JADWAL\s+VISIT|JADWAL)\s*[:=]\s*([0-9]{1,2}-[A-Z]{3,3}-[0-9]{4}|[0-9]{1,2}-[0-9]{1,2}-[0-9]{4})|(?:SENIN|SELASA|RABU|KAMIS|JUMAT|SABTU|MINGGU),?\s*([0-9]{1,2}-[0-9]{1,2}-[0-9]{4})',

            # WO Number pattern - handle "No. WO :" and previous "WO. NO :"
            'wo_no': r'(?:No\.\s*WO|WO(?:\.?\s*NO|\b))\s*[:=]\s*([A-Z0-9\-]+)',

            # Customer ID pattern - either "ID Customer" or "ID. CST"
            'customer_id': r'(?:ID\s*Customer|ID\.?\s*CST|ID)\s*[:=]\s*(\d+)',

            # Customer Name pattern - handle "Nama Customer" and variations
            'customer_name': r'(?:Nama(?:\s*Customer|\s*CST)?|NAMA)\s*[:=]\s*([A-Z0-9\s\.\,\-\'_/]+?)(?=\n\s*Alamat|\n\s*ALAMAT|\n\s*Rt\/Rw|\n\s*RT\/RW|\n\s*TIKOR|\n\s*$)',

            # Address pattern - captures everything until Rt/Rw, Tikor, Paket Internet or next section
            'address': r'(?:Alamat(?:\s*Customer)?|ALAMAT)\s*[:=]\s*(.+?)(?=\n\s*Rt\/Rw|\n\s*RT\/RW|\n\s*TIKOR|\n\s*Paket\s+Internet|\n\s*Paket\s+INTERNET|\n\s*ONT|\n\s*MATERIAL|\n\s*$)',

            # SN pattern - in ONT section
            'sn': r'\bSN\s*[:=]\s*([A-Z0-9]{12,16})',

            # MAC pattern - in ONT section (12 hex characters)
            'mac': r'\bMAC\s*[:=]\s*([A-F0-9]{12})',

            # Cable Precon pattern - looks for cable precon with measurement and brand
            'cable_precon': r'CABLE\s*PRECON(?:\/MERK)?\s*[:=]\s*([^\n]+)',

            # Team pattern - capture block under "Nama IKR" until IKR Partner/Leader Partner or blank line
            'team': r'(?:Nama\s+IKR|NAMA\s+IKR)\s*[:=]\s*(.*?)(?=\n\s*IKR\s+Partner|\n\s*Leader\s+Partner|\n\s*$)'
        }

    def _normalize_date(self, raw_date):
        """Try to parse various date formats and return DD-MM-YYYY, or return original if not parsable"""
        raw = raw_date.strip()
        # Try several formats
        candidates = ['%d-%m-%Y', '%d-%b-%Y', '%d-%B-%Y']
        for fmt in candidates:
            try:
                dt = datetime.strptime(raw, fmt)
                return dt.strftime('%d-%m-%Y')
            except Exception:
                continue
        # Fallback: return raw
        return raw

    def extract_data(self, text):
        """Extract data from text using regex patterns"""
        text = text.strip()
        extracted = {}

        for field, pattern in self.patterns.items():
            match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE | re.DOTALL)
            if match:
                # If pattern used alternation with multiple capture groups, pick the first non-empty group
                groups = [g for g in match.groups() if g is not None]
                value = groups[0].strip() if groups else match.group(1).strip()
                if field == 'customer_name':
                    # Clean up customer name
                    value = ' '.join(value.split())
                    value = value.title()
                elif field == 'address':
                    # Clean up address - remove extra whitespace and newlines, title case
                    value = ' '.join(value.split())
                    value = value.title()
                elif field == 'team':
                    # Team may be a list with lines starting with '-' or a single-line with slashes
                    lines = [ln.strip() for ln in re.split(r'[\r\n]+', value) if ln.strip()]
                    members = []
                    for ln in lines:
                        # remove list markers like '-' or bullet characters
                        ln = re.sub(r'^[\-\u2022\•\s]+', '', ln).strip()
                        # split if the line contains separators
                        parts = re.split(r'[\/,;]+', ln)
                        for p in parts:
                            p = p.strip()
                            if p:
                                members.append(p.upper())
                    # join with ' / '
                    value = ' / '.join(members)
                elif field == 'cable_precon':
                    value = ' '.join(value.split())
                elif field == 'date':
                    value = self._normalize_date(value)
                extracted[field] = value
            else:
                extracted[field] = ''

        return extracted

    def validate_data(self, data):
        """Validate extracted data format"""
        errors = []

        # Validate Date
        if not data.get('date'):
            errors.append("Date is required")
        elif not re.match(r'^\d{1,2}-\d{1,2}-\d{4}$', data['date']):
            errors.append("Date must be in format DD-MM-YYYY (parsed from source date)")

        # Validate WO Number
        if not data.get('wo_no'):
            errors.append("WO Number is required")

        # Validate Customer ID (must be numeric)
        if not data.get('customer_id'):
            errors.append("Customer ID is required")
        elif not re.match(r'^\d+$', data['customer_id']):
            errors.append("Customer ID must be numeric")

        # Validate Customer Name
        if not data.get('customer_name'):
            errors.append("Customer Name is required")

        # Validate Address
        if not data.get('address'):
            errors.append("Address is required")

        # Validate SN (12-16 alphanumeric characters)
        if not data.get('sn'):
            errors.append("SN is required")
        elif not re.match(r'^[A-Z0-9]{12,16}$', data['sn'].upper()):
            errors.append("SN must be 12-16 alphanumeric characters")

        # Validate MAC (12 hexadecimal characters)
        if not data.get('mac'):
            errors.append("MAC is required")
        elif not re.match(r'^[A-F0-9]{12}$', data['mac'].upper()):
            errors.append("MAC must be 12 hexadecimal characters")

        # Validate Cable Precon
        if not data.get('cable_precon'):
            errors.append("Cable Precon is required")

        # Validate Team
        if not data.get('team'):
            errors.append("Team is required")

        return errors

class ReportDatabase:
    def __init__(self, csv_file):
        self.csv_file = csv_file
        self._initialize_csv()

    def _initialize_csv(self):
        """Initialize CSV file with headers if it doesn't exist"""
        if not os.path.exists(self.csv_file):
            with open(self.csv_file, 'w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(CSV_HEADERS)

    def wo_exists(self, wo_no):
        """Check if WO number already exists (legacy)"""
        if not os.path.exists(self.csv_file):
            return False

        with open(self.csv_file, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row['WO No'] == wo_no:
                    return True
        return False

    def customer_exists(self, customer_id):
        """Check if Customer ID already exists"""
        if not os.path.exists(self.csv_file):
            return False

        with open(self.csv_file, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            for row in reader:
                if row.get('Customer ID', '').strip() == customer_id.strip():
                    return True
        return False

    def add_report(self, data):
        """Add a new report to the database"""
        timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

        with open(self.csv_file, 'a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow([
                data['date'],
                data['wo_no'],
                data['customer_id'],
                data['customer_name'],
                data['address'],
                data['sn'].upper(),
                data['mac'].upper(),
                data['cable_precon'],
                data['team'],
                timestamp
            ])

    def get_report_count(self):
        """Get the total number of reports"""
        if not os.path.exists(self.csv_file):
            return 0

        with open(self.csv_file, 'r', encoding='utf-8') as file:
            reader = csv.reader(file)
            next(reader, None)  # Skip header
            return sum(1 for row in reader)

    def delete_report(self, wo_no):
        """Delete a report by WO number"""
        if not os.path.exists(self.csv_file):
            return False

        rows = []
        deleted = False

        with open(self.csv_file, 'r', encoding='utf-8') as file:
            reader = csv.reader(file)
            headers = next(reader)
            rows.append(headers)

            for row in reader:
                if row[1] != wo_no:  # WO No is second column
                    rows.append(row)
                else:
                    deleted = True

        if deleted:
            with open(self.csv_file, 'w', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerows(rows)

        return deleted

    def clear_all_reports(self):
        """Clear all reports from the database"""
        with open(self.csv_file, 'w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(CSV_HEADERS)

# Initialize parser and database
parser = ReportParser()
db = ReportDatabase(CSV_FILE)

def get_main_keyboard():
    """Create the main command keyboard"""
    keyboard = [
        [InlineKeyboardButton("📊 Count Reports", callback_data="count"),
         InlineKeyboardButton("📥 Download CSV", callback_data="download")],
        [InlineKeyboardButton("🗑️ Delete Report", callback_data="delete"),
         InlineKeyboardButton("🧹 Clear All", callback_data="clear")],
        [InlineKeyboardButton("❓ Help", callback_data="help")]
    ]
    return InlineKeyboardMarkup(keyboard)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    welcome_message = (
        "🤖 **WiFi Installation Report Bot**\n\n"
        "Welcome! I can help you manage WiFi installation reports.\n\n"
        "📝 **How to use:**\n"
        "• Send me installation reports as text messages\n"
        "• Use the buttons below for various commands\n"
        "• I'll automatically extract and save important data\n\n"
        "Use the buttons below to get started!"
    )

    await update.message.reply_text(
        welcome_message,
        parse_mode='Markdown',
        reply_markup=get_main_keyboard()
    )

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle button callbacks"""
    query = update.callback_query
    await query.answer()

    if query.data == "count":
        count = db.get_report_count()
        await query.edit_message_text(
            f"📊 **Report Count**\n\nTotal reports in database: **{count}**",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back")
            ]])
        )

    elif query.data == "download":
        if os.path.exists(CSV_FILE) and db.get_report_count() > 0:
            await query.edit_message_text(
                "📥 **Download CSV**\n\nPreparing your CSV file...",
                parse_mode='Markdown'
            )
            with open(CSV_FILE, 'rb') as file:
                await context.bot.send_document(
                    chat_id=query.message.chat_id,
                    document=file,
                    filename=f"wifi_reports_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    caption="📊 Your WiFi installation reports"
                )
        else:
            await query.edit_message_text(
                "📥 **Download CSV**\n\n❌ No reports available to download.",
                parse_mode='Markdown',
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 Back to Menu", callback_data="back")
                ]])
            )

    elif query.data == "delete":
        await query.edit_message_text(
            "🗑️ **Delete Report**\n\nPlease send the WO Number of the report you want to delete.",
            parse_mode='Markdown',
            reply_markup=get_main_keyboard()
        )
        context.user_data['waiting_for_delete'] = True

    elif query.data == "clear":
        await query.edit_message_text(
            "🧹 **Clear All Reports**\n\n⚠️ This will delete ALL reports from the database.\nAre you sure?",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("✅ Yes, Clear All", callback_data="confirm_clear"),
                 InlineKeyboardButton("❌ Cancel", callback_data="back")]
            ])
        )

    elif query.data == "confirm_clear":
        db.clear_all_reports()
        await query.edit_message_text(
            "🧹 **Clear All Reports**\n\n✅ All reports have been cleared from the database.",
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back")
            ]])
        )

    elif query.data == "help":
        help_message = (
            "❓ **Help - Report Format**\n\n"
            "📝 **Required Information:**\n"
            "• **Date**: Format like 11-AUG-2025 or 02-08-2025\n"
            "• **WO No**: Work Order number (e.g., WO-01082025-2617485)\n"
            "• **Customer ID**: Numeric ID (e.g., 21413379)\n"
            "• **Customer Name**: Full name\n"
            "• **Address**: Complete address\n"
            "• **SN**: 12-16 characters (e.g., 48575443F8765EB2)\n"
            "• **MAC**: 12 hex characters (e.g., 8C83E80F6E40)\n"
            "• **Cable Precon**: Format like 125M/ DT FIBER\n"
            "• **Team**: Team members (e.g., ADIT / ARIF or lines starting with '-')\n\n"
            "📋 **Example Report:**\n"
            "```\n"
            "Report Installation FTTH IKR Oxygen.id\n"
            "No. WO :  WO-11082025-2633683\n"
            "Jadwal Visit : 11-AUG-2025\n"
            "ID Customer : 21314305\n"
            "Nama Customer : YENI TUGIASTUTI\n"
            "Alamat Customer : Arcawinangun No 54 RT 06 RW 02 Kelurahan ARCAWINANGUN ...\n"
            "SN : 48575443F8763DB2\n"
            "MAC : 8C83E80F6C0F\n"
            "CABLE PRECON/MERK : 300M/DMS FIBERART\n"
            "Nama IKR :\n- ADIT\n- ARIF\n"
            "```\n\n"
            "💡 **Tips:**\n"
            "• Send the complete report as one message\n"
            "• All fields are required\n"
            "• Duplicate detection is done by Customer ID"
        )
        await query.edit_message_text(
            help_message,
            parse_mode='Markdown',
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 Back to Menu", callback_data="back")
            ]])
        )

    elif query.data == "back":
        await query.edit_message_text(
            "🤖 **WiFi Installation Report Bot**\n\nChoose an option:",
            parse_mode='Markdown',
            reply_markup=get_main_keyboard()
        )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle text messages"""
    text = update.message.text

    # Check if waiting for delete confirmation
    if context.user_data.get('waiting_for_delete'):
        context.user_data['waiting_for_delete'] = False

        wo_no = text.strip()
        if db.delete_report(wo_no):
            await update.message.reply_text(
                f"✅ Report with WO Number {wo_no} has been deleted.",
                reply_markup=get_main_keyboard()
            )
        else:
            await update.message.reply_text(
                f"❌ No report found with WO Number {wo_no}.",
                reply_markup=get_main_keyboard()
            )
        return

    # Process as installation report
    try:
        # Extract data from message
        extracted_data = parser.extract_data(text)

        # Validate extracted data
        validation_errors = parser.validate_data(extracted_data)

        if validation_errors:
            error_message = (
                "❌ **Parsing Failed**\n\n"
                "The following errors were found:\n\n"
            )
            for i, error in enumerate(validation_errors, 1):
                error_message += f"{i}. {error}\n"

            error_message += ("\n💡 Use the Help button to see the correct format.")

            await update.message.reply_text(
                error_message,
                parse_mode='Markdown',
                reply_markup=get_main_keyboard()
            )
            return

        # Check for duplicate by Customer ID (changed behavior)
        if db.customer_exists(extracted_data['customer_id']):
            await update.message.reply_text(
                f"❌ **Duplicate Entry**\n\n"
                f"A report with Customer ID {extracted_data['customer_id']} already exists.",
                parse_mode='Markdown',
                reply_markup=get_main_keyboard()
            )
            return

        # Save to database
        db.add_report(extracted_data)

        # Send confirmation with summary
        summary = (
            "✅ **Report Saved Successfully**\n\n"
            "📋 **Summary:**\n"
            f"• **Date**: {extracted_data['date']}\n"
            f"• **WO No**: {extracted_data['wo_no']}\n"
            f"• **Customer ID**: {extracted_data['customer_id']}\n"
            f"• **Customer**: {extracted_data['customer_name']}\n"
            f"• **SN**: {extracted_data['sn'].upper()}\n"
            f"• **MAC**: {extracted_data['mac'].upper()}\n"
            f"• **Cable Precon**: {extracted_data['cable_precon']}\n"
            f"• **Team**: {extracted_data['team']}\n\n"
            f"📊 **Total Reports**: {db.get_report_count()}"
        )

        await update.message.reply_text(
            summary,
            parse_mode='Markdown',
            reply_markup=get_main_keyboard()
        )

    except Exception as e:
        logger.error(f"Error processing message: {e}")
        await update.message.reply_text(
            "❌ **Error**\n\nAn error occurred while processing your report. Please check the format and try again.",
            parse_mode='Markdown',
            reply_markup=get_main_keyboard()
        )

def main():
    """Run the bot"""
    if not BOT_TOKEN:
        print("Error: BOT_TOKEN not found in environment variables")
        return

    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CallbackQueryHandler(handle_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Run the bot
    print("🤖 WiFi Report Bot is starting...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()