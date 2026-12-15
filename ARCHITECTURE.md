TG-ALL_IN_ONE_DW/
├── bot/
│   ├── __init__.py
│   ├── main.py                  # Entry point: initializes bot, logging, and polling/webhook
│   ├── config.py                # Loads .env variables (BOT_TOKEN, MAX_FILE_SIZE, etc.)
│   ├── handlers/
│   │   ├── __init__.py
│   │   ├── commands.py          # /start, /help, /stats, /clean commands
│   │   ├── link_handler.py      # Regex URL detector & platform router
│   │   └── callbacks.py         # Handles inline buttons (e.g., Video vs. MP3 audio)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── downloader.py        # Async wrapper around yt-dlp
│   │   ├── media_processor.py   # FFmpeg utilities (compression, audio extraction, thumbnails)
│   │   └── storage.py           # Temp file creation and guaranteed post-upload deletion
│   └── utils/
│       ├── __init__.py
│       ├── validators.py        # URL sanitization & supported domain checks
│       └── progress.py          # Throttled Telegram message editor for download progress bars
├── downloads/                   # Temporary scratchpad directory (gitignored)
├── cookies/                     # Optional cookies.txt for IG/YT rate-limit bypass (gitignored)
├── .env.example                 # Template for environment variables
├── .gitignore                   # Ignores downloads/, cookies/, .env, __pycache__
├── Dockerfile                   # Bundles Python + FFmpeg for free-tier cloud deployment
└── requirements.txt             # aiogram / python-telegram-bot, yt-dlp, python-dotenv