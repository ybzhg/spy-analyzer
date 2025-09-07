"""
Example configuration file.

Usage:
  1) Copy this file to `config.py`
  2) Fill in your real Telegram credentials below
  3) Ensure `config.py` is ignored by git (already in .gitignore)

Alternatively, set environment variables `TELEGRAM_BOT_TOKEN` and
`TELEGRAM_CHAT_ID` instead of editing a file.
"""

import os


# Replace placeholders or set environment variables to override
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "YOUR_TELEGRAM_CHAT_ID")


def validate_telegram_config():
    if (
        not TELEGRAM_BOT_TOKEN or TELEGRAM_BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN"
        or not TELEGRAM_CHAT_ID or TELEGRAM_CHAT_ID == "YOUR_TELEGRAM_CHAT_ID"
    ):
        raise RuntimeError(
            "Telegram configuration is not set. Update config.py or set "
            "TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID environment variables."
        )

