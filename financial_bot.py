"""
Financial Tracker Telegram Bot
Hybrid Mode: /input (Interactive) + /quick (Natural Text)
Integration: Telegram → Zapier → Google Sheets

Author: Financial Automation System
Date: 2024
"""

import logging
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters,
)
import requests
from datetime import datetime
import re

# ============================================================================
# CONFIGURATION
# ============================================================================

# Bot Token (dari BotFather)
BOT_TOKEN = "YOUR_BOT_TOKEN_HERE"

# Zapier Webhook URL (dari Zapier setup)
ZAPIER_WEBHOOK_URL = "https://hooks.zapier.com/hooks/catch/YOUR_ZAPIER_ID/YOUR_ZAPIER_TOKEN/"

# Logging setup
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ============================================================================
# DATA DEFINITIONS
# ============================================================================

# Income & Expense Categories
INCOME_CATEGORIES = ["Gaji", "Penjualan"]
EXPENSE_CATEGORIES = [
    "Makanan & Minuman",
    "Transportasi",
    "Internet & Telepon",
    "Kesehatan",
    "Pendidikan",
    "Hiburan",
    "Belanja",
    "Tabungan",
    "Olahraga",
    "Lainnya",
]

# Jenis Transaksi
TRANSACTION_TYPES = ["Income", "Expense"]

# Metode Pembayaran
PAYMENT_METHODS = [
    "Tunai",
    "Transfer Bank",
    "Kartu Debit",
    "Kartu Kredit",
    "QRIS",
    "Dompet Digital",
    "Cek",
]

# Conversation states untuk /input mode
(
    CHOOSING_JENIS,
    CHOOSING_METODE,
    CHOOSING_KATEGORI,
    ENTERING_DESKRIPSI,
    ENTERING_NOMINAL,
    ENTERING_CATATAN,
    CONFIRMING,
) = range(7)

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================


def get_kategori_by_jenis(jenis_transaksi):
    """Get kategori list berdasarkan jenis transaksi"""
    if jenis_transaksi == "Income":
        return INCOME_CATEGORIES
    else:
        return EXPENSE_CATEGORIES


def create_keyboard(items, cols=2):
    """Helper untuk buat keyboard layout"""
    keyboard = []
    for i in range(0, len(items), cols):
        row = items[i : i + cols]
        keyboard.append(row)
    return ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)


def send_to_zapier(transaction_data):
    """
    Send transaction data to Zapier webhook
    
    Args:
        transaction_data: dict dengan struktur:
        {
            'tanggal': 'YYYY-MM-DD',
            'deskripsi': 'string',
            'kategori': 'string',
            'jenis_transaksi': 'Income/Expense',
            'metode_pembayaran': 'string',
            'nominal': int,
            'catatan': 'string (optional)'
        }
    """
    try:
        response = requests.post(ZAPIER_WEBHOOK_URL, json=transaction_data, timeout=10)
        if response.status_code in [200, 201]:
            logger.info(f"✓ Data sent to Zapier: {transaction_data}")
            return True
        else:
            logger.error(f"Zapier error: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error sending to Zapier: {str(e)}")
        return False


