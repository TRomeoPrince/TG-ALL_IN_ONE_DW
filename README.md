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
   settings if needed. The default upload size is 2000 MB when using a local
   Telegram Bot API server; the public Telegram API has a 50 MB limit.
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
| `MAX_FILE_SIZE_MB` | `2000` | Maximum downloaded/uploaded media size in decimal MB |
| `BOT_API_URL` | Unset | Optional local Bot API base URL, such as `http://localhost:8081` |
| `COOKIES_PATH` | Unset | Optional yt-dlp cookies file |
| `DOWNLOAD_DIR` | `downloads` | Base directory for temporary request folders |

## Local Telegram Bot API

The public Telegram Bot API limits uploads to 50 MB. To allow uploads up to
2000 MB, configure `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` in the environment
used by Docker Compose and set `BOT_API_URL=http://localhost:8081` for the bot.
Start the local server with:

```powershell
docker compose up -d
```

Before switching a bot from Telegram's cloud API to a local Bot API server,
call Telegram's `logOut` method once. Do this only when the local server is
ready; a bot logged out from the cloud API cannot immediately return to it.
The bot configures a 10-minute API timeout for large uploads.

Every request gets its own `<user_id>_<uuid>` directory. It is removed in a
`finally` cleanup immediately after the Telegram upload succeeds or fails.
Downloads over the configured size limit are rejected. HLS downloads use
parallel fragments and are remuxed to MP4. MP3 extraction, metadata probing,
and thumbnail generation require FFmpeg.

## Docker

Build and run with the `.env` file:

```powershell
docker build -t tg-all-in-one-dw .
docker run --rm --env-file .env tg-all-in-one-dw
```

The container includes FFmpeg and runs as an unprivileged user. Provide a
persistent mounted cookies directory only if you need cookies; downloaded media
is temporary.
