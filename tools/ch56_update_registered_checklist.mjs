import { createRequire } from 'node:module';
import { readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';

const require = createRequire(path.join(process.env.STAIR_ARTIFACT_MODULES, '../package.json'));
const { FileBlob, SpreadsheetFile } = require('@oai/artifact-tool');
const root = path.resolve('outputs/Chapter56_Experiment_Handover');
const workbookPath = path.join(root, 'Required_Experiment_Checklist.xlsx');
const outputDir = path.join(root, 'R004_Remaining');
const staged = path.join(outputDir, 'checklist_staged.xlsx');
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(workbookPath));
const historical = ['Experiment matrix', 'Read me', 'Execution preflight', 'Spring 2026 preparation',
  'Dataset readiness', 'Source review confirmation'];
const snapshot = (book, name) => {
  const range = book.worksheets.getItem(name).getUsedRange();
  return JSON.stringify([range.values, range.formulas]);
};
const expected = historical.map(name => snapshot(workbook, name));
const sheetName = 'Consolidated readiness';
const sheet = workbook.worksheets.getItem(sheetName);
const before = await workbook.render({ sheetName, range: 'A1:D11', scale: 1 });
await writeFile(path.join(outputDir, 'checklist_before.png'), new Uint8Array(await before.arrayBuffer()));
const rows = JSON.parse(await readFile(path.join(root, 'Final_Research_Execution/Execution_Status.json'), 'utf8'))
  .map(row => [row.id, row.status, row.work, row.release]);
if (rows.length !== 10 || JSON.stringify(rows.map(row => row[0])) !== JSON.stringify(sheet.getRange('A2:A11').values.flat())) {
  throw new Error('Existing checklist experiment IDs differ');
}
sheet.getRange('B2:D11').values = rows.map(row => row.slice(1));
workbook.recalculate();
const after = await workbook.render({ sheetName, range: 'A1:D11', scale: 1 });
await writeFile(path.join(outputDir, 'checklist_after.png'), new Uint8Array(await after.arrayBuffer()));
await (await SpreadsheetFile.exportXlsx(workbook)).save(staged);
const verify = await SpreadsheetFile.importXlsx(await FileBlob.load(staged));
if (JSON.stringify(verify.worksheets.getItem(sheetName).getRange('A2:D11').values) !== JSON.stringify(rows)) {
  throw new Error('Edited checklist did not round-trip');
}
for (let i = 0; i < historical.length; i++) {
  if (snapshot(verify, historical[i]) !== expected[i]) throw new Error('Unrelated sheet values or formulas changed');
}
await rename(staged, workbookPath);
console.log('Updated ten rows in the consolidated checklist and preserved six historical sheets.');
