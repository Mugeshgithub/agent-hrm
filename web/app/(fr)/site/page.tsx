// The French product page. Visitors reach it at "/" (middleware.ts shows it to anyone not signed in); its own address only exists for that.
import type { Metadata } from "next";
import { Landing } from "@/components/site/Landing";
import { COPY } from "@/lib/site";

export const metadata: Metadata = {
  title: "CognivexAI RH – l'assistant RH des entreprises sans service RH",
  description: COPY.fr.hero.lead,
  alternates: { canonical: "/", languages: { fr: "/", en: "/en" } },
};

export default function SiteFr() {
  return <Landing lang="fr" />;
}
