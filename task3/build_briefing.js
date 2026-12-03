// Builds ministry_briefing.docx. Run: node build_briefing.js (from task3/, after make_briefing_figures.py)
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, AlignmentType, LevelFormat,
  Table, TableRow, TableCell, WidthType, ShadingType, BorderStyle,
} = require("docx");

const FONT = "Arial";
const W = 12240, MARGIN = 1080, CONTENT = W - 2 * MARGIN; // US Letter, 0.75" margins
const t = (text, o = {}) => new TextRun({ text, font: FONT, size: 21, ...o });
const b = (text, o = {}) => t(text, { bold: true, ...o });
const P = (runs, o = {}) => new Paragraph({ children: Array.isArray(runs) ? runs : [runs], spacing: { after: 80, line: 252 }, ...o });
const H = (text) => new Paragraph({ heading: "Heading1", children: [new TextRun({ text, font: FONT })] });
const bullet = (runs) => new Paragraph({ numbering: { reference: "bul", level: 0 }, children: Array.isArray(runs) ? runs : [runs], spacing: { after: 40, line: 252 } });
const num = (runs) => new Paragraph({ numbering: { reference: "num", level: 0 }, children: Array.isArray(runs) ? runs : [runs], spacing: { after: 50, line: 252 } });
const img = (file, wIn, hIn) => new Paragraph({
  alignment: AlignmentType.CENTER, spacing: { before: 40, after: 60 },
  children: [new ImageRun({ type: "png", data: fs.readFileSync(file), transformation: { width: wIn * 96, height: hIn * 96 } })],
});

const none = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const memoRow = (k, v) => new TableRow({
  children: [
    new TableCell({ width: { size: 1300, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph({ children: [b(k, { size: 20 })] })] }),
    new TableCell({ width: { size: CONTENT - 1300, type: WidthType.DXA }, borders: { top: none, bottom: none, left: none, right: none }, children: [new Paragraph({ children: [t(v, { size: 20 })] })] }),
  ],
});

const box = (children) => new Table({
  width: { size: CONTENT, type: WidthType.DXA }, columnWidths: [CONTENT],
  rows: [new TableRow({ children: [new TableCell({
    width: { size: CONTENT, type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, fill: "EEF3F8", color: "auto" },
    margins: { top: 80, bottom: 60, left: 140, right: 140 },
    borders: { top: none, bottom: none, right: none, left: { style: BorderStyle.SINGLE, size: 24, color: "1F4E79" } },
    children,
  })] })],
});

