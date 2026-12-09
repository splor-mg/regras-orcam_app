import { patchDecisionTableLabel } from './decisionTableLabel.mjs'
import { patchSchemaHints } from './schemaHints.mjs'

const READ_SHEETS = `Rr = async (e, n) => {
  const { Workbook: t } = br, a = await new t().xlsx.load(e), d = [];
  return a.eachSheet((l) => {
    const s = [], i = l.name;
    l.eachRow((m) => {
      const T = [];
      for (let b = 1; b <= m.cellCount; b++) {
        const h = m.getCell(b), g = h.note ? typeof h.note == "object" ? h.note.texts?.map((f) => f.text).join("") : h.note : null;
        T.push({ value: h.value?.toString(), note: g });
      }
      s.push(T);
    });
    const c = vn.string().uuid().optional();
    let u;
    const p = c.safeParse(s[0][0].value);
    p.success && (u = p.data);
    let y;
    n && typeof n == "object" && "nodes" in n ? y = n.nodes?.find((m) => m.id === u)?.content : n && typeof n == "object" && (y = n), d.push({
      ...fi(u, s, y),
      id: u || crypto.randomUUID(),
      name: i,
      type: Ks.DecisionTable,
      position: { x: 0, y: 0 }
    });
  }), d;
};`

const READ_SHEETS_SAFE = `Rr = async (e, n) => {
  const { Workbook: t } = br, a = await new t().xlsx.load(e), d = [];
  return a.eachSheet((l) => {
    const s = [], i = l.name;
    l.eachRow((m) => {
      const T = [];
      for (let b = 1; b <= m.cellCount; b++) {
        const h = m.getCell(b), g = h.note ? typeof h.note == "object" ? h.note.texts?.map((f) => f.text).join("") : h.note : null;
        T.push({ value: h.value?.toString(), note: g });
      }
      s.push(T);
    });
    if (!s.length || !s[0]?.length) return;
    try {
      const c = vn.string().uuid().optional();
      let u;
      const p = c.safeParse(s[0][0].value);
      p.success && (u = p.data);
      let y;
      n && typeof n == "object" && "nodes" in n ? y = n.nodes?.find((m) => m.id === u)?.content : n && typeof n == "object" && (y = n), d.push({
        ...fi(u, s, y),
        id: u || crypto.randomUUID(),
        name: i,
        type: Ks.DecisionTable,
        position: { x: 0, y: 0 }
      });
    } catch (m) {
      console.error("Failed to read Excel sheet", i, m);
      throw new Error(\`Não foi possível ler a aba "\${i}".\`);
    }
  }), d;
};`

const TABLE_IMPORT = `b = async (g) => {
    const f = g?.target?.files[0], x = new FileReader();
    try {
      x.readAsArrayBuffer(f), x.onload = async () => {
        const v = x.result;
        if (!v) return;
        const N = await Rr(v, y);
        N.length === 1 ? (n(N), oe.success("Excel file has been uploaded successfully!")) : oe.error("Only excel file with a single data sheet can be handled in a table view.");
      };
    } catch {
      oe.error("Failed to upload Excel!");
    }
  }`

const TABLE_IMPORT_SAFE = `b = async (g) => {
    const f = g?.target?.files?.[0];
    if (!f) {
      oe.error("Selecione um arquivo Excel.");
      return;
    }
    const x = new FileReader();
    x.onerror = () => {
      oe.error("Não foi possível ler o arquivo Excel.");
    };
    x.onload = async () => {
      try {
        const v = x.result;
        if (!v) {
          oe.error("Não foi possível ler o arquivo Excel.");
          return;
        }
        const N = await Rr(v, y);
        if (N.length === 1) {
          n(N), oe.success("Excel file has been uploaded successfully!");
          return;
        }
        if (!N.length) {
          oe.error("O Excel não tem uma aba com dados para importar.");
          return;
        }
        const z = N.map((E) => E.name).filter(Boolean).join(", ");
        oe.error(z ? \`Esta tabela aceita um Excel com uma aba só. Este arquivo tem \${N.length}: \${z}.\` : "Esta tabela aceita um Excel com uma aba só.", 6);
      } catch (v) {
        console.error("Failed to upload Excel!", v), oe.error(v instanceof Error && v.message.startsWith("Não foi possível") ? v.message : "Não foi possível importar este Excel. Confira se o arquivo é .xlsx e se a aba tem cabeçalho.");
      }
    };
    try {
      x.readAsArrayBuffer(f);
    } catch (v) {
      console.error("Failed to upload Excel!", v), oe.error("Não foi possível ler o arquivo Excel.");
    }
  }`

