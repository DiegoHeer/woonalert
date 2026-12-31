// The words of the bot. scripts/check-docs.mjs fails the build when the bot no longer says them.
type Lang = "nl" | "en";
type Values = Record<string, string | number>;

interface Words {
  nl: string;
  en: string;
  /** The bot says more after this. The drawings leave that out. */
  startOnly?: boolean;
}

/** The same check compares these with the bot. */
export const CHECK_TIMES = ["8:00", "10:00", "12:00", "14:00", "16:00", "18:00", "19:50", "20:01"];
export const RENTS = [741, 960, 1264];

export const WORDS = {
  language: { en: "Which language do you want? / Welke taal wil je?", nl: "Welke taal wil je? / Which language do you want?" },
  towns: {
    en: "In which municipalities do you want to live? Tap all that are OK.",
    nl: "In welke gemeenten wil je wonen? Tik op alle gemeenten die goed zijn.",
  },
  townsDone: { en: "Done", nl: "Klaar" },
  rent: {
    startOnly: true,
    en: "What is the highest basic rent you want to pay each month?",
    nl: "Wat is de hoogste kale huur die je per maand wilt betalen?",
  },
  upTo: { en: "up to %(rent)s", nl: "tot %(rent)s" },
  noMaximum: { en: "No maximum", nl: "Geen maximum" },
  minBedrooms: { en: "How many bedrooms do you need at least?", nl: "Hoeveel slaapkamers heb je minstens nodig?" },
  studio: { en: "Studio is OK", nl: "Studio is goed" },
  people: {
    en: "How many people will live in the home, you included?",
    nl: "Met hoeveel personen ga je er wonen, jij meegeteld?",
  },
  children: { en: "How many of them are children under 18?", nl: "Hoeveel daarvan zijn kinderen onder 18?" },
  income: {
    startOnly: true,
    en: "What is your gross income per year, together with your partner?",
    nl: "Wat is je bruto inkomen per jaar, samen met je partner?",
  },
  birthYear: {
    startOnly: true,
    en: "In which year were you born? Type it, for example 1990.",
    nl: "In welk jaar ben je geboren? Typ het, bijvoorbeeld 1990.",
  },
  places: {
    startOnly: true,
    en: "Which places are important to you?",
    nl: "Welke plekken zijn belangrijk voor je?",
  },
  work: { en: "Work", nl: "Werk" },
  school: { en: "School", nl: "School" },
  family: { en: "Family", nl: "Familie" },
  otherPlace: { en: "Other place", nl: "Andere plek" },
  skip: { en: "Skip", nl: "Overslaan" },
  ready: {
    startOnly: true,
    en: "Done! 🎉 I send you a message when a home fits you.",
    nl: "Klaar! 🎉 Ik stuur je een bericht als een woning bij je past.",
  },
  labelLanguage: { en: "Language", nl: "Taal" },
  labelTowns: { en: "Towns", nl: "Gemeenten" },
  labelRent: { en: "Highest rent", nl: "Hoogste huur" },
  labelBedrooms: { en: "Fewest bedrooms", nl: "Minste slaapkamers" },
  labelPeople: { en: "People", nl: "Personen" },
  labelChildren: { en: "Children under 18", nl: "Kinderen onder 18" },
  labelIncome: { en: "Income", nl: "Inkomen" },
  labelPlaces: { en: "Important places", nl: "Belangrijke plekken" },
  labelBirthYear: { en: "Birth year", nl: "Geboortejaar" },
  basicRent: { en: "%(rent)s basic rent", nl: "%(rent)s kale huur" },
  bedrooms: { en: "%(count)s bedrooms", nl: "%(count)s slaapkamers" },
  lottery: { en: "lottery", nl: "loting" },
  fits: { en: "Fits your settings", nl: "Past bij je instellingen" },
  open: { en: "Open home", nl: "Open woning" },
  applied: { en: "I applied", nl: "Ik heb gereageerd" },
  notForMe: { en: "Not for me", nl: "Niets voor mij" },
  whyTown: { en: "%(place)s is not one of the chosen towns.", nl: "%(place)s is niet een van de gekozen gemeenten." },
  whyRent: {
    en: "The rent of %(rent)s is above the maximum of %(max)s.",
    nl: "De huur van %(rent)s is hoger dan het maximum van %(max)s.",
  },
  unknownRent: { en: "The site does not give the basic rent.", nl: "De site geeft geen kale huur." },
} satisfies Record<string, Words>;

export const botWords =
  (lang: Lang) =>
  (name: keyof typeof WORDS, values: Values = {}) =>
    WORDS[name][lang].replace(/%\((\w+)\)s/g, (_, key) => String(values[key]));

export const euros = (lang: Lang) => (amount: number) =>
  lang === "nl" ? `€ ${amount.toLocaleString("nl-NL")}` : `€${amount.toLocaleString("en")}`;
