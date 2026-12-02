import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { resolveWorkbookPath } from './workbook-path.js';

test('prefers an explicit workbook path', () => {
  const expected = path.join(tmpdir(), 'explicit-workbook.xlsx');
  assert.equal(resolveWorkbookPath(['node', 'script', '--workbook', expected], process.cwd()), expected);
});

test('picks a workbook from the project root when present', () => {
  const projectRoot = mkdtempSync(path.join(tmpdir(), 'matrix-project-'));
  const workbookPath = path.join(projectRoot, 'State Requirements for FICUS eApp.xlsx');
  writeFileSync(workbookPath, 'placeholder');

  const resolved = resolveWorkbookPath(['node', 'script'], projectRoot);
  assert.equal(resolved, workbookPath);
});

test('throws a clear error when no workbook is available', () => {
  const projectRoot = mkdtempSync(path.join(tmpdir(), 'matrix-missing-'));
  assert.throws(() => resolveWorkbookPath(['node', 'script'], projectRoot), /No workbook file was found/i);
});

test('ignores temporary Office lock files starting with ~$', () => {
  const projectRoot = mkdtempSync(path.join(tmpdir(), 'matrix-lockfile-'));
  writeFileSync(path.join(projectRoot, '~$LifeeAppWebAutomation-UAF.xlsx'), 'lock');
  const realWorkbook = path.join(projectRoot, 'LifeeAppWebAutomation-UAF.xlsx');
  writeFileSync(realWorkbook, 'placeholder');

  const resolved = resolveWorkbookPath(['node', 'script'], projectRoot);
  assert.equal(resolved, realWorkbook);
});
