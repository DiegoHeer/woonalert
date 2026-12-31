# Security

## Report a vulnerability

Do not open a public issue for a security bug.

Use the [Report a vulnerability](https://github.com/DiegoHeer/woonalert/security/advisories/new) button on the
Security tab instead. Only the maintainer sees your report.

Say what you found, how to reproduce it, and which version you run.

## Supported versions

Only the latest release gets security fixes.

## What woonalert keeps

The database holds the name of each person, what they tell the bot (their towns, highest rent, household, income and
birth year), the number of their Telegram chat, the homes that were compared with their settings, and their answers. It
also holds the accounts of the admins. Everyone in `ADMIN_EMAILS` can see and change the settings of each person. A way for
anyone else to read this data is a security bug.

Woonalert never asks for a password of a housing site, and never logs in there.
