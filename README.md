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
   settings if needed. The bot uses Telegram's public cloud API. Oversized
   videos are split into uploadable parts automatically.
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
| `MAX_FILE_SIZE_MB` | `2000` | Maximum downloaded media size before oversized videos are split |
| `COOKIES_PATH` | Unset | Optional yt-dlp cookies file |
| `DOWNLOAD_DIR` | `downloads` | Base directory for temporary request folders |
| `LOCAL_SAVE_DIR` | `~/Downloads` | Directory for permanent copies of completed downloads; blank disables saving |

Every request gets its own `<user_id>_<uuid>` directory. It is removed in a
`finally` cleanup immediately after the Telegram upload succeeds or fails.
The complete, unsplit media file is also copied to `LOCAL_SAVE_DIR` before
upload; existing files are preserved by adding a numbered suffix when needed.
Downloads over the configured size limit are rejected. HLS downloads use
parallel fragments and are remuxed to MP4. Videos larger than 48 MB are split
losslessly into sequential parts for the public Bot API's upload limit. MP3
extraction, metadata probing, video splitting, and thumbnail generation
require FFmpeg.

## Run

Run the bot on Windows:

```powershell
.\.venv\Scripts\python.exe -m bot.main
```
