// The legal notice (mentions légales, required for a French site) and the privacy page. Their facts come from lib/site.ts; a publisher
// field nobody filled in shows as missing, so a gap is visible instead of guessed.
import { ReactNode } from "react";
import { COPY, HOST, Lang, PATHS, PUBLISHER } from "@/lib/site";
import { SiteFrame } from "./SiteFrame";

function Page({ lang, other, title, children }: { lang: Lang; other: string; title: string; children: ReactNode }) {
  return (
    <SiteFrame lang={lang} switchHref={other}>
      <article className="mx-auto max-w-[720px] px-4 py-12 sm:px-6 sm:py-16">
        <h1 className="text-xl font-semibold tracking-[-0.01em]">{title}</h1>
        <div className="mt-8 space-y-8">{children}</div>
      </article>
    </SiteFrame>
  );
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="text-md font-semibold">{title}</h2>
      <div className="mt-2 space-y-2 text-ink-soft">{children}</div>
    </section>
  );
}

const missing = (lang: Lang) => <span className="text-no">{lang === "fr" ? "à compléter" : "to be filled in"}</span>;
const field = (value: string | null, lang: Lang) => value ?? missing(lang);

export function LegalNotice({ lang }: { lang: Lang }) {
  const fr = lang === "fr";
  const optional = (row: [string, string | null]) => (row[1] ? [row] : []);
  const rows: [string, string | null][] = fr
    ? [["Éditeur", PUBLISHER.name.fr], ["Adresse", PUBLISHER.address], ["Immatriculation", PUBLISHER.registration], ...optional(["Capital social", PUBLISHER.capital]),
       ...optional(["TVA intracommunautaire", PUBLISHER.vat]), ["Directeur de la publication", PUBLISHER.director], ["Contact", PUBLISHER.email]]
    : [["Publisher", PUBLISHER.name.en], ["Address", PUBLISHER.address], ["Registration", PUBLISHER.registration], ...optional(["Share capital", PUBLISHER.capital]),
       ...optional(["EU VAT number", PUBLISHER.vat]), ["Publication director", PUBLISHER.director], ["Contact", PUBLISHER.email]];
  return (
    <Page lang={lang} other={PATHS[fr ? "en" : "fr"].legal} title={COPY[lang].footer.legal}>
      <Part title={fr ? "Éditeur du site" : "Who publishes this site"}>
        <dl className="grid gap-x-6 gap-y-1.5 sm:grid-cols-[200px_1fr]">
          {rows.map(([k, v]) => [<dt key={k} className="font-medium text-ink">{k}</dt>, <dd key={`${k}v`}>{field(v, lang)}</dd>])}
        </dl>
      </Part>
      <Part title={fr ? "Hébergeur" : "Host"}>
        <p>{HOST[lang]}</p>
      </Part>
      <Part title={fr ? "Propriété intellectuelle" : "Intellectual property"}>
        <p>{fr ? "Les textes du Code du travail cités par l'assistant proviennent de Légifrance et restent la propriété de leurs auteurs. Le reste du site appartient à l'éditeur."
               : "The labour code texts the assistant quotes come from Légifrance. The rest of the site belongs to the publisher."}</p>
      </Part>
    </Page>
  );
}

export function Privacy({ lang }: { lang: Lang }) {
  const fr = lang === "fr";
  return (
    <Page lang={lang} other={PATHS[fr ? "en" : "fr"].privacy} title={COPY[lang].footer.privacy}>
      <Part title={fr ? "Ce site" : "This site"}>
        <p>{fr ? "Les pages publiques ne déposent aucun cookie et n'utilisent ni mesure d'audience ni publicité."
               : "The public pages set no cookie and use no analytics or advertising."}</p>
        <p>{fr ? "Lorsque vous vous connectez, l'application dépose un seul cookie de session, nécessaire pour vous garder connecté. Il expire après 12 heures ou à la déconnexion."
               : "When you sign in, the app sets one session cookie, needed to keep you signed in. It expires after 12 hours or when you sign out."}</p>
        <p>{fr ? "Si vous nous écrivez pour créer un compte, nous utilisons votre e-mail uniquement pour vous répondre et ouvrir votre espace."
               : "If you write to us to create an account, we use your email only to reply and to open your workspace."}</p>
      </Part>
      <Part title={fr ? "Dans l'application" : "In the app"}>
        <p>{fr ? "Les données des salariés sont traitées pour le compte de l'entreprise qui utilise l'application : c'est elle le responsable de traitement, et c'est à elle de vous informer et de répondre à vos demandes."
               : "Employee data is processed on behalf of the company that uses the app: that company is the data controller, and it informs you and answers your requests."}</p>
        <p>{fr ? "Prestataires techniques : Amazon Web Services (hébergement, région Europe – Stockholm), Anthropic (le modèle d'IA de l'assistant, États-Unis), OpenAI (la recherche dans le règlement et le Code du travail, États-Unis)."
               : "Service providers: Amazon Web Services (hosting, Europe – Stockholm region), Anthropic (the assistant's AI model, United States), OpenAI (search in the policy and the labour code, United States)."}</p>
      </Part>
      <Part title={fr ? "Vos droits" : "Your rights"}>
        <p>{fr ? <>Vous pouvez demander l'accès, la rectification ou l'effacement de vos données en écrivant à {PUBLISHER.email}. Vous pouvez aussi saisir la CNIL (cnil.fr).</>
               : <>You can ask to see, correct or erase your data by writing to {PUBLISHER.email}. You can also complain to the CNIL (cnil.fr), the French data protection authority.</>}</p>
      </Part>
    </Page>
  );
}
