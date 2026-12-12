import os
import logging
import asyncio
from io import BytesIO
from pathlib import Path

from telegram import Update, InputFile, Sticker
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)
from telegram.constants import ParseMode
import aiohttp
from PIL import Image
import ffmpeg

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s", level=logging.INFO
)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN")
STICKER_SET_NAME = os.getenv("STICKER_SET_NAME", "auto_stickers_by_bot")
STICKER_SET_TITLE = os.getenv("STICKER_SET_TITLE", "Auto Stickers")

if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN environment variable required")

MAX_FILE_SIZE = 50 * 1024 * 1024
MAX_DURATION = 3
STICKER_SIZE = (512, 512)

user_sessions = {}


async def resize_image(image_data: bytes) -> BytesIO:
    img = Image.open(BytesIO(image_data))
    img.thumbnail(STICKER_SIZE, Image.Resampling.LANCZOS)
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    output = BytesIO()
    img.save(output, format="PNG")
    output.seek(0)
    return output


async def convert_video_to_webm(video_data: bytes) -> BytesIO:
    input_path = Path("/tmp/input_video.mp4")
    output_path = Path("/tmp/output_video.webm")

    input_path.write_bytes(video_data)

    try:
        (
            ffmpeg
            .input(str(input_path), t=MAX_DURATION)
            .output(
                str(output_path),
                vf=f"scale={STICKER_SIZE[0]}:{STICKER_SIZE[1]}:force_original_aspect_ratio=decrease,pad={STICKER_SIZE[0]}:{STICKER_SIZE[1]}:(ow-iw)/2:(oh-ih)/2",
                c="libvpx-vp9",
                b="256k",
                an=None,
                loop=0,
            )
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
        return BytesIO(output_path.read_bytes())
    except ffmpeg.Error as e:
        logger.error(f"FFmpeg error: {e.stderr.decode()}")
        raise
    finally:
        input_path.unlink(missing_ok=True)
        output_path.unlink(missing_ok=True)


async def get_or_create_sticker_set(bot, user_id: int) -> str:
    set_name = f"{STICKER_SET_NAME}_{user_id}"
    try:
        await bot.get_sticker_set(set_name)
        return set_name
    except Exception:
        pass

    placeholder = BytesIO()
    img = Image.new("RGBA", STICKER_SIZE, (0, 0, 0, 0))
    img.save(placeholder, format="PNG")
    placeholder.seek(0)

    await bot.create_new_sticker_set(
        user_id=user_id,
        name=set_name,
        title=f"{STICKER_SET_TITLE} {user_id}",
        stickers=[{"sticker": InputFile(placeholder, "placeholder.png"), "emoji_list": ["😀"]}],
        sticker_type="regular",
    )
    return set_name


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    photo = update.message.photo[-1]

    if photo.file_size > MAX_FILE_SIZE:
        await update.message.reply_text("File too large. Max 50MB.")
        return

    file = await photo.get_file()
    file_data = await file.download_as_bytearray()

    try:
        sticker_data = await resize_image(bytes(file_data))
        set_name = await get_or_create_sticker_set(context.bot, user_id)

        await context.bot.add_sticker_to_set(
            user_id=user_id,
            name=set_name,
            sticker={"sticker": InputFile(sticker_data, "sticker.png"), "emoji_list": ["😀"]},
        )
        await update.message.reply_text(f"✅ Added to your sticker pack: t.me/addstickers/{set_name}")
    except Exception as e:
        logger.error(f"Photo error: {e}")
        await update.message.reply_text("Failed to create sticker.")


async def handle_video(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    video = update.message.video or update.message.document

    if not video:
        return

    if video.file_size > MAX_FILE_SIZE:
        await update.message.reply_text("File too large. Max 50MB.")
        return

    if video.duration and video.duration > MAX_DURATION:
        await update.message.reply_text(f"Video too long. Max {MAX_DURATION}s.")
        return

    file = await video.get_file()
    file_data = await file.download_as_bytearray()

    try:
        sticker_data = await convert_video_to_webm(bytes(file_data))
        set_name = await get_or_create_sticker_set(context.bot, user_id)

        await context.bot.add_sticker_to_set(
            user_id=user_id,
            name=set_name,
            sticker={"sticker": InputFile(sticker_data, "sticker.webm"), "emoji_list": ["😀"]},
            sticker_type="video",
        )
        await update.message.reply_text(f"✅ Added video sticker to: t.me/addstickers/{set_name}")
    except Exception as e:
        logger.error(f"Video error: {e}")
        await update.message.reply_text("Failed to create video sticker.")


async def handle_animation(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    animation = update.message.animation

    if not animation:
        return

    if animation.file_size > MAX_FILE_SIZE:
        await update.message.reply_text("File too large. Max 50MB.")
        return

    if animation.duration and animation.duration > MAX_DURATION:
        await update.message.reply_text(f"Animation too long. Max {MAX_DURATION}s.")
        return

    file = await animation.get_file()
    file_data = await file.download_as_bytearray()

    try:
        sticker_data = await convert_video_to_webm(bytes(file_data))
        set_name = await get_or_create_sticker_set(context.bot, user_id)

        await context.bot.add_sticker_to_set(
            user_id=user_id,
            name=set_name,
            sticker={"sticker": InputFile(sticker_data, "sticker.webm"), "emoji_list": ["😀"]},
            sticker_type="animated",
        )
        await update.message.reply_text(f"✅ Added animated sticker to: t.me/addstickers/{set_name}")
    except Exception as e:
        logger.error(f"Animation error: {e}")
        await update.message.reply_text("Failed to create animated sticker.")


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    set_name = f"{STICKER_SET_NAME}_{user_id}"
    await update.message.reply_text(
        f"Send me photos, videos, or GIFs — I'll auto-add them to your sticker pack.\n"
        f"Your pack: t.me/addstickers/{set_name}\n\n"
        f"Limits: 50MB max, {MAX_DURATION}s max for video/GIF."
    )


def main():
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.PHOTO, handle_photo))
    app.add_handler(MessageHandler(filters.VIDEO, handle_video))
    app.add_handler(MessageHandler(filters.ANIMATION, handle_animation))
    app.add_handler(MessageHandler(filters.Document.VIDEO, handle_video))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()