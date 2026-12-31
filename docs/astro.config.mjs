import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";
import rehypeRelativeMarkdownLinks from "astro-rehype-relative-markdown-links";
import starlightLinksValidator from "starlight-links-validator";

const base = "/woonalert";
const group = (label, english, directory) => ({ label, translations: { en: english }, items: [{ autogenerate: { directory } }] });

export default defineConfig({
  site: "https://diegoheer.github.io",
  base,
  // Pages link to each other as relative .md files, so the links also work on GitHub.
  markdown: { rehypePlugins: [[rehypeRelativeMarkdownLinks, { collectionBase: false, base }]] },
  integrations: [
    starlight({
      title: "Woonalert",
      defaultLocale: "root",
      locales: { root: { label: "Nederlands", lang: "nl" }, en: { label: "English", lang: "en" } },
      logo: { src: "./public/favicon.svg" },
      customCss: ["./src/styles/tokens.css", "./src/styles/docs.css"],
      social: [{ icon: "github", label: "GitHub", href: "https://github.com/DiegoHeer/woonalert" }],
      editLink: { baseUrl: "https://github.com/DiegoHeer/woonalert/edit/main/docs/" },
      lastUpdated: true,
      plugins: [starlightLinksValidator()],
      sidebar: [
        group("Aan de slag", "Get started", "getting-started"),
        group("Loginservers", "Sign-in guides", "sign-in"),
        group("Woonalert gebruiken", "Use woonalert", "use"),
        group("Je server", "Run your server", "server"),
        group("Naslag", "Reference", "reference"),
        group("Meehelpen", "Contributing", "contributing"),
      ],
    }),
  ],
});
