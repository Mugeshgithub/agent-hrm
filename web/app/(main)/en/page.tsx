import type { Metadata } from "next";
import { Landing } from "@/components/site/Landing";
import { COPY } from "@/lib/site";

export const metadata: Metadata = {
  title: "CognivexAI HR – the HR assistant for companies with no HR team",
  description: COPY.en.hero.lead,
  alternates: { canonical: "/en", languages: { fr: "/", en: "/en" } },
};

export default function SiteEn() {
  return <Landing lang="en" />;
}
