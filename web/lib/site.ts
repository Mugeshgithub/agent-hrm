// The public site's words, in French and English. Every claim here is something the app does today: check it against the app before
// adding one ("ask anything", payroll and self-serve sign-up are not, yet).
export type Lang = "fr" | "en";

// Who publishes the site (mentions légales), as given by the publisher, never guessed. A required field left null shows as missing on the
// page; capital and vat are shown only when set (a sole trader has no share capital).
export const PUBLISHER = {
  name: { fr: "Cognivexai, Mugesh Murugaiyan, entrepreneur individuel (EI)", en: "Cognivexai, Mugesh Murugaiyan, sole trader (entrepreneur individuel, EI)" },
  address: "5 rue du Centre, 93160 Noisy-le-Grand, France" as string | null,
  registration: "SIREN 944 458 710, SIRET 944 458 710 00018" as string | null,
  capital: null as string | null,           // share capital: a company only
  vat: null as string | null,               // intra-EU VAT number, if any
  director: "Mugesh Murugaiyan" as string | null,
  email: "hr@cognivexai.eu",
};

export const HOST = {
  fr: "Amazon Web Services EMEA SARL, 38 avenue John F. Kennedy, L-1855 Luxembourg. Serveurs dans la région AWS Europe (Stockholm).",
  en: "Amazon Web Services EMEA SARL, 38 avenue John F. Kennedy, L-1855 Luxembourg. Servers in the AWS Europe (Stockholm) region.",
};

export const SIGNUP_MAIL = (lang: Lang) =>
  `mailto:${PUBLISHER.email}?subject=${encodeURIComponent(lang === "fr" ? "Créer un compte CognivexAI RH" : "Create a CognivexAI HR account")}`;

export const PATHS = {
  fr: { home: "/", legal: "/mentions-legales", privacy: "/confidentialite" },
  en: { home: "/en", legal: "/en/legal", privacy: "/en/privacy" },
};

