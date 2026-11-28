import type {RagAnalysis, RagFinding} from "entities/rag";

const STATUS_LABEL: Record<string, string> = {
    FULFILLED: "покрыто",
    PARTIAL: "частично",
    GAP: "не подтверждено",
    "N/A": "не применяется",
    pending: "в очереди",
    running: "идёт анализ",
    done: "готово",
    failed: "ошибка",
};

type FindingRow = RagFinding & {
    confidence?: number;
    method?: string;
    source_fact?: unknown;
};

const CONTENT_TYPES = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet3.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>`;

const ROOT_RELS = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>`;

const WORKBOOK_RELS = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet3.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>`;

const WORKBOOK = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Сводка" sheetId="1" r:id="rId1"/>
    <sheet name="Пункты" sheetId="2" r:id="rId2"/>
    <sheet name="Фрагменты" sheetId="3" r:id="rId3"/>
  </sheets>
</workbook>`;

const STYLES = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <fonts count="2">
    <font><sz val="11"/><name val="Calibri"/></font>
    <font><b/><sz val="11"/><name val="Calibri"/></font>
  </fonts>
  <fills count="2">
    <fill><patternFill patternType="none"/></fill>
    <fill><patternFill patternType="gray125"/></fill>
  </fills>
  <borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
  <cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
  <cellXfs count="2">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>
    <xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1" applyAlignment="1"><alignment wrapText="1" vertical="center"/></xf>
  </cellXfs>
</styleSheet>`;

function xmlText(value: unknown): string {
    const text = String(value ?? "")
        .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/g, "")
        .slice(0, 32000);
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
}

function columnName(index: number): string {
    let n = index + 1;
    let name = "";
    while (n > 0) {
        const rem = (n - 1) % 26;
        name = String.fromCharCode(65 + rem) + name;
        n = Math.floor((n - 1) / 26);
    }
    return name;
}

function worksheet(rows: string[][], widths: number[]): string {
    const cols = widths.map((width, index) => `<col min="${index + 1}" max="${index + 1}" width="${width}" customWidth="1"/>`).join("");
    const body = rows.map((row, rowIndex) => {
        const cells = row.map((value, columnIndex) => {
            const ref = `${columnName(columnIndex)}${rowIndex + 1}`;
            const style = rowIndex === 0 ? ` s="1"` : "";
            return `<c r="${ref}" t="inlineStr"${style}><is><t xml:space="preserve">${xmlText(value)}</t></is></c>`;
        }).join("");
        return `<row r="${rowIndex + 1}">${cells}</row>`;
    }).join("");
    return `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <cols>${cols}</cols>
  <sheetData>${body}</sheetData>
