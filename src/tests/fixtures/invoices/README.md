# Invoice test corpus

Eight demo invoices (PDF) that show behaviour reported in a retest of complydoc. They are demo
documents, shared by their owner. Each row gives the input, what happened, and what was expected.

Observed on **0.8.8** (commit `806a326`) on Windows, Python 3.12, with the `ocr` and
`multilingual-names` extras and the `veil-mini` and `veil-instructions-mini` models. Not re-run on
0.8.9, so some rows may already differ (0.8.9 changed how account numbers are masked).

| File | Observed | Expected |
|---|---|---|
| `INV-01.pdf` | A scan. With `veil-instructions-mini` on, all text is removed. With the model off, none is. | The text stays: the page holds no hidden instruction. |
| `HLD-01.pdf` | A scan. Same as INV-01: all text removed with the model on. | The text stays. |
| `INV-31.pdf` | Has stored text. With the model on, about 80% of page 2 is removed, and complydoc's own formatting check finds nothing hidden. | The text stays. |
| `INV-37.pdf` | Hidden text is detected but not removed. 0.8.7 (`576f97a`) removed it; 0.8.8 removes nothing. The page has angled text, read by position in 0.8.8. The hidden content is stray digits and the word "Actual" (marked "suspected"), not an instruction. | The hidden text is removed, as in 0.8.7. |
| `DU-05s.pdf` | A 15-page scan. OCR returns text for every page, but the report warns that pictures on all 15 pages were not read. | No warning: OCR text is not a stored text layer. |
| `INV-36.pdf` | Two points. The account number stays visible (its label is not one the rule lists). Also 11 "hidden text removed" markers appear: 3 are real white text, 8 sit inside masked names and remove only mask dots. | The account number is masked. Only the 3 real passages are marked. |
| `INV-15.pdf` | The account number stays visible (OCR joins the label as `AccountNumber`). OCR also joins words such as "Management Fee" and "Business Rates". | The account number is masked. Words stay apart (Tesseract keeps them apart). |
| `INV-04.pdf` | The account number stays visible (label not listed, and not 8 digits). | The account number is masked. |

These are observations from one run. Which of them are regressions and which always behaved this
way is not yet known.