export const COPY = {
  fr: {
    nav: { signIn: "Se connecter", switchTo: "English", switchHref: "/en" },
    hero: {
      title: "L'assistant RH des entreprises françaises sans service RH",
      lead: "Congés, bulletins de paie, arrivée des nouveaux et recrutement, au même endroit. Un assistant répond à vos salariés à partir de votre règlement et du Code du travail, en citant l'article. Une personne valide chaque décision.",
      cta: "Créer votre compte",
      ctaNote: "L'ouverture des comptes se fait sur demande pour l'instant : écrivez-nous et nous ouvrons l'espace de votre entreprise.",
      secondary: "Se connecter",
    },
    example: {
      label: "Exemple",
      question: "Combien de jours de congés payés me reste-t-il, et comment sont-ils acquis ?",
      answer: "Il vous reste 12,5 jours de congés payés. Vous en acquérez 2,5 jours ouvrables par mois de travail effectif.",
      source: "Code du travail, article L3141-3",
      tiles: "Congés payés : 12,5 jours disponibles",
    },
    featuresTitle: "Ce que fait l'application",
    features: [
      { title: "Congés et validations", text: "Chacun voit son solde et pose ses congés. Le manager valide en voyant qui d'autre est absent ces jours-là. Les jours fériés et les week-ends sont comptés par le système, pas devinés." },
      { title: "Droit du travail, avec la source", text: "L'assistant répond à partir de votre règlement, de votre convention collective et du Code du travail, vérifié chaque nuit sur Légifrance. Chaque réponse cite l'article. S'il ne trouve pas, il le dit et transmet aux RH." },
      { title: "Arrivée des nouveaux", text: "Un lien d'accueil avant le premier jour, une liste de tâches, des documents lus et vérifiés, un contrat préparé par les RH et approuvé par le manager." },
      { title: "Recrutement", text: "Offres, page carrières, suivi des candidatures avec un assistant pour les candidats. Le résumé d'une candidature cite le CV mot pour mot. Aucun classement ni score des candidats : une personne décide." },
    ],
    alsoTitle: "Et aussi",
    also: ["Bulletins de paie consultables par chacun", "Demandes RH suivies jusqu'à la réponse", "Annuaire et règlement intérieur", "Journal des consultations RH"],
    trustTitle: "Conçu pour qu'on puisse lui faire confiance",
    trust: [
      { title: "Rien ne change sans vous", text: "L'assistant propose ; la personne confirme sur une carte avant que quoi que ce soit soit créé ou validé." },
      { title: "Les chiffres viennent du système", text: "Un solde ou un montant n'est affiché que si un outil l'a renvoyé. Le code le vérifie à chaque réponse." },
      { title: "Les sujets sensibles vont à une personne", text: "Harcèlement, santé, litige : l'assistant ne conseille pas, il transmet aux RH." },
      { title: "Hébergé en Europe", text: "Application et données sur AWS, région Europe (Stockholm)." },
    ],
    stepsTitle: "Comment démarrer",
    steps: ["Écrivez-nous : nous ouvrons l'espace de votre entreprise.", "Ajoutez votre équipe, votre règlement et, si vous en avez une, votre convention collective.", "Vos salariés posent leurs questions et leurs demandes ; vous validez."],
    faqTitle: "Questions fréquentes",
    faq: [
      { q: "Pour qui ?", a: "Les entreprises françaises qui n'ont pas de service RH, ou une seule personne pour tout." },
      { q: "Combien ça coûte ?", a: "Tarifs sur demande pendant l'ouverture." },
      { q: "Est-ce que ça remplace un conseil juridique ?", a: "Non. L'assistant cite les textes et transmet ce qui demande un avis. Pour un litige, consultez un avocat ou votre expert-comptable." },
      { q: "Fait-il la paie ?", a: "Non. Il affiche les bulletins de paie ; il ne les calcule pas." },
    ],
    footer: { legal: "Mentions légales", privacy: "Confidentialité", signIn: "Se connecter" },
  },
  en: {
    nav: { signIn: "Sign in", switchTo: "Français", switchHref: "/" },
    hero: {
      title: "The HR assistant for French companies with no HR team",
      lead: "Time off, payslips, onboarding and hiring in one place. An assistant answers your employees from your own policy and the French labour code, and cites the article. A person approves every decision.",
      cta: "Create your account",
      ctaNote: "Accounts are opened on request for now: write to us and we'll open your company's workspace.",
      secondary: "Sign in",
    },
    example: {
      label: "Example",
      question: "How many days of paid leave do I have left, and how do I earn them?",
      answer: "You have 12.5 days of paid leave left. You earn 2.5 working days for each month worked.",
      source: "French labour code, article L3141-3",
      tiles: "Paid leave: 12.5 days available",
    },
    featuresTitle: "What it does",
    features: [
      { title: "Time off and approvals", text: "Everyone sees their balance and books time off. Managers approve while seeing who else is off those days. Public holidays and weekends are counted by the system, never guessed." },
      { title: "Labour law, with the source", text: "The assistant answers from your policy, your collective agreement and the French labour code, checked against Légifrance every night. Every answer cites the article. When it can't find one, it says so and passes the question to HR." },
      { title: "Onboarding", text: "A welcome link before day one, a checklist, documents read and checked, and a contract written by HR and approved by the manager." },
      { title: "Hiring", text: "Job posts, a careers page, and application tracking with an assistant for candidates. An application summary quotes the CV word for word. No ranking or scoring of candidates: a person decides." },
    ],
    alsoTitle: "Also",
    also: ["Payslips each person can read", "HR requests tracked until answered", "Directory and handbook", "A log of what HR looked at"],
    trustTitle: "Built to be trusted",
    trust: [
      { title: "Nothing changes without you", text: "The assistant proposes; the person confirms on a card before anything is created or approved." },
      { title: "Figures come from the system", text: "A balance or an amount is shown only when a tool returned it. Code checks every answer." },
      { title: "Sensitive matters go to a person", text: "Harassment, health, a dispute: the assistant gives no advice and passes it to HR." },
      { title: "Hosted in Europe", text: "The app and its data are on AWS, in the Europe (Stockholm) region." },
    ],
    stepsTitle: "How to start",
    steps: ["Write to us: we open your company's workspace.", "Add your team, your policy and, if you have one, your collective agreement.", "Your employees ask questions and make requests; you approve."],
    faqTitle: "Questions",
    faq: [
      { q: "Who is it for?", a: "French companies with no HR department, or one person doing all of it." },
      { q: "How much does it cost?", a: "Pricing on request while we open." },
      { q: "Does it replace legal advice?", a: "No. The assistant cites the texts and passes on anything that needs an opinion. For a dispute, ask a lawyer or your accountant." },
      { q: "Does it run payroll?", a: "No. It shows payslips; it doesn't calculate them." },
    ],
    footer: { legal: "Legal notice", privacy: "Privacy", signIn: "Sign in" },
  },
};
