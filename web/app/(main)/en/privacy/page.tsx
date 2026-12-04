import type { Metadata } from "next";
import { Privacy } from "@/components/site/LegalPages";

export const metadata: Metadata = { title: "Privacy – CognivexAI HR" };

export default function PrivacyEn() {
  return <Privacy lang="en" />;
}
