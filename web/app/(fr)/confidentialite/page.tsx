import type { Metadata } from "next";
import { Privacy } from "@/components/site/LegalPages";

export const metadata: Metadata = { title: "Confidentialité – CognivexAI RH" };

export default function Confidentialite() {
  return <Privacy lang="fr" />;
}
