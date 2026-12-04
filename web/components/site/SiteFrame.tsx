// The public site's frame: the brand, sign-in and the language switch on top; legal links below. A server component: no script needed.
import Link from "next/link";
import { ReactNode } from "react";
import { COPY, Lang, PATHS } from "@/lib/site";

export function SiteFrame({ lang, switchHref, children }: { lang: Lang; switchHref: string; children: ReactNode }) {
  const t = COPY[lang];
  const p = PATHS[lang];
  return (
    <div lang={lang} className="min-h-screen bg-paper flex flex-col">
      <header className="border-b border-rule bg-surface">
        <div className="mx-auto flex h-14 max-w-[1080px] items-center gap-3 px-4 sm:px-6">
          <Link href={p.home} className="flex items-center gap-2" aria-label="CognivexAI">
            <span aria-hidden className="grid h-8 w-8 place-items-center rounded bg-dossier text-white font-semibold">C</span>
            <span className="text-md font-semibold">CognivexAI</span>
          </Link>
          <nav className="ml-auto flex items-center gap-1">
            <Link href={switchHref} hrefLang={lang === "fr" ? "en" : "fr"} className="btn-ghost h-9">{t.nav.switchTo}</Link>
            <Link href="/login" className="btn-quiet h-9">{t.nav.signIn}</Link>
          </nav>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-rule bg-surface">
        <div className="mx-auto flex max-w-[1080px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-6 text-sm text-ink-soft sm:px-6">
          <span>© {new Date().getFullYear()} CognivexAI</span>
          <Link href={p.legal} className="hover:text-ink">{t.footer.legal}</Link>
          <Link href={p.privacy} className="hover:text-ink">{t.footer.privacy}</Link>
          <Link href="/login" className="hover:text-ink">{t.footer.signIn}</Link>
        </div>
      </footer>
    </div>
  );
}