def parse_quick_input(text):
    """
    Parse natural language input untuk /quick mode
    Format: [Jenis] | [Kategori] | [Deskripsi] | [Nominal] | [Metode] | [Catatan (optional)]
    
    Example: "Expense | Makanan & Minuman | Beli kopi pagi | 25000 | Tunai | Kafe dekat kantor"
    """
    try:
        parts = [p.strip() for p in text.split("|")]

        if len(parts) < 5:
            return None, "Format salah. Gunakan: [Jenis] | [Kategori] | [Deskripsi] | [Nominal] | [Metode] | [Catatan]"

        jenis = parts[0].capitalize()
        kategori = parts[1]
        deskripsi = parts[2]
        nominal_str = parts[3]
        metode = parts[4]
        catatan = parts[5] if len(parts) > 5 else ""

        # Validasi jenis
        if jenis not in TRANSACTION_TYPES:
            return None, f"Jenis harus 'Income' atau 'Expense', bukan '{jenis}'"

        # Validasi kategori
        valid_categories = get_kategori_by_jenis(jenis)
        if kategori not in valid_categories:
            return None, f"Kategori '{kategori}' tidak valid untuk {jenis}.\nPilihan: {', '.join(valid_categories)}"

        # Validasi metode
        if metode not in PAYMENT_METHODS:
            return None, f"Metode pembayaran '{metode}' tidak valid.\nPilihan: {', '.join(PAYMENT_METHODS)}"

        # Validasi nominal (harus angka)
        try:
            nominal = int(nominal_str)
            if nominal <= 0:
                return None, "Nominal harus lebih dari 0"
        except ValueError:
            return None, f"Nominal harus angka, bukan '{nominal_str}'"

        # Buat transaction dict
        transaction = {
            "tanggal": datetime.now().strftime("%Y-%m-%d"),
            "deskripsi": deskripsi,
            "kategori": kategori,
            "jenis_transaksi": jenis,
            "metode_pembayaran": metode,
            "nominal": nominal,
            "catatan": catatan,
        }

        return transaction, None

    except Exception as e:
        return None, f"Error parsing input: {str(e)}"


# ============================================================================
# COMMAND HANDLERS
# ============================================================================


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk /start command"""
    user = update.effective_user
    message = f"""
Halo {user.first_name}! 👋

Saya adalah Financial Tracker Bot untuk cashflow Anda.

Ada 2 cara input transaksi:

1️⃣ **/input** - Mode interaktif (form dengan pilihan)
   Cocok jika Anda santai & mau yakin benar

2️⃣ **/quick** - Mode cepat (natural text)
   Cocok jika Anda terburu-buru
   Format: [Jenis] | [Kategori] | [Deskripsi] | [Nominal] | [Metode] | [Catatan]

Contoh /quick:
```
Expense | Makanan & Minuman | Beli kopi | 25000 | Tunai
```

Pilih mode yang Anda inginkan! 😊
    """
    await update.message.reply_text(message, parse_mode="Markdown")


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk /help command"""
    message = """
*BANTUAN BOT FINANCIAL TRACKER*

*Mode 1: /input (Interactive)*
Langkah-langkah:
1. Pilih Jenis Transaksi (Income/Expense)
2. Pilih Metode Pembayaran
3. Pilih Kategori
4. Masukkan Deskripsi
5. Masukkan Nominal
6. Masukkan Catatan (optional)
7. Confirm

*Mode 2: /quick (Natural Text)*
Format: [Jenis] | [Kategori] | [Deskripsi] | [Nominal] | [Metode] | [Catatan]

Contoh:
- Income | Gaji | Gaji bulanan | 5000000 | Transfer Bank
- Expense | Makanan & Minuman | Beli kopi pagi | 25000 | Tunai | Kafe dekat kantor

*Kategori Income:*
{income_cat}

*Kategori Expense:*
{expense_cat}

*Metode Pembayaran:*
{methods}

Pertanyaan? Hubungi developer Anda 😄
    """.format(
        income_cat=", ".join(INCOME_CATEGORIES),
        expense_cat=", ".join(EXPENSE_CATEGORIES),
        methods=", ".join(PAYMENT_METHODS),
    )
    await update.message.reply_text(message, parse_mode="Markdown")


# ============================================================================
# /INPUT MODE - INTERACTIVE FORM
# ============================================================================


async def input_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk /input command - mulai interactive form"""
    keyboard = create_keyboard(TRANSACTION_TYPES)
    await update.message.reply_text(
        "Pilih Jenis Transaksi:", reply_markup=keyboard
    )
    return CHOOSING_JENIS


async def choose_jenis(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User pilih jenis transaksi"""
    jenis = update.message.text
    if jenis not in TRANSACTION_TYPES:
        await update.message.reply_text(f"Pilihan tidak valid. Pilih: {', '.join(TRANSACTION_TYPES)}")
        return CHOOSING_JENIS

    context.user_data["jenis_transaksi"] = jenis
    
    keyboard = create_keyboard(PAYMENT_METHODS, cols=2)
    await update.message.reply_text(
        f"✓ Jenis: {jenis}\n\nPilih Metode Pembayaran:", reply_markup=keyboard
    )
    return CHOOSING_METODE


