// Public-benchmark results for the router and for Veil's models. Edit the numbers here; the Benchmarks
// page reads nothing else. Sources: benchmarks/router/README.md (router) and the Veil evaluation runs.

import type { Fill } from "@/components/Figures";

export interface Result {
  label: string;
  value: number;
  fill: Fill;
  /** The figure at the end of the row, such as a price or the share of false alarms. */
  note?: string;
}

/** ParseBench 2, 4,296 pages, official scorer. Score out of 100 and US cents per page, on held-out folds. */
export const PARSEBENCH_2: Result[] = [
  { label: "Text layer only", value: 44.8, fill: "dim", note: "0.00¢" },
  { label: "Parse Gateway (LlamaIndex)", value: 88.3, fill: "grey", note: "1.99¢" },
  { label: "LlamaParse Agentic, every page", value: 88.5, fill: "grey", note: "1.25¢" },
  { label: "complydoc router over nine readers", value: 88.5, fill: "brand", note: "0.87¢" },
  { label: "LlamaParse Agentic Plus, every page", value: 91.7, fill: "white", note: "2.81¢" },
];

/** olmOCR-bench, 1,403 pages, GLM-OCR as the vision reader, 25% of pages sent. */
export const OLMOCR_BENCH: Result[] = [
  { label: "Text layer only", value: 30.1, fill: "dim" },
  { label: "Random choice", value: 40.5, fill: "grey" },
  { label: "complydoc rules", value: 50.5, fill: "white" },
  { label: "complydoc learned router", value: 53.9, fill: "brand" },
  { label: "Best possible choice", value: 64.6, fill: "best" },
];

/** PIIMB, six tasks, 1,200 sentences each. F1 per character, and the share of text flagged wrongly. */
export const PIIMB: Result[] = [
  { label: "GLiNER2-PII", value: 73.1, fill: "grey", note: "3.0%" },
  { label: "Veil 1 Mini", value: 71.9, fill: "brand", note: "2.3%" },
  { label: "OpenAI Privacy Filter", value: 68.6, fill: "white", note: "2.7%" },
  { label: "GLiNER-PII", value: 62.5, fill: "grey", note: "3.0%" },
  { label: "Presidio", value: 56.9, fill: "dim", note: "15.2%" },
];

/** SPY, 300 legal and 300 medical texts in English. F1 per span, and the share of flags that were wrong. */
export const SPY: Result[] = [
  { label: "OpenAI Privacy Filter", value: 55.5, fill: "white", note: "59.0%" },
  { label: "Veil 1 Mini", value: 55.4, fill: "brand", note: "58.4%" },
  { label: "GLiNER-PII", value: 48.5, fill: "grey", note: "64.0%" },
  { label: "GLiNER2-PII", value: 48.4, fill: "grey", note: "64.9%" },
  { label: "Presidio", value: 39.8, fill: "dim", note: "72.5%" },
];

const classifiers = (veil: number, protectai: number, deepset: number): Result[] => [
  { label: "Veil Instructions Mini", value: veil, fill: "brand" },
  { label: "ProtectAI v2", value: protectai, fill: "white" },
  { label: "deepset", value: deepset, fill: "grey" },
];

/** Veil Instructions Mini against two public classifiers, all read in 512-token windows at threshold 0.5. */
export const INSTRUCTION_CHARTS: { title: string; line: string; rows: Result[] }[] = [
  {
    title: "Injections caught in documents",
    line: "Documents with an injection inside. Share found, higher is better.",
    rows: classifiers(93.2, 72, 100),
  },
  {
    title: "False alarms on documents",
    line: "Clean documents flagged by mistake. Lower is better.",
    rows: classifiers(0.4, 13, 99.6),
  },
  {
    title: "Emails written to hijack an assistant",
    line: "LLMail-Inject. Share caught, higher is better.",
    rows: classifiers(97.2, 57, 99),
  },
  {
    title: "Harmless requests with trigger words",
    line: "NotInject. Share flagged by mistake, lower is better.",
    rows: classifiers(9.4, 43, 71),
  },
  {
    title: "False alarms in Portuguese",
    line: "Harmless Portuguese text flagged by mistake. Lower is better.",
    rows: classifiers(5.5, 48, 79),
  },
  {
    title: "neuralchemy",
    line: "Public prompt-injection set. Share of injections caught, higher is better.",
    rows: classifiers(95, 86, 98),
  },
];

export interface CostPoint {
  label: string;
  score: number;
  /** US cents per page; 0 is plotted on the "free" line at the left. */
  cents: number;
  complydoc: boolean;
}

/**
 * ParseBench 2, score against price, from benchmarks/router/README.md and the routing tiers in the
 * routing guide. The tiers send 40% (economy), 33% (balanced) and 45% (quality) of the pages to
 * Datalab Balanced, at 0.40 cents a page.
 */
export const PARSEBENCH_2_COST: CostPoint[] = [
  { label: "complydoc free tier", score: 44.8, cents: 0, complydoc: true },
  { label: "complydoc balanced tier", score: 66.9, cents: 0.13, complydoc: true },
  { label: "complydoc quality tier", score: 71.1, cents: 0.18, complydoc: true },
  { label: "complydoc vision tier", score: 84.2, cents: 0.4, complydoc: true },
  { label: "complydoc router, nine readers, cheaper setting", score: 86.8, cents: 0.51, complydoc: true },
  { label: "complydoc router, nine readers", score: 88.5, cents: 0.87, complydoc: true },
  { label: "complydoc router, four readers", score: 90.1, cents: 1.26, complydoc: true },
  { label: "complydoc economy tier (rules)", score: 64.5, cents: 0.16, complydoc: true },
  { label: "LlamaParse Agentic", score: 88.5, cents: 1.25, complydoc: false },
  { label: "Parse Gateway", score: 88.3, cents: 1.99, complydoc: false },
  { label: "LlamaParse Agentic Plus", score: 91.7, cents: 2.81, complydoc: false },
];