</worksheet>`;
}

function crc32(data: Uint8Array): number {
    let crc = 0xffffffff;
    for (let i = 0; i < data.length; i += 1) {
        crc ^= data[i];
        for (let bit = 0; bit < 8; bit += 1) {
            crc = (crc >>> 1) ^ (crc & 1 ? 0xedb88320 : 0);
        }
    }
    return (crc ^ 0xffffffff) >>> 0;
}

function zipStored(files: Array<{name: string; data: Uint8Array}>): Blob {
    const encoder = new TextEncoder();
    const parts: Uint8Array[] = [];
    const central: Uint8Array[] = [];
    let offset = 0;
    files.forEach((file) => {
        const name = encoder.encode(file.name);
        const crc = crc32(file.data);
        const local = new Uint8Array(30 + name.length);
        const view = new DataView(local.buffer);
        view.setUint32(0, 0x04034b50, true);
        view.setUint16(4, 20, true);
        view.setUint16(8, 0, true);
        view.setUint32(14, crc, true);
        view.setUint32(18, file.data.length, true);
        view.setUint32(22, file.data.length, true);
        view.setUint16(26, name.length, true);
        local.set(name, 30);
        parts.push(local, file.data);
        const entry = new Uint8Array(46 + name.length);
        const entryView = new DataView(entry.buffer);
        entryView.setUint32(0, 0x02014b50, true);
        entryView.setUint16(4, 20, true);
        entryView.setUint16(6, 20, true);
        entryView.setUint32(16, crc, true);
        entryView.setUint32(20, file.data.length, true);
        entryView.setUint32(24, file.data.length, true);
        entryView.setUint16(28, name.length, true);
        entryView.setUint32(42, offset, true);
        entry.set(name, 46);
        central.push(entry);
        offset += local.length + file.data.length;
    });
    const centralSize = central.reduce((sum, item) => sum + item.length, 0);
    const end = new Uint8Array(22);
    const endView = new DataView(end.buffer);
    endView.setUint32(0, 0x06054b50, true);
    endView.setUint16(8, files.length, true);
    endView.setUint16(10, files.length, true);
    endView.setUint32(12, centralSize, true);
    endView.setUint32(16, offset, true);
    const blobParts: BlobPart[] = [];
    const pushBytes = (part: Uint8Array) => {
        const copy = new ArrayBuffer(part.byteLength);
        new Uint8Array(copy).set(part);
        blobParts.push(copy);
    };
    parts.forEach(pushBytes);
    central.forEach(pushBytes);
    pushBytes(end);
    return new Blob(blobParts, {type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"});
}

function statusLabel(status: string): string {
    return STATUS_LABEL[status] ?? status;
}

function factText(value: unknown): string {
    if (!value) {
        return "";
    }
    if (typeof value === "string") {
        return value;
    }
    try {
        return JSON.stringify(value);
    } catch {
        return "";
    }
}

function fileName(analysis: RagAnalysis): string {
    const documentName = (analysis.target_name || "документ")
        .replace(/[\\/:*?"<>|]+/g, " ")
        .trim();
    return `Анализ ${analysis.id}. ${documentName}.xlsx`;
}

export function analysisWorkbook(analysis: RagAnalysis): Blob {
    const findings = (analysis.report?.findings ?? []) as FindingRow[];
    const summary = analysis.report?.summary ?? {};
    const encoder = new TextEncoder();
    const summaryRows = [
        ["Показатель", "Значение"],
        ["Анализ", String(analysis.id)],
        ["Документ", analysis.target_name || ""],
        ["Статус", statusLabel(analysis.status)],
        ["Всего пунктов", String(summary.total ?? findings.length)],
        ["Покрыто", String(summary.FULFILLED ?? 0)],
        ["Частично", String(summary.PARTIAL ?? 0)],
        ["Не подтверждено", String(summary.GAP ?? 0)],
        ["Не применяется", String(summary["N/A"] ?? 0)],
        ["Ранний выход", analysis.report?.early_exit ? "да" : "нет"],
        ["Причина", analysis.report?.early_reason || ""],
        ["Ошибка", analysis.error || ""],
    ];
    const findingRows = [[
        "Код",
        "Требование",
        "Статус",
        "Уверенность",
        "Комментарий",
        "Рекомендация",
        "Способ",
        "Фрагмент-источник",
        "Фрагменты",
    ]];
    const evidenceRows = [["Код", "Статус", "Фрагмент", "Оценка", "Текст"]];
    findings.forEach((finding) => {
        const evidence = finding.evidence ?? [];
        findingRows.push([
            finding.req_id || "",
            finding.requirement || "",
            statusLabel(finding.status),
            finding.confidence == null ? "" : String(finding.confidence),
            finding.rationale || "",
            finding.remediation || "",
            finding.method || "",
            factText(finding.source_fact),
            evidence.map((item, index) => {
                const number = typeof item.chunk_ordinal === "number" ? item.chunk_ordinal + 1 : index + 1;
                return `Фрагмент ${number}. ${item.text || ""}`;
            }).join("\n\n"),
        ]);
        evidence.forEach((item, index) => {
            evidenceRows.push([
                finding.req_id || "",
                statusLabel(finding.status),
                String(typeof item.chunk_ordinal === "number" ? item.chunk_ordinal + 1 : index + 1),
                item.score == null ? "" : String(item.score),
                item.text || "",
            ]);
        });
    });
    const blob = zipStored([
        {name: "[Content_Types].xml", data: encoder.encode(CONTENT_TYPES)},
        {name: "_rels/.rels", data: encoder.encode(ROOT_RELS)},
        {name: "xl/workbook.xml", data: encoder.encode(WORKBOOK)},
        {name: "xl/_rels/workbook.xml.rels", data: encoder.encode(WORKBOOK_RELS)},
        {name: "xl/styles.xml", data: encoder.encode(STYLES)},
        {name: "xl/worksheets/sheet1.xml", data: encoder.encode(worksheet(summaryRows, [24, 80]))},
        {name: "xl/worksheets/sheet2.xml", data: encoder.encode(worksheet(findingRows, [18, 60, 20, 14, 50, 40, 18, 30, 70]))},
        {name: "xl/worksheets/sheet3.xml", data: encoder.encode(worksheet(evidenceRows, [18, 20, 12, 12, 80]))},
    ]);
    return blob;
}

export function downloadAnalysisReport(analysis: RagAnalysis): void {
    const url = URL.createObjectURL(analysisWorkbook(analysis));
    const link = document.createElement("a");
    link.href = url;
    link.download = fileName(analysis);
    link.click();
    URL.revokeObjectURL(url);
}