async def choose_metode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User pilih metode pembayaran"""
    metode = update.message.text
    if metode not in PAYMENT_METHODS:
        await update.message.reply_text(f"Pilihan tidak valid. Pilih dari list yang tersedia.")
        keyboard = create_keyboard(PAYMENT_METHODS, cols=2)
        await update.message.reply_text(
            "Pilih Metode Pembayaran:", reply_markup=keyboard
        )
        return CHOOSING_METODE

    context.user_data["metode_pembayaran"] = metode

    jenis = context.user_data["jenis_transaksi"]
    kategoris = get_kategori_by_jenis(jenis)
    keyboard = create_keyboard(kategoris, cols=2)
    
    await update.message.reply_text(
        f"✓ Metode: {metode}\n\nPilih Kategori:", reply_markup=keyboard
    )
    return CHOOSING_KATEGORI


async def choose_kategori(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User pilih kategori"""
    kategori = update.message.text
    jenis = context.user_data["jenis_transaksi"]
    valid_cats = get_kategori_by_jenis(jenis)
    
    if kategori not in valid_cats:
        await update.message.reply_text(f"Pilihan tidak valid.")
        return CHOOSING_KATEGORI

    context.user_data["kategori"] = kategori
    
    await update.message.reply_text(
        f"✓ Kategori: {kategori}\n\nMasukkan Deskripsi (contoh: 'Beli kopi pagi'):",
        reply_markup=ReplyKeyboardRemove(),
    )
    return ENTERING_DESKRIPSI


async def enter_deskripsi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User masukkan deskripsi"""
    deskripsi = update.message.text
    context.user_data["deskripsi"] = deskripsi
    
    await update.message.reply_text(
        f"✓ Deskripsi: {deskripsi}\n\nMasukkan Nominal (contoh: 25000):"
    )
    return ENTERING_NOMINAL


async def enter_nominal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User masukkan nominal"""
    try:
        nominal = int(update.message.text)
        if nominal <= 0:
            await update.message.reply_text("Nominal harus lebih dari 0. Coba lagi:")
            return ENTERING_NOMINAL
    except ValueError:
        await update.message.reply_text("Nominal harus angka. Coba lagi:")
        return ENTERING_NOMINAL

    context.user_data["nominal"] = nominal
    
    await update.message.reply_text(
        f"✓ Nominal: Rp {nominal:,}\n\nMasukkan Catatan (optional, tekan 'Skip' jika tidak ada):"
    )
    return ENTERING_CATATAN


async def enter_catatan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User masukkan catatan atau skip"""
    catatan = update.message.text
    
    if catatan.lower() == "skip":
        catatan = ""

    context.user_data["catatan"] = catatan

    # Show summary untuk confirm
    summary = f"""
*📋 RINGKASAN TRANSAKSI*

Tanggal: {datetime.now().strftime("%d-%m-%Y")}
Jenis: {context.user_data["jenis_transaksi"]}
Kategori: {context.user_data["kategori"]}
Deskripsi: {context.user_data["deskripsi"]}
Nominal: Rp {context.user_data["nominal"]:,}
Metode: {context.user_data["metode_pembayaran"]}
Catatan: {catatan if catatan else "(tidak ada)"}

