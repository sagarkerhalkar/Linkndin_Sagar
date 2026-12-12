"""Find your Telegram chat id. First send any message (e.g. "hi") to your bot, then run:

    python tools/telegram_chat_id.py <BOT_TOKEN>
"""
import sys

import requests

if len(sys.argv) != 2:
    sys.exit(__doc__)
res = requests.get(f"https://api.telegram.org/bot{sys.argv[1]}/getUpdates", timeout=30).json()["result"]
for u in res:
    m = u.get("message")
    if m:
        print("TELEGRAM_CHAT_ID =", m["chat"]["id"], f"({m['chat'].get('first_name', '')})")
if not res:
    print("No messages yet. Send 'hi' to your bot in Telegram and run again.")
