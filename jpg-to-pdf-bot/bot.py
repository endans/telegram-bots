import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from PIL import Image
import re
import logging

load_dotenv()

# Setup logging untuk debug
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise ValueError("BOT_TOKEN not set in environment variables.")

# Folder tujuan penyimpanan
SAVE_DIR = os.path.expanduser("~/BALAP")
os.makedirs(SAVE_DIR, exist_ok=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Halo! Ini bot untuk convert foto ke PDF.\n"
        "Cara pakai: Kirim foto dengan caption (opsional) untuk nama file PDF.\n"
        "Contoh: Kirim foto dengan caption 'laporan_harian' → output 'laporan_harian.pdf'.\n"
        "Jika tanpa caption, default 'output.pdf'."
    )

async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Path file PDF di folder BALAP
    filename = os.path.join(SAVE_DIR, "output.pdf")
    # File JPG hanya sementara, simpan di temp lokal, bukan di BALAP
    file_path = "temp.jpg"
    try:
        caption = update.message.caption.strip() if update.message.caption else ""
        if caption:
            clean_caption = re.sub(r'[^\w\s-]', '', caption).replace(' ', '_')
            filename = os.path.join(SAVE_DIR, f"{clean_caption}.pdf")
        else:
            filename = os.path.join(SAVE_DIR, "output.pdf")

        # Download photo ke file sementara (temp.jpg)
        photo = update.message.photo[-1]
        file = await photo.get_file()
        await file.download_to_drive(file_path)

        # Ubah ke PDF di folder BALAP
        image = Image.open(file_path).convert("RGB")
        image.save(filename, "PDF", resolution=100.0)

        # Kirim balik PDF
        await update.message.reply_document(open(filename, "rb"))
        logger.info(f"PDF '{filename}' berhasil dibuat dan dikirim.")

    except Exception as e:
        logger.error(f"Error saat handle photo: {str(e)}")
        await update.message.reply_text(f"Maaf, ada error: {str(e)}. Coba lagi atau cek format gambar.")

    finally:
        # Hapus file sementara JPG (PDF tetap disimpan di ~/BALAP)
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception:
            pass

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Kirim foto untuk di-convert ke PDF. Gunakan /start untuk instruksi."
    )

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.run_polling()

if __name__ == "__main__":
    main()