Setuju? Ketik 'Ya' atau 'Tidak'
    """
    await update.message.reply_text(summary, parse_mode="Markdown")
    return CONFIRMING


async def confirm_transaction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """User confirm transaksi"""
    response = update.message.text.lower()

    if response == "ya":
        # Prepare data untuk Zapier
        transaction = {
            "tanggal": datetime.now().strftime("%Y-%m-%d"),
            "deskripsi": context.user_data["deskripsi"],
            "kategori": context.user_data["kategori"],
            "jenis_transaksi": context.user_data["jenis_transaksi"],
            "metode_pembayaran": context.user_data["metode_pembayaran"],
            "nominal": context.user_data["nominal"],
            "catatan": context.user_data.get("catatan", ""),
        }

        # Send ke Zapier
        if send_to_zapier(transaction):
            await update.message.reply_text(
                "✅ Transaksi berhasil disimpan ke cashflow!\n\nKetik /input untuk input baru atau /quick untuk mode cepat.",
                reply_markup=ReplyKeyboardRemove(),
            )
        else:
            await update.message.reply_text(
                "❌ Error saat menyimpan ke Zapier. Coba lagi nanti.\n\nKetik /input untuk input baru.",
                reply_markup=ReplyKeyboardRemove(),
            )

        return ConversationHandler.END

    elif response == "tidak":
        await update.message.reply_text(
            "Transaksi dibatalkan.\n\nKetik /input untuk input baru atau /quick untuk mode cepat.",
            reply_markup=ReplyKeyboardRemove(),
        )
        return ConversationHandler.END

    else:
        await update.message.reply_text("Pilih 'Ya' atau 'Tidak'")
        return CONFIRMING


async def cancel_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel input mode"""
    await update.message.reply_text(
        "Input dibatalkan.",
        reply_markup=ReplyKeyboardRemove(),
    )
    return ConversationHandler.END


# ============================================================================
# /QUICK MODE - NATURAL TEXT INPUT
# ============================================================================


async def quick_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handler untuk /quick command"""
    message = """
*MODE CEPAT /quick*

Format: [Jenis] | [Kategori] | [Deskripsi] | [Nominal] | [Metode] | [Catatan]

Contoh:
```
Expense | Makanan & Minuman | Beli kopi | 25000 | Tunai | Kafe dekat kantor
```

Atau minimal (tanpa catatan):
```
Income | Gaji | Gaji bulanan | 5000000 | Transfer Bank
```

*Catatan:*
- Jenis: Income atau Expense
- Nominal: angka (contoh: 25000, bukan 25.000)
- Catatan: optional (bisa dihapus)

Kirim pesan dengan format di atas! 😊
    """
    await update.message.reply_text(message, parse_mode="Markdown")


async def handle_quick_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle natural text input untuk /quick mode"""
    text = update.message.text

    # Jangan process command
    if text.startswith("/"):
        return

    transaction, error = parse_quick_input(text)

    if error:
        await update.message.reply_text(f"❌ Error: {error}")
        return

    # Send ke Zapier
    if send_to_zapier(transaction):
        await update.message.reply_text(
            f"""✅ Transaksi tersimpan!

{transaction['jenis_transaksi']} | {transaction['kategori']}
{transaction['deskripsi']} - Rp {transaction['nominal']:,}
Metode: {transaction['metode_pembayaran']}

Ketik pesan baru untuk input transaksi lagi, atau /input untuk mode interaktif."""
        )
    else:
        await update.message.reply_text(
            "❌ Error saat menyimpan. Cek koneksi internet Anda."
        )


# ============================================================================
# ERROR HANDLER
# ============================================================================


async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Log errors"""
    logger.error(f"Exception: {context.error}")


# ============================================================================
# MAIN APPLICATION
# ============================================================================


def main():
    """Start the bot"""
    # Create application
    application = Application.builder().token(BOT_TOKEN).build()

    # Command handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))

    # /input conversation handler (interactive mode)
    input_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("input", input_command)],
        states={
            CHOOSING_JENIS: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, choose_jenis)
            ],
            CHOOSING_METODE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, choose_metode)
            ],
            CHOOSING_KATEGORI: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, choose_kategori)
            ],
            ENTERING_DESKRIPSI: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_deskripsi)
            ],
            ENTERING_NOMINAL: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_nominal)
            ],
            ENTERING_CATATAN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, enter_catatan)
            ],
            CONFIRMING: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_transaction)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_input)],
    )

    application.add_handler(input_conv_handler)

    # /quick command handler
    application.add_handler(CommandHandler("quick", quick_command))

    # Handle natural text input untuk /quick mode
    application.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_quick_input)
    )

    # Error handler
    application.add_error_handler(error_handler)

    # Start polling
    print("🤖 Bot started! Listening for messages...")
    print(f"Bot Token: {BOT_TOKEN[:20]}...")
    print(f"Zapier Webhook: {ZAPIER_WEBHOOK_URL[:50]}...")
    application.run_polling()


if __name__ == "__main__":
    main()
