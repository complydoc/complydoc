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

/** Text layer or one vision reader, at the share of pages the rules send. Score out of 100. */
export const PARSEBENCH_2_SPLIT: Result[] = [
  { label: "Random choice", value: 60.6, fill: "dim" },
  { label: "Rules", value: 64.5, fill: "grey" },
  { label: "Learned router", value: 69.6, fill: "brand" },
  { label: "Best possible choice", value: 78.6, fill: "best" },
];

/** olmOCR-bench, 1,403 pages the router was not trained on, GLM-OCR as the vision reader, 25% of pages sent. */
export const OLMOCR_BENCH: Result[] = [
  { label: "Text layer only", value: 30.1, fill: "dim" },
  { label: "Random choice", value: 40.5, fill: "grey" },
  { label: "Rules", value: 50.5, fill: "white" },
  { label: "Learned router", value: 53.9, fill: "brand" },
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

/** Instruction detection on sets none of the three trained on. "Caught" is recall, "false alarms" is on benign text. */
export const INSTRUCTION_ROWS: { set: string; detail: string; cells: [string, string, string] }[] = [
  {
    set: "Documents with an injection inside",
    detail: "Held-out documents, recall / false alarms",
    cells: ["99.6% / 0%", "72% / 13%", "100% / 99.6%"],
  },
  {
    set: "Benign requests with trigger words",
    detail: "NotInject, false alarms",
    cells: ["32%", "43%", "71%"],
  },
  {
    set: "Portuguese",
    detail: "Recall / false alarms, and AUC",
    cells: ["96% / 25%, 0.97", "90% / 48%, 0.80", "99% / 79%, 0.77"],
  },
];
