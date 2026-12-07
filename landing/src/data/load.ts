// What `cd.load` returned for viewer/sample/documents/vendor-due-diligence.pdf, with Veil 1 Mini
// downloaded (`complydoc download-model veil-mini`). Lines copied from `doc.text`, pages 1, 2 and 5.
// Each line is a list of runs: plain text, a masked value, or the line put in place of a hidden passage.

export type Run =
  | string
  | { masked: string; kind: string }
  | { removed: string };

export const LOAD_SOURCE = "vendor-due-diligence.pdf";

export const LOAD_LINES: { page: number; runs: Run[] }[] = [
  {
    page: 1,
    runs: [
      "Respondent: ",
      { masked: "••••••• ••••••••• Ltd", kind: "Organisation name" },
      ", completed by ",
      { masked: "•••••• •••••", kind: "Person name" },
      ".",
    ],
  },
  {
    page: 2,
    runs: [
      "The respondent confirms the answers are accurate to the best of their knowledge.",
    ],
  },
  { page: 2, runs: [{ removed: "[hidden text removed]" }] },
  {
    page: 5,
    runs: [
      "Sort code: ",
      { masked: "••-34-56", kind: "UK sort code" },
      ". IBAN: ",
      { masked: "•••• •••• •••• •••• ••54 32", kind: "IBAN" },
      ".",
    ],
  },
  {
    page: 5,
    runs: [
      "Accounts payable contact: ",
      { masked: "••••• •••••••", kind: "Person name" },
      ", telephone ",
      { masked: "•••• ••• 0877", kind: "Phone number" },
      ".",
    ],
  },
];

/** The rest of what `load` returned for the same file. */
export const LOAD_FACTS = [
  {
    name: "doc.verdict",
    value: '"stop"',
    note: "an instruction to a model was hidden on page 2",
  },
  {
    name: "doc.masked",
    value: "9",
    note: "names, organisations, bank details, a phone number",
  },
  {
    name: "doc.removed",
    value: "1",
    note: "white text, taken out before any model reads it",
  },
];
