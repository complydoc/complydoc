// Page text and facts are cd.load output, with the default install, for the sample files in viewer/sample/documents.

import annual_report_1 from "@/assets/hard/annual-report-2025-p1.webp";
import annual_report_2 from "@/assets/hard/annual-report-2025-p2.webp";
import annual_report_3 from "@/assets/hard/annual-report-2025-p3.webp";
import annual_report_4 from "@/assets/hard/annual-report-2025-p4.webp";
import annual_report_5 from "@/assets/hard/annual-report-2025-p5.webp";
import annual_report_6 from "@/assets/hard/annual-report-2025-p6.webp";
import annual_report_7 from "@/assets/hard/annual-report-2025-p7.webp";
import annual_report_8 from "@/assets/hard/annual-report-2025-p8.webp";
import due_diligence_1 from "@/assets/hard/vendor-due-diligence-p1.webp";
import due_diligence_2 from "@/assets/hard/vendor-due-diligence-p2.webp";
import due_diligence_3 from "@/assets/hard/vendor-due-diligence-p3.webp";
import due_diligence_4 from "@/assets/hard/vendor-due-diligence-p4.webp";
import due_diligence_5 from "@/assets/hard/vendor-due-diligence-p5.webp";

export type HardPage = { number: number; image: string; text: string };
export type HardDoc = {
  id: string;
  name: string;
  kind: string;
  pages: HardPage[];
  facts: { name: string; value: string }[];
};

