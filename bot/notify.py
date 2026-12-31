from asgiref.sync import async_to_sync, sync_to_async
from loguru import logger
from telegram import Bot
from telegram.error import TelegramError

from bot.account import account, new_client


async def try_to_send(bot: Bot, chat_id: int, text: str) -> bool:
    try:
        await bot.send_message(chat_id, text)
        return True
    except TelegramError as error:
        logger.warning("Could not send a message: {}", error)
        return False


@async_to_sync
async def send_text(chat_id: int, text: str) -> bool:
    """Send one message from outside the bot process."""
    sender = await sync_to_async(account)()
    if sender is None:
        return False
    try:
        async with new_client(sender.token) as bot:
            return await try_to_send(bot, chat_id, text)
    except TelegramError as error:
        logger.warning("Could not reach Telegram: {}", error)
        return False
