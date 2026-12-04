// The product page a signed-out visitor sees at / (French) and /en. Static: no data, no script, no cookie.
import Link from "next/link";
import { BookOpen, CalendarDays, Check, UserPlus, Briefcase } from "lucide-react";
import { COPY, Lang, SIGNUP_MAIL } from "@/lib/site";
import { SiteFrame } from "./SiteFrame";

const ICONS = [CalendarDays, BookOpen, UserPlus, Briefcase];

export function Landing({ lang }: { lang: Lang }) {
  const t = COPY[lang];
  return (
    <SiteFrame lang={lang} switchHref={t.nav.switchHref}>
      {/* the promise, and an example of an answer next to it */}
      <section className="mx-auto grid max-w-[1080px] gap-10 px-4 pb-16 pt-12 sm:px-6 sm:pt-20 lg:grid-cols-[1.1fr_1fr] lg:items-center">
        <div>
          <h1 className="text-[34px] leading-[40px] font-semibold tracking-[-0.02em] sm:text-[42px] sm:leading-[48px]">{t.hero.title}</h1>
          <p className="mt-5 max-w-[560px] text-md text-ink-soft">{t.hero.lead}</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <a href={SIGNUP_MAIL(lang)} className="btn-primary h-11 px-5 text-md">{t.hero.cta}</a>
            <Link href="/login" className="btn-quiet h-11 px-5 text-md">{t.hero.secondary}</Link>
          </div>
          <p className="mt-3 max-w-[520px] text-sm text-ink-soft">{t.hero.ctaNote}</p>
        </div>
        <Example lang={lang} />
      </section>

      <section className="border-t border-rule bg-surface">
        <div className="mx-auto max-w-[1080px] px-4 py-16 sm:px-6">
          <h2 className="text-xl font-semibold tracking-[-0.01em]">{t.featuresTitle}</h2>
          <ul className="mt-8 grid gap-x-10 gap-y-8 md:grid-cols-2">
            {t.features.map((f, i) => {
              const Icon = ICONS[i];
              return (
                <li key={f.title} className="flex gap-4">
                  <span aria-hidden className="grid h-9 w-9 shrink-0 place-items-center rounded bg-dossier-tint text-dossier"><Icon size={18} strokeWidth={1.75} /></span>
                  <div>
                    <h3 className="text-md font-semibold">{f.title}</h3>
                    <p className="mt-1 text-ink-soft">{f.text}</p>
                  </div>
                </li>
              );
            })}
          </ul>
          <div className="mt-10 border-t border-rule pt-6">
            <h3 className="text-sm font-medium text-ink-soft">{t.alsoTitle}</h3>
            <ul className="mt-3 flex flex-wrap gap-x-6 gap-y-2">
              {t.also.map((a) => <li key={a} className="flex items-center gap-2"><Check size={16} className="text-dossier" aria-hidden />{a}</li>)}
            </ul>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-[1080px] px-4 py-16 sm:px-6">
        <h2 className="text-xl font-semibold tracking-[-0.01em]">{t.trustTitle}</h2>
        <dl className="mt-8 grid gap-px overflow-hidden rounded-lg border border-rule bg-rule sm:grid-cols-2">
          {t.trust.map((x) => (
            <div key={x.title} className="bg-surface p-6">
              <dt className="font-semibold">{x.title}</dt>
              <dd className="mt-1 text-ink-soft">{x.text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="border-t border-rule bg-surface">
        <div className="mx-auto grid max-w-[1080px] gap-12 px-4 py-16 sm:px-6 lg:grid-cols-2">
          <div>
            <h2 className="text-xl font-semibold tracking-[-0.01em]">{t.stepsTitle}</h2>
            <ol className="mt-6 space-y-5">
              {t.steps.map((s, i) => (
                <li key={s} className="flex gap-4">
                  <span aria-hidden className="grid h-7 w-7 shrink-0 place-items-center rounded-full border border-dossier text-sm font-semibold text-dossier">{i + 1}</span>
                  <p className="pt-0.5">{s}</p>
                </li>
              ))}
            </ol>
            <a href={SIGNUP_MAIL(lang)} className="btn-primary mt-8 h-11 px-5 text-md">{t.hero.cta}</a>
          </div>
          <div>
            <h2 className="text-xl font-semibold tracking-[-0.01em]">{t.faqTitle}</h2>
            <dl className="mt-6 divide-y divide-rule border-y border-rule">
              {t.faq.map((f) => (
                <div key={f.q} className="py-4">
                  <dt className="font-medium">{f.q}</dt>
                  <dd className="mt-1 text-ink-soft">{f.a}</dd>
                </div>
              ))}
            </dl>
          </div>
        </div>
      </section>
    </SiteFrame>
  );
}

// An example answer, drawn like the app draws it: the day tiles (DESIGN.md's one bold element) and the article it rests on.
function Example({ lang }: { lang: Lang }) {
  const t = COPY[lang].example;
  return (
    <figure className="panel p-5 sm:p-6" aria-label={t.label}>
      <p className="text-xs font-medium text-ink-faint">{t.label}</p>
      <p className="mt-3 ml-auto w-fit max-w-[90%] rounded-lg bg-dossier px-3.5 py-2.5 text-white">{t.question}</p>
      <div className="mt-4 max-w-[95%] rounded-lg border border-rule bg-paper px-3.5 py-3">
        <p>{t.answer}</p>
        <div className="mt-3" role="img" aria-label={t.tiles}>
          {/* 25 days a year: 12.5 taken (filled), 12.5 still available (open), one row at any width */}
          <div className="grid grid-cols-[repeat(25,minmax(0,12px))] gap-[3px]">
            {Array.from({ length: 13 }, (_, i) => (
              <span key={i} className={`aspect-square rounded-[2px] border ${i === 12 ? "border-dossier bg-[linear-gradient(90deg,#2B428F_50%,transparent_50%)]" : "border-dossier bg-dossier"}`} />
            ))}
            {Array.from({ length: 12 }, (_, i) => <span key={`u${i}`} className="aspect-square rounded-[2px] border border-rule-strong bg-surface" />)}
          </div>
          <p className="mt-1.5 text-xs text-ink-soft">{t.tiles}</p>
        </div>
        <p className="mt-3 inline-flex items-center gap-1.5 rounded border border-rule bg-surface px-2 py-1 text-sm text-dossier">
          <BookOpen size={14} aria-hidden />{t.source}
        </p>
      </div>
    </figure>
  );
}
