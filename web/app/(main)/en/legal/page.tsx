import type { Metadata } from "next";
import { LegalNotice } from "@/components/site/LegalPages";

export const metadata: Metadata = { title: "Legal notice – CognivexAI HR" };

export default function Legal() {
  return <LegalNotice lang="en" />;
}
