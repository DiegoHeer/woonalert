/** Dutch pages have no language in their address, English ones start with `en/`. */
export type Lang = "nl" | "en";

export const base = `${import.meta.env.BASE_URL.replace(/\/$/, "")}/`;
export const home = (lang: Lang) => (lang === "en" ? `${base}en/` : base);
export const langOf = (url: URL): Lang => (url.pathname.startsWith(home("en")) ? "en" : "nl");
