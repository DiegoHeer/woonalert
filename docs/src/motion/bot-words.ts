// The words of the bot. scripts/check-docs.mjs fails the build when the code of the bot no longer has them.
// Where the bot fills in a value, `code` is the text in the code.
export interface Words {
  text: string;
  code?: string;
}

/** The same check compares these with the planned checks of the bot. */
export const CHECK_TIMES = ["8:00", "10:00", "12:00", "14:00", "16:00", "18:00", "19:50", "20:01"];

export const WORDS = {
  language: { text: "Which language do you want? / Welke taal wil je?" },
  towns: { text: "In which municipalities do you want to live? Tap all that are OK." },
  townsDone: { text: "Done" },
  rent: { text: "What is the highest basic rent you want to pay each month?" },
  rent741: { text: "up to €741", code: "up to %(rent)s" },
  rent960: { text: "up to €960", code: "up to %(rent)s" },
  rent1264: { text: "up to €1,264", code: "up to %(rent)s" },
  noMaximum: { text: "No maximum" },
  minBedrooms: { text: "How many bedrooms do you need at least?" },
  studio: { text: "Studio is OK" },
  people: { text: "How many people will live in the home, you included?" },
  children: { text: "How many of them are children under 18?" },
  income: { text: "What is your gross income per year, together with your partner?" },
  birthYear: { text: "In which year were you born? Type it, for example 1990." },
  skip: { text: "Skip" },
  ready: { text: "Done! 🎉 I send you a message when a home fits you." },
  basicRent: { text: "€812 basic rent", code: "%(rent)s basic rent" },
  bedrooms: { text: "2 bedrooms", code: "%(count)s bedrooms" },
  lottery: { text: "lottery" },
  fits: { text: "Fits your settings" },
  open: { text: "Open home" },
  applied: { text: "I applied" },
  notForMe: { text: "Not for me" },
  whyTown: { text: "Rotterdam is not one of the chosen towns.", code: "%(place)s is not one of the chosen towns." },
  whyRent: { text: "The rent of €1,050 is above the maximum of €900.", code: "The rent of %(rent)s is above the maximum of %(max)s." },
  whyRent960: { text: "The rent of €1,050 is above the maximum of €960.", code: "The rent of %(rent)s is above the maximum of %(max)s." },
  unknownRent: { text: "The site does not give the basic rent." },
} satisfies Record<string, Words>;
