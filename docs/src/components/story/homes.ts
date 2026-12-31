// Made-up homes. `reason` says why a home does not fit someone who wants Delft or Rijswijk, up to €960.
export interface StoryHome {
  town: string;
  rent: string;
  reason?: string;
  site: "rijnmond" | "haaglanden";
  /** Also shown on a narrow screen, where there is less room. */
  narrow?: boolean;
}

export const HOMES: StoryHome[] = [
  { town: "Rotterdam", rent: "€702", reason: "Other town", site: "rijnmond", narrow: true },
  { town: "Delft", rent: "€1,310", reason: "Too expensive", site: "haaglanden", narrow: true },
  { town: "Schiedam", rent: "€780", reason: "Other town", site: "rijnmond" },
  { town: "Delft", rent: "€812", site: "haaglanden", narrow: true },
  { town: "Rijswijk", rent: "€745", reason: "Only for 65+", site: "haaglanden", narrow: true },
  { town: "Rijswijk", rent: "€1,190", reason: "Too expensive", site: "haaglanden" },
];
