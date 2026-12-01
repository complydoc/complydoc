// Held-out results of complydoc's router study.

/** Tests passed (%) and the vision model's price (USD per 1,000 pages) for one way to read every page. */
export interface Policy {
  name: string;
  passed: number;
  cost: number;
}

export interface Benchmark {
  name: string;
  pages: number;
  policies: Policy[];
  router: Policy;
  vision: Policy;
  /** Router minus vision, in points, with its 95% interval. */
  gap: string;
}

const benchmark = (
  name: string,
  pages: number,
  gap: string,
  scores: Record<"unstructured" | "layer" | "router" | "vision" | "best", [number, number]>,
): Benchmark => {
  const policy = (label: string, [passed, cost]: [number, number]): Policy => ({ name: label, passed, cost });
  const router = policy("complydoc router", scores.router);
  const vision = policy("Vision model on every page", scores.vision);
  return {
    name,
    pages,
    gap,
    router,
    vision,
    policies: [
      policy("Unstructured auto", scores.unstructured),
      policy("Vision model on scans only", scores.layer),
      router,
      vision,
      policy("Best possible routing", scores.best),
    ],
  };
};

export const BENCHMARKS: Benchmark[] = [
  benchmark("ParseBench", 229, "2.2 points behind the vision model (95% interval 0.3 to 4.8)", {
    unstructured: [56.9, 0],
    layer: [64.6, 0.12],
    router: [75.0, 0.28],
    vision: [77.2, 0.64],
    best: [78.8, 0.43],
  }),
  benchmark("olmOCR-bench", 180, "5.3 points behind the vision model (95% interval 0.7 to 9.9)", {
    unstructured: [36.4, 0],
    layer: [66.3, 0.21],
    router: [67.5, 0.28],
    vision: [72.8, 0.84],
    best: [76.2, 0.36],
  }),
];

/** Where Router C sends 3,073 pages of PDFs from the open web, and why. Percent of the pages. */
export const WEB_PAGES = { text: 69.2, noLayer: 11.7, table: 12.1, picture: 4.8, notText: 2.2 };

/** Questions answered (%) when the text layer lost the sentence and the vision model kept it. */
export const LOST_SENTENCE = { text: 50.0, vision: 87.6, questions: 250 };