const GRAPH_IMPORT = `y = (f) => {
    const x = f?.target?.files[0], v = new FileReader();
    try {
      v.readAsArrayBuffer(x), v.onload = async () => {
        const N = v.result;
        if (!N) return;
        const { decisionGraph: z } = e.stateStore.getState(), E = await Rr(N, z);
        a(E), oe.success("Excel file has been uploaded successfully!");
      };
    } catch {
      oe.error("Failed to upload Excel!");
    }
  }`

const GRAPH_IMPORT_SAFE = `y = (f) => {
    const x = f?.target?.files?.[0];
    if (!x) {
      oe.error("Selecione um arquivo Excel.");
      return;
    }
    const v = new FileReader();
    v.onerror = () => {
      oe.error("Não foi possível ler o arquivo Excel.");
    };
    v.onload = async () => {
      try {
        const N = v.result;
        if (!N) {
          oe.error("Não foi possível ler o arquivo Excel.");
          return;
        }
        const { decisionGraph: z } = e.stateStore.getState(), E = await Rr(N, z);
        if (!E.length) {
          oe.error("O Excel não tem uma aba com dados para importar.");
          return;
        }
        a(E), oe.success("Excel file has been uploaded successfully!");
      } catch (N) {
        console.error("Failed to upload Excel!", N), oe.error(N instanceof Error && N.message.startsWith("Não foi possível") ? N.message : "Não foi possível importar este Excel. Confira se o arquivo é .xlsx e se cada aba com dados tem cabeçalho.");
      }
    };
    try {
      v.readAsArrayBuffer(x);
    } catch (N) {
      console.error("Failed to upload Excel!", N), oe.error("Não foi possível ler o arquivo Excel.");
    }
  }`

function replaceOnce(code, from, to, label) {
  const start = code.indexOf(from)
  if (start < 0) {
    throw new Error(`Trecho do editor não encontrado: ${label}`)
  }
  if (code.indexOf(from, start + from.length) >= 0) {
    throw new Error(`Trecho do editor repetido: ${label}`)
  }
  return code.slice(0, start) + to + code.slice(start + from.length)
}

export function patchExcelImport(code) {
  if (!code.includes('Only excel file with a single data sheet')) return null
  let next = replaceOnce(code, READ_SHEETS, READ_SHEETS_SAFE, 'leitura das abas')
  next = replaceOnce(next, TABLE_IMPORT, TABLE_IMPORT_SAFE, 'importação na tabela')
  next = replaceOnce(next, GRAPH_IMPORT, GRAPH_IMPORT_SAFE, 'importação no grafo')
  const downloadFrom = 'oe.error("Failed to download Excel file!")'
  const downloadTo = 'oe.error("Não foi possível exportar o Excel.")'
  const downloadCount = next.split(downloadFrom).length - 1
  if (downloadCount !== 2) {
    throw new Error(`Exportação do Excel mudou no editor (encontrado ${downloadCount}).`)
  }
  next = next.replaceAll(downloadFrom, downloadTo)
  return next
}

function patchJdmEditor(code) {
  const excel = patchExcelImport(code)
  const labeled = patchDecisionTableLabel(excel ?? code)
  const hinted = patchSchemaHints(labeled ?? excel ?? code)
  if (excel == null && labeled == null && hinted == null) return null
  return hinted ?? labeled ?? excel
}

export function excelImportErrors() {
  return {
    name: 'excel-import-errors',
    enforce: 'pre',
    transform(code, id) {
      if (!id.includes('@gorules/jdm-editor') || !id.includes('index.js')) return null
      return patchJdmEditor(code)
    },
  }
}

export function excelImportOptimizer() {
  return {
    name: 'excel-import-errors-optimizer',
    transform(code, id) {
      if (!id.includes('jdm-editor')) return null
      return patchJdmEditor(code)
    },
  }
}
