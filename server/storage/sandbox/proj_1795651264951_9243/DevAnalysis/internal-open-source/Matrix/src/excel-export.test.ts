import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import { exportExcel } from './excel-export.js';

test('Excel exports named tables with explicit types, exact text, blanks, and no formulas', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-excel-'));
  try {
    const row = { id: '123', title: '=HYPERLINK("unsafe")', amount: '123456789012345678.123456', active: 1, day: '2026-10-29', at: '2026-10-29T12:34:56.789Z', missing: null, details: { control: 'input' } };
    const table = { name: 'work_items', columns: Object.keys(row).map(name => ({ name, type: '' })), rows: [row], truncated: false };
    const input = { tables: [table, { name: 'json_documents', columns: [{ name: 'id', type: 'INTEGER' }], rows: [{ id: 1 }], truncated: false }] };
    const columns = [
      { source: 'id', header: 'ID', type: 'integer' }, { source: 'title', header: 'Title', type: 'text' },
      { source: 'amount', header: 'Exact decimal', type: 'decimal-text' }, { source: 'active', header: 'Active', type: 'boolean' },
      { source: 'day', header: 'Date', type: 'date' }, { source: 'at', header: 'UTC', type: 'datetime' },
      { source: 'missing', header: 'Blank', type: 'text' }, { source: 'details', header: 'Details', type: 'json' },
    ];
    const config = { fileName: 'designs.xlsx', sheets: [{ table: 'work_items', columns }, { table: 'json_documents', columns: [{ source: 'id', header: 'ID', type: 'integer' }] }] };
    const result = await exportExcel(path.join(directory, 'test.db'), [input], config);
    const workbook = XLSX.readFile(path.join(directory, 'exports', result.fileName), { cellDates: true });
    assert.deepEqual(workbook.SheetNames, ['work_items', 'json_documents']);
    const sheet = workbook.Sheets.work_items;
    assert.equal(sheet.A2.t, 'n'); assert.equal(sheet.A2.v, 123);
    assert.equal(sheet.B2.t, 's'); assert.equal(sheet.B2.f, undefined);
    assert.equal(sheet.C2.v, row.amount); assert.equal(sheet.D2.v, true);
    assert.equal(sheet.E2.t, 'd'); assert.equal((sheet.F2.v as Date).toISOString(), row.at);
    assert.equal(sheet.G2, undefined); assert.equal(sheet.H2.v, JSON.stringify(row.details));
    await assert.rejects(exportExcel(path.join(directory, 'test.db'), [{ tables: [{ ...table, truncated: true }] }], config), /truncated/);
    await assert.rejects(exportExcel(path.join(directory, 'test.db'), [input], { ...config, fileName: '../escape.xlsx' }), /filename/);
    await assert.rejects(exportExcel(path.join(directory, 'test.db'), [input], { sheets: [{ table: 'work_items', columns: [{ source: 'amount', header: 'Amount', type: 'number' }] }] }), /without loss/);
    await assert.rejects(exportExcel(path.join(directory, 'test.db'), [input], { sheets: [{ table: 'work_items', columns: [{ source: 'missing', header: 'Required', type: 'text', nullable: false }] }] }), /cannot be null/);
  } finally { await rm(directory, { recursive: true, force: true }); }
});