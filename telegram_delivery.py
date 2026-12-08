"""Small, testable Telegram delivery boundary for generated replies."""

async def send_reply_parts(message, answer, split_message):
    """Send every part in order and return (text, Telegram message) pairs.

    The function deliberately propagates Telegram API errors. Callers must not
    persist a completed assistant turn until this function returns successfully.
    """
    delivered = []
    for part in split_message(answer):
        sent_message = await message.reply_text(part)
        delivered.append((part, sent_message))
    return delivered
