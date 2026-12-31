from telegram.ext import Application, ContextTypes

from config.health import beat

ON_TIME = {"misfire_grace_time": 120}


def schedule(app: Application) -> None:
    app.job_queue.run_repeating(heartbeat, 60, first=1, job_kwargs=ON_TIME)


async def heartbeat(_context: ContextTypes.DEFAULT_TYPE) -> None:
    beat()
