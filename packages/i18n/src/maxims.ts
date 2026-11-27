/**
 * Утверждённый список латинских изречений для фонового слоя (AGENTS.md §9).
 * Латынь одинакова для всех языков, переводы лежат в messages/*.json (backdrop.maxims.<id>).
 * Добавлять новые фразы можно только после проверки юристом или латинистом.
 * Порядок: первая фраза показывается статично при prefers-reduced-motion.
 */
export const MAXIMS = [
  { id: "vigilantibus", latin: "Vigilantibus et non dormientibus iura subveniunt" },
  { id: "pacta", latin: "Pacta sunt servanda" },
  { id: "suum", latin: "Suum cuique" },
  { id: "audiatur", latin: "Audiatur et altera pars" },
  { id: "ubi", latin: "Ubi ius, ibi remedium" },
  { id: "dura", latin: "Dura lex, sed lex" },
  { id: "res", latin: "Res iudicata pro veritate accipitur" },
  { id: "ei", latin: "Ei incumbit probatio qui dicit, non qui negat" },
] as const;

export type MaximId = (typeof MAXIMS)[number]["id"];