const doc = new Document({
  creator: "Tim Belekollie",
  title: "Briefing: data quality, disease burden and malaria outlook",
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [{
      id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
      run: { font: FONT, size: 24, bold: true, color: "1F4E79" },
      paragraph: { spacing: { before: 160, after: 60 }, keepNext: true, outlineLevel: 0 },
    }],
  },
  numbering: { config: [
    { reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] },
    { reference: "num", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 300 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: W, height: 15840 }, margin: { top: 900, bottom: 900, left: MARGIN, right: MARGIN } } },
    children: [
      new Paragraph({ children: [new TextRun({ text: "BRIEFING NOTE", font: FONT, size: 30, bold: true, color: "1F4E79" })], spacing: { after: 60 } }),
      new Table({ width: { size: CONTENT, type: WidthType.DXA }, columnWidths: [1300, CONTENT - 1300], rows: [
        memoRow("To:", "Director of Health Information, Ministry of Health"),
        memoRow("From:", "Tim Belekollie, Data Scientist, Health Intelligence Centre"),
        memoRow("Date:", "3 December 2026"),
        memoRow("Subject:", "District data quality, disease burden and the malaria outlook for January–March 2027"),
      ] }),
      new Paragraph({ border: { bottom: { style: BorderStyle.SINGLE, size: 8, color: "1F4E79", space: 4 } }, spacing: { after: 100 }, children: [] }),
      P([t("This note answers your three questions using 24 months of monthly district reports (January 2025 to December 2026) for 13 districts: antenatal care, births, childhood vaccinations and malaria treatment. ", { size: 20 }),
         t("The figures come from the DHIS2 demonstration database, which is set up like a national system.", { size: 20, italics: true })]),
      box([
        new Paragraph({ children: [b("In short", { color: "1F4E79" })], spacing: { after: 40 } }),
        bullet([b("Data quality: "), t("Pujehun and Kono need attention first, followed by Bonthe and Koinadugu. Across the country, no district has reported vaccinations since October 2026, and most 2026 reports repeat 2025 word for word.")]),
        bullet([b("Disease burden: "), t("Western Area, Bo, Kenema and Port Loko carry the most malaria. Bo, Kenema and Pujehun have the most cases for the size of their population.")]),
        bullet([b("Malaria outlook: "), t("about 200,000 new cases are expected in January–March 2027. This is the quiet season, with roughly the same number as a year earlier. The next surge should start in May.")]),
      ]),

      H("1. Which districts should the data team be most concerned about?"),
      P([b("Pujehun "), t("looks complete on paper but is not. In October–December of both years it sent reports showing about 6 antenatal visits a month, against more than 1,000 in a normal month. A quarter of its figures are missing or not believable (Figure 1). "),
         b("Kono, Bonthe and Koinadugu "), t("are missing about one in five of their monthly figures. "),
         b("Bo "), t("reports complete data but has the most unusual spikes, such as 316 child malaria deaths in one month against a usual 34. These need checking against facility registers before anyone acts on them.")]),
      P([t("Two problems affect the whole system. "), b("No district has entered vaccination figures since October 2026"), t(", so a national chart would wrongly show vaccinations falling to zero. "),
         b("Three in four 2026 district reports are exact copies of a 2025 month"), t(", which means 2026 cannot yet be used to say whether things are getting better or worse.")]),
      img("figures/fig1_data_quality.png", 6.3, 2.7),

      H("2. Which districts have the highest disease burden?"),
      P([t("By number of malaria patients treated, "), b("Western Area (about 20,000 a month), Bo (19,000), Kenema (14,000) and Port Loko (12,000)"), t(" carry the heaviest load (Figure 2). They need the largest supply of medicines and staff. Measured against the number of pregnant women they see, which roughly reflects population size, "),
         b("Kenema, Bo and Pujehun"), t(" have the most malaria per person. Bonthe, Koinadugu and Kono report the least malaria, but they also miss the most reports, so their true burden may be higher than it looks.")]),
      P([t("Service gaps matter too. In "), b("Tonkolili and Port Loko"), t(", only 1 in 5 (Tonkolili) to 1 in 4 (Port Loko) women who start antenatal care complete four visits. In "), b("Kambia and Bombali"), t(", about 3 in 10 children who receive their first pentavalent vaccine do not come back for the third.")]),
      img("figures/fig2_burden.png", 6.3, 2.7),

      H("3. What does the malaria trend look like for the next quarter?"),
      P([t("Malaria in these districts follows the rains. Cases are lowest from January to April, jump in May and stay high until November. For "), b("January–March 2027 we expect about 74,000, 58,000 and 65,000 new cases"), t(", roughly 200,000 in total (Figure 3). That is similar to the same months of 2026 and less than half of the July–September peak (473,000). Each month will most likely fall between about 45,000 and 95,000. There is no sign of an underlying rise or fall. Because 2026 largely repeats 2025, this estimate rests on one reliable year, so it should be updated each month as new reports arrive.")]),
      img("figures/fig3_outlook.png", 6.3, 2.5),

      H("Recommended actions"),
      num([b("Verify Pujehun, Kono and Bo within 30 days. "), t("District data officers should check the October–December reports and the largest spikes against facility registers. In DHIS2, switch on automatic checks that stop impossible entries, such as more third-dose than first-dose vaccinations, or a report identical to a previous month.")]),
      num([b("Recover the missing reports. "), t("Ask immunisation focal persons in all districts to enter October–December 2026 vaccination data, and give follow-up support to Bonthe, Koinadugu and Kono. Share a monthly reporting-completeness table with District Health Management Teams.")]),
      num([b("Use the quiet season to prepare for May. "), t("Pre-position malaria tests and treatment in Western Area, Bo, Kenema and Port Loko before the rains. Until reporting improves, do not treat a year-end drop in cases as a real decline without first checking how many reports came in.")]),
    ],
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync("ministry_briefing.docx", buf); console.log("written"); });
