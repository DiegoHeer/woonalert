<p align="center">
  <img src="static/icon.svg" width="96" alt="">
</p>

<h1 align="center">Woonalert</h1>

<p align="center">
  A Telegram bot that tells you when a rental home that fits you appears at<br>
  <a href="https://www.woonnetrijnmond.nl">Woonnet Rijnmond</a> or <a href="https://www.woonnet-haaglanden.nl">Woonnet Haaglanden</a>.<br>
  You run it yourself, in one Docker container.
</p>

![You choose towns and a highest rent in a chat. At 20:01 the bot checks two housing sites. Homes that do not fit go dark. The home that fits comes to your phone.](docs/public/clips/story.webp)

## What it does

- **Only homes that fit.** Each person sets their towns, highest rent, household, income and age in the chat, in English or
  Dutch. [Shown or hidden](https://diegoheer.github.io/woonalert/en/reference/shown-or-hidden/)
- **How far is it?** Add your work, a school or another place, and each message shows the distance. You can hide homes that
  are too far. [Important places](https://diegoheer.github.io/woonalert/en/use/setup/#important-places)
- **Eight checks a day.** The last one is just after 20:00, when the DirectKans homes appear.
  [The messages](https://diegoheer.github.io/woonalert/en/use/alerts/)
- **Honest about doubt.** When the bot is not sure, you get the home with a warning.
- **An admin panel.** It shows what was found, what was sent, and why a home was hidden.
  [The admin panel](https://diegoheer.github.io/woonalert/en/use/panel/)
- **For family and friends.** You invite each person with a link.
  [Invite a person](https://diegoheer.github.io/woonalert/en/use/invite/)

It only sends messages. It never applies for a home, never logs in to a housing site, and never asks for those passwords.

## Quickstart

You need Docker and Telegram. This one line works on Windows, Mac and Linux:

```bash
docker run -d --name woonalert --restart unless-stopped -p 127.0.0.1:8000:8000 -v woonalert-data:/data ghcr.io/diegoheer/woonalert:latest
```

Then open http://localhost:8000, choose a password, and paste the token of your
[Telegram bot](https://diegoheer.github.io/woonalert/en/getting-started/telegram-bot/). Add a person, and send them the invite link. The
[full quickstart](https://diegoheer.github.io/woonalert/en/getting-started/quickstart/) explains each step.

Optional: a [login server](https://diegoheer.github.io/woonalert/en/getting-started/login-server/) such as Pocket ID
(recommended), and
[HTTPS](https://diegoheer.github.io/woonalert/en/getting-started/reverse-proxy/) to open the panel from other devices. Both use
[`compose.yml`](https://diegoheer.github.io/woonalert/en/getting-started/quickstart/#start-with-composeyml).

## Guides

Everything else is on **https://diegoheer.github.io/woonalert/en/**, and
[in Dutch](https://diegoheer.github.io/woonalert/): login servers,
[settings](https://diegoheer.github.io/woonalert/en/reference/settings/),
[backups and upgrades](https://diegoheer.github.io/woonalert/en/server/backup-and-upgrade/),
[privacy](https://diegoheer.github.io/woonalert/en/reference/privacy/) and
[local development](https://diegoheer.github.io/woonalert/en/contributing/local-development/). The source is in [`docs/`](docs/).

## Contributing

Found a bug or have an idea? See [CONTRIBUTING.md](CONTRIBUTING.md). Report security problems in private, as
[SECURITY.md](SECURITY.md) explains.

## Licence

[AGPL-3.0-or-later](LICENSE). If you run a changed version as a service for others, you must offer them its source
code.

Woonalert is not made by, and not linked with, Woonnet Rijnmond, Woonnet Haaglanden or Telegram.
