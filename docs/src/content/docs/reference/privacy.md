---
title: Privacy
sidebar:
  order: 4
---

Woonalert draait op je eigen computer. Er is geen centrale server, en de makers van woonalert krijgen geen gegevens.

## Wat het bewaart

Van elke persoon:

- de naam die de beheerder gaf, de taal en het nummer van de Telegram-chat
- de instellingen: gemeenten, hoogste huur, slaapkamers, huishouden, kinderen, inkomen en geboortejaar
- de belangrijke plekken: wat het is, het adres of de naam, het punt op de kaart en de grens
- de woningen die met deze instellingen zijn vergeleken, en de antwoorden "Ik heb gereageerd" en "Niets voor mij"

Van elke beheerder: de gegevens die de loginserver stuurt, zoals het e-mailadres, de naam, de gebruikersnaam, het adres van de
foto en de groepen. Zonder loginserver: de naam en een hash van het wachtwoord. Een hash is een onleesbare vorm die niemand kan
terugrekenen naar het wachtwoord.

Van de bot: de naam en het token, als je het token in het paneel plakte. De bot heeft het echte token nodig, dus het staat
leesbaar in de database.

Van elke woning: wat de woningsite openbaar toont.

Alles staat in één databasebestand in het Docker-volume. Daarnaast staat `secret_key`, de sleutel die de logins beschermt. De
bestanden zijn niet versleuteld. Zorg dus dat je computer en je
back-ups veilig zijn.

## Wie het kan zien

- **Elke beheerder** kan alle instellingen van elke persoon zien en wijzigen, ook het inkomen en het geboortejaar. Ze kunnen ook de
  belangrijke plekken zien en verwijderen. De bot zegt dat tijdens het instellen.
- **Telegram** bezorgt de berichten. Chats met bots zijn niet van begin tot eind versleuteld, dus Telegram kan ze lezen.
- **De woningsites** zien dat je computer de lijst met woningen opvraagt. Ze zien niet voor wie. Het paneel laadt de foto's van
  woningen bij hen, dus ze zien ook het IP-adres van een beheerder die het paneel opent.
- **PDOK**, de kaartdienst van de overheid, krijgt het adres dat iemand typt voor een belangrijke plek. PDOK ziet dat je
  computer het vraagt, en niet voor wie. Een locatie die iemand stuurt, gaat niet naar PDOK.

De foto's in de berichten komen van de woningsites, via Telegram.

## Wis het

Iemand stuurt `/delete` naar de bot, en alles over die persoon is weg uit de database. Een beheerder kan dat ook in het paneel
doen. In oudere back-ups staan de gegevens nog, tot je die verwijdert.

Draai je woonalert voor anderen? Dan bepaal jij wat er met hun gegevens gebeurt. Vertel ze wie ze kan zien.
