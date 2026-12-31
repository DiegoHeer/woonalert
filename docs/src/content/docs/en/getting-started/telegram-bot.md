---
title: Make a Telegram bot
sidebar:
  order: 2
---

Each install of woonalert has its own bot. You make it in Telegram, with a bot that is called BotFather.

1. Open [@BotFather](https://t.me/BotFather) in Telegram and send `/newbot`.
2. Choose a name. People see this name above the chat.
3. Choose a user name. It must end in `bot`, such as `my_homes_bot`.
4. BotFather sends a token. That is the password of your bot.

Paste the token in the admin panel, on the page **Bot**. After a new install, the panel opens this page by itself.

:::caution
Everyone who has the token can act as your bot. Did it leak? Send `/revoke` to BotFather and paste the new token on the page
**Bot**.
:::

With another bot, each person needs a new [invite link](../use/invite.mdx). Their settings stay.

## The token in a file

Do you like settings in files? Put `TELEGRAM_BOT_TOKEN` and `TELEGRAM_BOT_NAME` (the user name, without `@`) under
`environment` in `compose.yml`. They win from the panel, and the page **Bot** is then not in the menu.

## Who can use the bot

Everyone can find a bot in Telegram, but woonalert is private. It only talks to people with an
[invite link](../use/invite.mdx). Other people get one message that says so.

## One bot, one install

Use a token in one running install only. Telegram gives each message to one program, so a second install with the same
token makes both fail.

## Hear when a housing site fails

Woonalert can tell you when a housing site fails two times in a row, and when it works again.

1. Send a message to [@userinfobot](https://t.me/userinfobot) or a similar bot. It answers with your chat number.
2. Put that number in `ADMIN_CHAT_ID` in `compose.yml`.
3. Send one message to your own bot, else it may not write to you.
4. Run `docker compose up -d`.