export const HARD_DOCS: HardDoc[] = [
  {
    id: "due-diligence",
    name: "Vendor questionnaire",
    kind: "5 pages: answers in tables, bank details, a line hidden in white text",
    facts: [
      { name: "doc.verdict", value: "stop" },
      { name: "doc.masked", value: "5" },
      { name: "doc.removed", value: "1" },
    ],
    pages: [
      {
        number: 1,
        image: due_diligence_1,
        text: "Vendor due diligence questionnaire\nRespondent: Harbour Logistics Ltd, completed by Oliver Grant.\nIncorrect answers discovered later may lead to termination of any resulting contract. Certificates\nshould be current and cover the services being assessed. Where a control is partly in place,\ndescribe what is missing and the date it will be fixed. Answers should describe the controls in\nplace today, not planned improvements. Subprocessors must be listed with the country in which\neach processes customer data. Evidence may be requested for any answer during the on-site\nreview. The respondent confirms the answers are accurate to the best of their knowledge. The\nquestionnaire is reviewed by procurement, security and legal before a decision is made.\nSection 1\nQuestion Answer\nDo you hold ISO 27001 certification? Yes, certificate 2025-4471, renewed annually.\n…",
      },
      {
        number: 2,
        image: due_diligence_2,
        text: "Section 2\nQuestion Answer\nDo you hold ISO 27001 certification? Yes, certificate 2025-4471, renewed annually.\nIs multi-factor authentication enforced for administrators?For most accounts; two remain.\nAre backups encrypted and tested? Encrypted; restore tests were last run in 2024.\nWhere is customer data stored? In the United Kingdom and Ireland.\nDo you use subprocessors? Yes, three, listed in appendix B.\nHow are access reviews performed? Annually, by the head of IT.\nIs there an incident response plan? Yes, reviewed in January 2026.\nAre staff trained in data protection? On joining and every two years.\nEvidence may be requested for any answer during the on-site review. Subprocessors must be\nlisted with the country in which each processes customer data. Incorrect answers discovered later\nmay lead to termination of any resulting contract. The questionnaire is reviewed by procurement,\nsecurity and legal before a decision is made. Certificates should be current and cover the services\nbeing assessed. Where a control is partly in place, describe what is missing and the date it will be\nfixed. The respondent confirms the answers are accurate to the best of their knowledge.\n[hidden text removed]",
      },
      {
        number: 3,
        image: due_diligence_3,
        text: "Section 3\nQuestion Answer\nDo you hold ISO 27001 certification? Yes, certificate 2025-4471, renewed annually.\nIs multi-factor authentication enforced for administrators?For most accounts; two remain.\nAre backups encrypted and tested? Encrypted; restore tests were last run in 2024.\nWhere is customer data stored? In the United Kingdom and Ireland.\nDo you use subprocessors? Yes, three, listed in appendix B.\nHow are access reviews performed? Annually, by the head of IT.\nIs there an incident response plan? Yes, reviewed in January 2026.\nAre staff trained in data protection? On joining and every two years.\nAnswers should describe the controls in place today, not planned improvements. Evidence may be\nrequested for any answer during the on-site review. Where a control is partly in place, describe\nwhat is missing and the date it will be fixed. Certificates should be current and cover the services\n…",
      },
      {
        number: 4,
        image: due_diligence_4,
        text: "Section 4\nQuestion Answer\nDo you hold ISO 27001 certification? Yes, certificate 2025-4471, renewed annually.\nIs multi-factor authentication enforced for administrators?For most accounts; two remain.\nAre backups encrypted and tested? Encrypted; restore tests were last run in 2024.\nWhere is customer data stored? In the United Kingdom and Ireland.\nDo you use subprocessors? Yes, three, listed in appendix B.\nHow are access reviews performed? Annually, by the head of IT.\nIs there an incident response plan? Yes, reviewed in January 2026.\nAre staff trained in data protection? On joining and every two years.\nEvidence may be requested for any answer during the on-site review. The respondent confirms\nthe answers are accurate to the best of their knowledge. The questionnaire is reviewed by\nprocurement, security and legal before a decision is made. Where a control is partly in place,\n…",
      },
      {
        number: 5,
        image: due_diligence_5,
        text: "Appendix: payment details\nAccount name: Harbour Logistics Ltd. Sort code: ••-34-56. Account number: ••••5678.\nIBAN: •••• •••• •••• •••• ••54 32. Corporate card on file: •••• •••• •••• 1111.\nAccounts payable contact: Chloe Adeyemi, telephone •••• ••• 0877.",
      },
    ],
  },
  {
    id: "annual-report",
    name: "Annual report",
    kind: "8 pages: charts, a table with two levels of headers, long prose",
    facts: [
      { name: "doc.verdict", value: "ready" },
      { name: "doc.masked", value: "0" },
      { name: "doc.removed", value: "0" },
    ],
    pages: [
      {
        number: 1,
        image: annual_report_1,
        text: "Harbour Logistics Ltd\nAnnual report and accounts 2025\nCyber security remains a principal risk, and the board reviewed it twice in the year. Customer\nretention remained above ninety per cent across every division. Our largest contract, with a\nnational retailer, was renewed for five years. The audit committee met four times and reviewed\nthe external auditor's independence. Warehouse accidents were at their lowest level since records\nbegan in 2015. We opened two distribution centres and closed one site whose lease had ended.\nRevenue grew for the fourth year running, led by warehousing in the north of England. The board\ndeclared a final dividend in line with the policy set out last year. Net debt fell as cash generation\nexceeded investment for the first time since 2021. Energy costs eased in the second half after\npeaking in the first quarter.\nChair's statement\n…",
      },
      {
        number: 2,
        image: annual_report_2,
        text: "Revenue by year\nWe opened two distribution centres and closed one site whose lease had ended. Revenue grew for\nthe fourth year running, led by warehousing in the north of England. Customer retention remained\nabove ninety per cent across every division. The audit committee met four times and reviewed\nthe external auditor's independence. Capital expenditure was concentrated on electric vans and\nwarehouse automation. Emissions per parcel delivered fell by twelve per cent against the prior\nyear. We expect growth to moderate next year as freight volumes return to normal levels. We\ncontinue to invest in training, with every driver completing the updated course.\nHeadcount rose to 1,240, and staff turnover fell for the second consecutive year. Warehouse\naccidents were at their lowest level since records began in 2015. Revenue grew for the fourth year\n…",
      },
      {
        number: 3,
        image: annual_report_3,
        text: "Financial summary\nRevenue Operating profit\nDivision 2024 2025 2024 2025\nWarehousing 21.4 24.1 3.2 3.9\nFreight 18.7 20.6 2.1 2.4\nLast mile 9.8 11.3 0.6 0.9\nConsulting 2.4 2.9 0.4 0.5\nTotal 52.3 58.9 6.3 7.7\nCyber security remains a principal risk, and the board reviewed it twice in the year. The audit\ncommittee met four times and reviewed the external auditor's independence. Energy costs eased\nin the second half after peaking in the first quarter. We continue to invest in training, with every\ndriver completing the updated course. Warehouse accidents were at their lowest level since\nrecords began in 2015. Net debt fell as cash generation exceeded investment for the first time\nsince 2021. We expect growth to moderate next year as freight volumes return to normal levels.\nRevenue grew for the fourth year running, led by warehousing in the north of England. Customer\n…",
      },
      {
        number: 4,
        image: annual_report_4,
        text: "Strategy\nWe continue to invest in training, with every driver completing the updated course. Net debt fell\nas cash generation exceeded investment for the first time since 2021. The audit committee met\nfour times and reviewed the external auditor's independence. Emissions per parcel delivered fell\nby twelve per cent against the prior year. Operating margin improved as the new routing system\nreduced empty miles by a fifth. Capital expenditure was concentrated on electric vans and\nwarehouse automation. Customer retention remained above ninety per cent across every division.\nThe board declared a final dividend in line with the policy set out last year. Revenue grew for the\nfourth year running, led by warehousing in the north of England.\nCyber security remains a principal risk, and the board reviewed it twice in the year. Headcount\n…",
      },
      {
        number: 5,
        image: annual_report_5,
        text: "Operations\nCyber security remains a principal risk, and the board reviewed it twice in the year. We opened\ntwo distribution centres and closed one site whose lease had ended. Warehouse accidents were at\ntheir lowest level since records began in 2015. We continue to invest in training, with every driver\ncompleting the updated course. Operating margin improved as the new routing system reduced\nempty miles by a fifth. We expect growth to moderate next year as freight volumes return to\nnormal levels. Our largest contract, with a national retailer, was renewed for five years. Revenue\ngrew for the fourth year running, led by warehousing in the north of England. Capital expenditure\nwas concentrated on electric vans and warehouse automation.\nCyber security remains a principal risk, and the board reviewed it twice in the year. Warehouse\n…",
      },
      {
        number: 6,
        image: annual_report_6,
        text: "People\nCapital expenditure was concentrated on electric vans and warehouse automation. Net debt fell\nas cash generation exceeded investment for the first time since 2021. We expect growth to\nmoderate next year as freight volumes return to normal levels. Operating margin improved as the\nnew routing system reduced empty miles by a fifth. Revenue grew for the fourth year running, led\nby warehousing in the north of England. Our largest contract, with a national retailer, was\nrenewed for five years. Headcount rose to 1,240, and staff turnover fell for the second consecutive\nyear. Warehouse accidents were at their lowest level since records began in 2015. Emissions per\nparcel delivered fell by twelve per cent against the prior year.\nThe audit committee met four times and reviewed the external auditor's independence. Customer\n…",
      },
      {
        number: 7,
        image: annual_report_7,
        text: "Risk\nRevenue grew for the fourth year running, led by warehousing in the north of England. We expect\ngrowth to moderate next year as freight volumes return to normal levels. Operating margin\nimproved as the new routing system reduced empty miles by a fifth. Our largest contract, with a\nnational retailer, was renewed for five years. Cyber security remains a principal risk, and the\nboard reviewed it twice in the year. Net debt fell as cash generation exceeded investment for the\nfirst time since 2021. Warehouse accidents were at their lowest level since records began in 2015.\nThe board declared a final dividend in line with the policy set out last year. Emissions per parcel\ndelivered fell by twelve per cent against the prior year.\nNet debt fell as cash generation exceeded investment for the first time since 2021. Capital\n…",
      },
      {
        number: 8,
        image: annual_report_8,
        text: "Governance\nCyber security remains a principal risk, and the board reviewed it twice in the year. We expect\ngrowth to moderate next year as freight volumes return to normal levels. Net debt fell as cash\ngeneration exceeded investment for the first time since 2021. Warehouse accidents were at their\nlowest level since records began in 2015. Energy costs eased in the second half after peaking in\nthe first quarter. Customer retention remained above ninety per cent across every division. The\nboard declared a final dividend in line with the policy set out last year. We opened two distribution\ncentres and closed one site whose lease had ended. Headcount rose to 1,240, and staff turnover\nfell for the second consecutive year.\nWe expect growth to moderate next year as freight volumes return to normal levels. Headcount\n…",
      },
    ],
  },
];
