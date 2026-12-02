import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { WorkflowDatabase } from './database.js';

test('searches stored work items across title, description, comments, attachments, and links', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-db-'));
  const databasePath = path.join(directory, 'workflow.db');
  const database = await WorkflowDatabase.open(databasePath);
  try {
    await database.createRun('requirements.xlsx');
    await database.upsertWorkItem({
      id: 101,
      rev: 1,
      workItemType: 'User Story',
      title: 'Payment setup',
      state: 'Active',
      url: 'https://example.test/workitems/101',
      areaPath: 'CXU\\Product\\Product - Chimera',
      changedDate: new Date(0).toISOString(),
      descriptionHtml: '<p>Collect card details.</p><a href="https://www.figma.com/design/ABC/Payment?node-id=1&amp;t=test">Payment design</a>',
      acceptanceCriteriaHtml: '<p>Frequency can be monthly.</p>',
      commentsText: 'Routing number was moved out of this flow.',
      attachmentsText: 'voice-signature-wire.png',
      linksText: 'https://figma.example.test/replacement-flow',
      fields: {
        'System.Title': 'Payment setup',
        'Custom.PaymentMechanism': 'credit card',
        'Custom.ReplacementType': 'external replacement',
      },
      searchableText: 'Payment setup credit card external replacement Routing number voice-signature-wire.png https://figma.example.test/replacement-flow',
    }, '<p>Collect card details.</p><a href="https://www.figma.com/design/ABC/Payment?node-id=1&amp;t=test">Payment design</a>', '<p>Frequency can be monthly.</p>');

    const matches = await database.searchStoredWorkItems([
      { worksheetName: 'Requirements', phrase: 'voice signature' },
      { worksheetName: 'Requirements', phrase: 'routing number' },
      { worksheetName: 'Requirements', phrase: 'replacement flow' },
      { worksheetName: 'Requirements', phrase: 'external replacement' },
      { worksheetName: 'Requirements', phrase: 'voice routing' },
    ].map((phrase, index) => ({ ...phrase, sourceRow: index + 1, sourceAddress: `A${index + 1}`, sourceText: `Scenario ${index + 1}` })));

    assert.deepEqual(matches.map((match) => match.matchedPhrase.phrase), ['voice signature', 'routing number', 'replacement flow', 'external replacement']);
    assert.equal(matches[0].id, 101);
    assert.equal(matches[0].url, 'https://example.test/workitems/101');
    assert.equal(matches[0].matchedPhrase.sourceAddress, 'A1');
    assert.equal(matches[0].assignedTo, '');
    assert.equal(matches[0].matchedField, 'Attachments');
    assert.equal(matches[0].matchedTerm, 'voice|signature');
    assert.match(matches[1].matchedValue, /Routing number/);
    assert.equal(matches[1].matchedField, 'Comments');
    assert.equal(matches.some((match) => match.matchedPhrase.phrase === 'voice routing'), false);
    const stored = await database.get<{ fields_json: string; searchable_text: string }>('SELECT fields_json, searchable_text FROM work_items WHERE id = 101');
    assert.equal(JSON.parse(stored?.fields_json ?? '{}')['Custom.ReplacementType'], 'external replacement');
    assert.match(stored?.searchable_text ?? '', /external replacement/);
    const summary = await database.getLatestRunSummary();
    assert.deepEqual(summary.figmaLinks, [{
      url: 'https://www.figma.com/design/ABC/Payment?node-id=1&t=test',
      work_item_ids: [101],
      work_item_titles: ['Payment setup'],
      work_item_urls: ['https://example.test/workitems/101'],
      occurrence_count: 1,
    }]);
  } finally {
    await database.close();
    await rm(directory, { recursive: true, force: true });
  }
});

test('persists workbook rows and exposes scenario-to-phrase-to-work-item trace details', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-trace-db-'));
  const database = await WorkflowDatabase.open(path.join(directory, 'workflow.db'));
  try {
    const runId = await database.createRun('stories.xlsx');
    const workbook = {
      sourceFile: 'stories.xlsx',
      generatedAt: new Date(0).toISOString(),
      worksheets: [{ name: 'Stories', rows: [{ row: 7, cells: [{ column: 2, address: 'B7', value: 'Collect routing number' }] }] }],
    };
    const phrase = { worksheetName: 'Stories', sourceRow: 7, sourceAddress: 'B7', sourceText: 'Collect routing number', phrase: 'routing number' };
    await database.saveWorkbook(runId, workbook);
    await database.savePhrases(runId, [phrase]);
    await database.saveMatches(runId, [{ id: 101, title: 'Payment setup', workItemType: 'Story', state: 'Active', url: 'https://example.test/101', assignedTo: 'Alex Owner', updatedBy: 'Sam Editor', matchedField: 'Comments', matchedTerm: 'routing number', matchedValue: 'Collect routing number', matchedPhrase: phrase }]);

    const persistedRow = await database.get<{ cells_json: string }>('SELECT cells_json FROM workbook_rows WHERE run_id = ? AND source_row = 7', [runId]);
    const persistedCell = await database.get<{ worksheet_name: string; source_row: number; column_number: number; address: string; value_text: string }>('SELECT worksheet_name, source_row, column_number, address, value_text FROM workbook_cells WHERE run_id = ? AND source_row = 7', [runId]);
    const summary = await database.getLatestRunSummary();

    assert.equal(JSON.parse(persistedRow?.cells_json ?? '[]')[0].address, 'B7');
    assert.deepEqual(persistedCell, { worksheet_name: 'Stories', source_row: 7, column_number: 2, address: 'B7', value_text: 'Collect routing number' });
    assert.equal(summary.matches[0].source_text, 'Collect routing number');
    assert.equal(summary.matches[0].assigned_to, 'Alex Owner');
    assert.equal(summary.matches[0].matched_field, 'Comments');
    assert.deepEqual(summary.phraseMatchCounts, [{ worksheet_name: 'Stories', source_row: 7, matched_phrase: 'routing number', count: 1 }]);
  } finally {
    await database.close();
    await rm(directory, { recursive: true, force: true });
  }
});