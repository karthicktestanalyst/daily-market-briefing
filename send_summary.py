import json
import os
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import urlopen


def telegram_text(text):
    def compact_levels(match):
        levels = match.group(1).strip("|").split("|")
        return "\n".join(f"{key}  {value}" for key, value in zip(
            ("S3", "S2", "S1", "PP", "R1", "R2", "R3"), levels))

    text = re.sub(r"(?m)^\|S3\|.*\n\|---.*\n(\|.*\|)$", compact_levels, text)
    text = re.sub(r"(?im)^\s*(?:sources?|ஆதாரம்|ஆதாரங்கள்)\s*:\s*https?://\S+[ \t]*$", "", text)
    text = re.sub(r"\[([^\]]+)\]\(https?://(?:[^\s()]|\([^()]*\))*\)", r"\1", text)
    text = re.sub(r"<?https?://[^\s<>]+>?", "", text, flags=re.IGNORECASE)
    return text.strip()


def main():
    report = Path("report.md").read_text(encoding="utf-8")
    english, tamil = report.split("## தமிழ்", 1)
    messages = [telegram_text(english.replace("## English", "English")), "தமிழ்\n" + telegram_text(tamil)]
    chunks = []
    for message in messages:
        current = ""
        for line in message.splitlines():
            if len((current + line).encode("utf-16-le")) // 2 > 3900:
                chunks.append(current.rstrip())
                current = ""
            current += line + "\n"
        if current.strip():
            chunks.append(current.rstrip())
    url = "https://api.telegram.org/bot" + os.environ["TELEGRAM_BOT_TOKEN"] + "/sendMessage"
    for message in chunks:
        data = urlencode({"chat_id": os.environ["TELEGRAM_CHAT_ID"].strip(), "text": message,
                          "link_preview_options": '{"is_disabled":true}'}).encode()
        try:
            with urlopen(url, data=data, timeout=40) as response:
                result = json.load(response)
        except HTTPError as error:
            detail = json.load(error).get("description", "").lower()
            for reason in ("chat not found", "bot was blocked", "chat_id is empty", "chat_write_forbidden"):
                if reason in detail:
                    raise SystemExit(f"Telegram: {reason}. Check the destination chat and bot access.") from None
            raise SystemExit(f"Telegram rejected the message (HTTP {error.code}).") from None
        except URLError:
            raise SystemExit("Telegram connection failed.") from None
        if not result.get("ok") or not result.get("result", {}).get("message_id"):
            raise SystemExit("Telegram did not confirm delivery.")


if __name__ == "__main__":
    main()
