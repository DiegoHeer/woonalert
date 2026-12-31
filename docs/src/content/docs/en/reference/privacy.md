---
title: Privacy
sidebar:
  order: 4
---

Woonalert runs on your own computer. There is no central server, and the makers of woonalert get no data.

## What it stores

For each person:

- the name that the admin gave, the language and the number of the Telegram chat
- the settings: towns, highest rent, bedrooms, household, children, income and birth year
- the important places: what it is, the address or the name, the point on the map, and the limit
- the homes that were compared with these settings, and the answers "I applied" and "Not for me"

For each admin: the details that the login server sends, such as the e-mail address, name, user name, picture address and
groups. Without a login server: the name and a hash of the password. A hash is a scrambled form that nobody can turn back into
the password.

For the bot: its name and its token, if you pasted the token in the panel. The bot needs the real token, so it is readable in
the database.

For each home: what the housing site shows in public.

Everything is in one database file in the Docker volume. Next to it is `secret_key`, the key that protects the logins. The
files are not encrypted, so keep your computer and your backups
safe.

## Who can see it

- **Every admin** can see and change all settings of each person, income and birth year included. They can also see and
  delete the important places. The bot says so during the setup.
- **Telegram** carries the messages. Chats with bots have no end-to-end encryption, so Telegram can read them.
- **The housing sites** see that your computer asks for the list of homes. They do not see for whom.
  The panel loads the pictures of homes from them, so they also see the IP address of an admin who opens the panel.
- **PDOK**, the map service of the Dutch government, gets the address that a person types for an important place. It sees
  that your computer asks, and not for whom. A location that a person sends does not go to PDOK.

The pictures in the messages come from the housing sites, through Telegram.

## Erase it

A person sends `/delete` to the bot, and everything about them is gone from the database. An admin can do the same in the
panel. Older backups still hold the data until you delete them.

Do you run woonalert for other people? Then you decide what happens with their data. Tell them who can see it.
