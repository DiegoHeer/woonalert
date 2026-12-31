---
title: Shown or hidden
sidebar:
  order: 2
---

The bot compares each home with your settings. There are three answers:

- **It fits.** You get a message.
- **It does not fit.** You get nothing. The admin panel shows why.
- **Not sure.** You get a message with ⚠️ and what you must check.

When the bot is not sure, it shows the home. A home too many is better than a missed one.

## The rules

| The bot looks at | Hidden when | Not sure when |
|---|---|---|
| Closing date | It has passed | |
| Town | You did not choose it | The bot does not know the municipality |
| Basic rent | It is above your highest rent | The site does not give it |
| Bedrooms | There are too few | The site does not give the number |
| Large families | The home is only for them, and you are with fewer than 5 people | |
| Other groups | | The home is meant for a special group |
| Household size and children | Your household is outside the limits | |
| Income | Your income is outside the limits | You did not fill in your income |
| Age | You are outside the limits | You did not fill in your birth year, or you turn that age this year |
| A condition in the text | | The bot does not understand it |

## Who goes first

Some homes go first to other people, such as people from the same town. That is no reason to hide a home, because you may
still react. The message then says "Lower chance" or "Priority for", with the group.

## When you change your settings

The bot compares all homes that are online again. You then get the homes that fit now and that you did not get before.
