import type { Metadata } from "next";
import { LegalNotice } from "@/components/site/LegalPages";

export const metadata: Metadata = { title: "Mentions légales – CognivexAI RH" };

export default function MentionsLegales() {
  return <LegalNotice lang="fr" />;
}
