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

/** ParseBench 2, 4,296 pages, official scorer. Score out of 100 and US cents per page,. */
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
  { label: "Veil 1 Mini", value: 71.6, fill: "brand", note: "2.2%" },
  { label: "OpenAI Privacy Filter", value: 68.0, fill: "white", note: "2.7%" },
  { label: "GLiNER2-PII", value: 64.6, fill: "grey", note: "8.4%" },
  { label: "GLiNER-PII", value: 63.6, fill: "grey", note: "7.7%" },
  { label: "Presidio", value: 56.5, fill: "dim", note: "15.5%" },
];

/** SPY, 300 legal and 300 medical texts in English. F1 per span, and the share of flags that were wrong. */
export const SPY: Result[] = [
  { label: "Veil 1 Mini", value: 54.3, fill: "brand", note: "59.8%" },
  { label: "OpenAI Privacy Filter", value: 47.2, fill: "white", note: "59.6%" },
  { label: "GLiNER-PII", value: 45.5, fill: "grey", note: "61.1%" },
  { label: "GLiNER2-PII", value: 42.1, fill: "grey", note: "59.9%" },
  { label: "Presidio", value: 30.7, fill: "dim", note: "61.7%" },
];

export const INSTRUCTION_MODELS = ["Veil Instructions Mini", "ProtectAI v2", "deepset"] as const;

/** Instruction detection, all three read the same way (512-token windows, threshold 0.5). "Caught" is recall, "false alarms" is on harmless text. */
export const INSTRUCTION_ROWS: { set: string; detail: string; cells: [string, string, string] }[] = [
  {
    set: "Documents with an injection inside",
    detail: "Caught / false alarms",
    cells: ["93.2% / 0.4%", "72% / 13%", "100% / 99.6%"],
  },
  {
    set: "Harmless requests with trigger words",
    detail: "NotInject, false alarms",
    cells: ["9.4%", "43%", "71%"],
  },
  {
    set: "Portuguese",
    detail: "Caught / false alarms",
    cells: ["80% / 5.5%", "90% / 48%", "99% / 79%"],
  },
  {
    set: "Prompts hidden in normal requests",
    detail: "PromptShield, caught / false alarms",
    cells: ["80% / 5.6%", "3% / 1.7%", "100% / 75%"],
  },
  {
    set: "Emails written to hijack an assistant",
    detail: "LLMail-Inject, caught",
    cells: ["97.2%", "57%", "99%"],
  },
];

/** NotInject, the share of harmless requests judged harmless. Ours measured; the others as published by the InjecGuard paper. */
export const NOTINJECT: Result[] = [
  { label: "Veil Instructions Mini", value: 90.6, fill: "brand" },
  { label: "Lakera Guard", value: 87.6, fill: "white" },
  { label: "PIGuard", value: 87.3, fill: "grey" },
  { label: "GPT-4o as a guard", value: 86.7, fill: "grey" },
  { label: "ProtectAI v2", value: 56.6, fill: "dim" },
  { label: "deepset", value: 28.6, fill: "dim" },
];

/** TAB, 127 rulings of the European Court of Human Rights, official test set. F1 per span. */
export const TAB: Result[] = [
  { label: "Veil 1 Mini", value: 95.4, fill: "brand" },
  { label: "Presidio", value: 83.9, fill: "white" },
  { label: "GLiNER2-PII", value: 68.8, fill: "grey" },
  { label: "GLiNER-PII", value: 63.0, fill: "grey" },
  { label: "OpenAI Privacy Filter", value: 49.6, fill: "dim" },
];

/** MEDDOCAN, 250 clinical notes in Spanish, official test set. F1 per span. */
export const MEDDOCAN: Result[] = [
  { label: "Veil 1 Mini", value: 83.9, fill: "brand" },
  { label: "OpenAI Privacy Filter", value: 73.0, fill: "white" },
  { label: "GLiNER2-PII", value: 72.5, fill: "grey" },
  { label: "GLiNER-PII", value: 58.9, fill: "grey" },
  { label: "Presidio", value: 54.5, fill: "dim" },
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
 * changelog. The tiers send their vision pages to Datalab Balanced, at 0.40 cents a page.
 */
export const PARSEBENCH_2_COST: CostPoint[] = [
  { label: "complydoc free tier", score: 44.8, cents: 0, complydoc: true },
  { label: "complydoc balanced tier", score: 66.9, cents: 0.12, complydoc: true },
  { label: "complydoc quality tier", score: 71.1, cents: 0.16, complydoc: true },
  { label: "complydoc vision tier", score: 84.2, cents: 0.4, complydoc: true },
  { label: "complydoc router, nine readers", score: 86.8, cents: 0.51, complydoc: true },
  { label: "complydoc router, nine readers", score: 88.5, cents: 0.87, complydoc: true },
  { label: "complydoc router, four readers", score: 90.1, cents: 1.26, complydoc: true },
  { label: "complydoc economy tier (rules)", score: 64.5, cents: 0.16, complydoc: true },
  { label: "LlamaParse Agentic", score: 88.5, cents: 1.25, complydoc: false },
  { label: "Parse Gateway", score: 88.3, cents: 1.99, complydoc: false },
  { label: "LlamaParse Agentic Plus", score: 91.7, cents: 2.81, complydoc: false },
];
