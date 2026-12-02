import assert from 'node:assert/strict';
import { mkdtemp, rm, utimes } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import { loadWorkbook, loadWorkbookSync, type WorkbookLoadProgress } from './workbook-cache.js';
import { readSelectedWorkbook } from './workflow-data.js';

test('workbook cache shares concurrent parses, reports staged progress and invalidates on change', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-cache-'));
  const file = path.join(directory, 'sample.xlsx');
  try {
    const book = XLSX.utils.book_new();
    XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet([['A', 'B'], [1, 2]]), 'One');
    XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet([['C'], ['x'], ['y']]), 'Two');
    XLSX.writeFile(book, file);
    const events: WorkbookLoadProgress[] = [];
    const [first, second] = await Promise.all([loadWorkbook(file, (event) => events.push(event)), loadWorkbook(file)]);
    assert.equal(first.document, second.document);
    assert.equal(first.cached, false);
    assert.deepEqual([...new Set(events.map((event) => event.stage))], ['read', 'parse', 'convert']);
    assert.deepEqual(events.filter((event) => event.stage === 'convert').map((event) => `${event.done}/${event.total}`), ['0/2', '1/2', '2/2']);
    assert.ok(Object.isFrozen(first.document.worksheets[0].rows[0].cells[0]));
    const cached = await loadWorkbook(file);
    assert.equal(cached.cached, true);
    assert.equal(loadWorkbookSync(file), first.document);
    const selected = readSelectedWorkbook(directory, '', { selectedFile: 'sample.xlsx', selectedSheets: ['Two'] });
    assert.deepEqual(selected.worksheets.map((sheet) => sheet.rows.length), [3]);

    XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet([['D']]), 'Three');
    XLSX.writeFile(book, file);
    const later = new Date(Date.now() + 5000);
    await utimes(file, later, later);
    const changed = await loadWorkbook(file);
    assert.equal(changed.cached, false);
    assert.deepEqual(changed.document.worksheets.map((sheet) => sheet.name), ['One', 'Two', 'Three']);
  } finally {
    await rm(directory, { recursive: true, force: true });
  }
});
