// The French public pages have a root layout of their own so the page says lang="fr": with the app's lang="en", browsers offered to
// "translate from English" and screen readers read French with English sounds. Same styles as the rest.
import "../globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "CognivexAI RH", description: "L'assistant RH des entreprises françaises sans service RH" };

export default function FrenchLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fr">
      <body>{children}</body>
    </html>
  );
}
