# Auto Sticker Bot

Telegram bot that automatically converts photos, videos, and GIFs into stickers. No prompts — just send media.

## Setup

1. **Create bot with @BotFather**
   - `/newbot` → get token
   - `/setstickers` → enable stickers for your bot

2. **Configure**
   ```bash
   cp .env.example .env
   # Edit .env with your BOT_TOKEN
   ```

3. **Run locally**
   ```bash
   pip install -r requirements.txt
   python bot.py
   ```

4. **Run with Docker**
   ```bash
   docker build -t sticker-bot .
   docker run -d --env-file .env sticker-bot
   ```

## Usage

- Send photo → becomes regular sticker (PNG, 512x512)
- Send video/GIF → becomes video sticker (WebM, 512x512, max 3s)
- Each user gets their own pack: `t.me/addstickers/auto_stickers_by_bot_{user_id}`

## Limits

- Max file size: 50MB
- Max video duration: 3 seconds
- Sticker dimensions: 512x512 (auto-resized with padding)

## Deploy

Works on any VPS, Railway, Render, Fly.io, etc. Just set `BOT_TOKEN` env var.