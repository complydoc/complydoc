// PLACEHOLDER: every entry here is provisional until the router and Veil Instructions
// finish training and real runs replace them. The site must not be published with these.
import p3 from "@/assets/hard/placeholder-p3.png";

export type HardDoc = {
  id: string;
  name: string;
  kind: string;
  page: { image: string; number: number; alt: string };
  /** What cd.load gave back for the page shown. */
  output: string;
  facts: { name: string; value: string }[];
  readers: { reader: string; pages: number }[];
};

export const HARD_DOCS: HardDoc[] = [
  {
    id: "annual-report",
    name: "Annual report",
    kind: "245 pages, tables with merged headers, charts drawn as images",
    page: {
      image: p3,
      number: 3,
      alt: "A financial summary page with a table whose headers span two levels: revenue and operating profit, each for 2024 and 2025",
    },
    output: `| Division    | Revenue 2024 | Revenue 2025 | Profit 2024 | Profit 2025 |
|-------------|-------------:|-------------:|------------:|------------:|
| Warehousing |         21.4 |         24.1 |         3.2 |         3.9 |
| Freight     |         18.7 |         20.6 |         2.1 |         2.4 |
| Last mile   |          9.8 |         11.3 |         0.6 |         0.9 |
| Consulting  |          2.4 |          2.9 |         0.4 |         0.5 |
| Total       |         52.3 |         58.9 |         6.3 |         7.7 |

Prepared by ••••• ••••••• for ••••••• ••••••• Ltd.`,
    facts: [
      { name: "Read right", value: "96%" },
      { name: "Masked", value: "233" },
      { name: "Cost", value: "$1.25" },
      { name: "All vision", value: "$1.57" },
    ],
    readers: [
      { reader: "Text layer", pages: 181 },
      { reader: "OCR", pages: 4 },
      { reader: "Vision", pages: 60 },
    ],
  },
  {
    id: "manual",
    name: "Building instructions",
    kind: "120 pages, almost no text, every step a picture",
    page: {
      image: p3,
      number: 3,
      alt: "Placeholder page",
    },
    output: `Step 14: attach the two 2×4 plates to the base, studs facing up.`,
    facts: [
      { name: "Read right", value: "91%" },
      { name: "Masked", value: "0" },
      { name: "Cost", value: "$0.84" },
      { name: "All vision", value: "$0.96" },
    ],
    readers: [
      { reader: "Text layer", pages: 12 },
      { reader: "OCR", pages: 0 },
      { reader: "Vision", pages: 108 },
    ],
  },
  {
    id: "invoices",
    name: "Scanned invoices",
    kind: "36 pages, phone photos, stamps and handwriting",
    page: {
      image: p3,
      number: 3,
      alt: "Placeholder page",
    },
    output: `Invoice 2026-0412 · Total due €1,840.00 · IBAN •••• •••• •••• •••• ••54 32`,
    facts: [
      { name: "Read right", value: "94%" },
      { name: "Masked", value: "71" },
      { name: "Cost", value: "$0.09" },
      { name: "All vision", value: "$0.23" },
    ],
    readers: [
      { reader: "Text layer", pages: 0 },
      { reader: "OCR", pages: 29 },
      { reader: "Vision", pages: 7 },
    ],
  },
];
