// Made-up homes. `reason` says why a home does not fit someone who wants Delft or Rijswijk, up to €960.
export interface StoryHome {
  town: string;
  rent: number;
  reason?: "town" | "rent" | "age";
  site: "rijnmond" | "haaglanden";
  /** Also shown on a narrow screen, where there is less room. */
  narrow?: boolean;
}

export const HOMES: StoryHome[] = [
  { town: "Rotterdam", rent: 702, reason: "town", site: "rijnmond", narrow: true },
  { town: "Delft", rent: 1310, reason: "rent", site: "haaglanden", narrow: true },
  { town: "Schiedam", rent: 780, reason: "town", site: "rijnmond" },
  { town: "Delft", rent: 812, site: "haaglanden", narrow: true },
  { town: "Rijswijk", rent: 745, reason: "age", site: "haaglanden", narrow: true },
  { town: "Rijswijk", rent: 1190, reason: "rent", site: "haaglanden" },
];
