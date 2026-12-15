# TG-ALL_IN_ONE_DW

An asynchronous Telegram bot that downloads media from public URLs supported by
[`yt-dlp`](https://github.com/yt-dlp/yt-dlp), then sends it as MP4 video or MP3
audio. Supported sites depend on the installed yt-dlp version and each site's
current availability.

Use the bot only for content you are authorized to download and share, and
follow the applicable platform terms and copyright laws. The bot does not
bypass DRM or access controls.

## Requirements

- Python 3.12+
- FFmpeg and `ffprobe` available on `PATH`
- A Telegram bot token from [@BotFather](https://t.me/BotFather)

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set `BOT_TOKEN`. Adjust the remaining
   settings if needed.
4. Optionally add an authorized Netscape-format cookie file and set
   `COOKIES_PATH` to its path. Keep cookies private; they are ignored by Git.
5. Start the bot:

   ```powershell
   python -m bot.main
   ```

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `BOT_TOKEN` | Required | Telegram bot token |
| `MAX_FILE_SIZE_MB` | `50` | Maximum downloaded/uploaded media size in decimal MB |
| `COOKIES_PATH` | Unset | Optional yt-dlp cookies file |
| `DOWNLOAD_DIR` | `downloads` | Base directory for temporary request folders |

Every request gets its own `<user_id>_<uuid>` directory. It is removed in a
`finally` cleanup immediately after the Telegram upload succeeds or fails.
Downloads over the configured size limit are rejected. MP4 conversion,
MP3 extraction, metadata probing, and thumbnail generation require FFmpeg.

## Docker

Build and run with the `.env` file:

```powershell
docker build -t tg-all-in-one-dw .
docker run --rm --env-file .env tg-all-in-one-dw
```

The container includes FFmpeg and runs as an unprivileged user. Provide a
persistent mounted cookies directory only if you need cookies; downloaded media
is temporary.
