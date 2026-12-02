import assert from 'node:assert/strict';
import express from 'express';
import { createServer } from 'node:http';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';
import test from 'node:test';
import XLSX from 'xlsx';
import {
  buildCartesianWikiMarkdown,
  DEFAULT_NATIONWIDE_LABEL,
  executeCartesianExpansion,
  US_JURISDICTIONS,
} from './cartesian-expansion.js';
import { WorkflowDatabase } from './database.js';
import { saveGraph } from './workflow-store.js';
import { runWorkflow } from './workflow-runner.js';
import { registerWorkflowRoutes } from './workflow-routes.js';
import type { WorkbookDocument } from './types.js';
import type { WorkflowGraph } from './workflow-model.js';

function makeWorkbook(rows: Array<[string, string, string, string, string]>, scenarioHeader = 'Scenario'): WorkbookDocument {
  const allRows = [
    ['Product', 'Channel', 'State', 'Age', scenarioHeader],
    ...rows,
  ];
  return {
    sourceFile: 'State Requirements for FICUS eApp.xlsx',
    generatedAt: '2026-11-18T00:00:00.000Z',
    worksheets: [
      {
        name: 'Test Scenarios',
        rows: allRows.map((vals, rowIdx) => ({
          row: rowIdx + 1,
          cells: vals.map((val, colIdx) => ({
            column: colIdx + 1,
            address: `${String.fromCharCode(65 + colIdx)}${rowIdx + 1}`,
            value: val,
          })),
        })),
      },
    ],
  };
}

test('executeCartesianExpansion disaggregates comma-separated states, tags All nationwide, deduplicates, and formats Azure DevOps Wiki Markdown', () => {
  const wb = makeWorkbook(
    [
      ['TAWL 2.0', 'Agent Voice Signature', 'CT, NY', '18-85', 'Voice signature is not available'],
      ['TAWL 2.0', 'Agent Voice Signature', 'CA, FL, ID', '18-85', 'Secondary addressee option is displayed'],
      ['TAWL 2.0', 'Agent Voice Signature', 'All', '18-70', 'Coverage amounts are available from $5,000 - $100,000'],
      // Duplicate of CT from row 1 to verify strict deduplication
      ['TAWL 2.0', 'Agent Voice Signature', 'CT', '18-85', 'Voice signature is not available'],
    ],
    'Scenerio' // Also verify tolerance for "Scenerio" header spelling
  );

  const result = executeCartesianExpansion([wb], { allStateMode: 'nationwide' });

  // 2 (CT, NY) + 3 (CA, FL, ID) + 1 (All -> Nationwide) + 0 (duplicate CT skipped) = 6 unique stories
  assert.equal(result.stories.length, 6);
  assert.equal(result.metrics.duplicatesRemoved, 1);
  assert.equal(result.tables[0].name, 'cartesian_user_stories');
  assert.equal(result.tables[0].rows.length, 6);

  assert.deepEqual(
    result.stories.map(s => s.state),
    ['CT', 'NY', 'CA', 'FL', 'ID', DEFAULT_NATIONWIDE_LABEL]
  );
  assert.deepEqual(
    result.stories.map(s => s.story_id),
    ['US-001', 'US-002', 'US-003', 'US-004', 'US-005', 'US-006']
  );

  // Verify exact user story template structure on US-001
  const first = result.stories[0];
  assert.match(first.story_markdown, /^---\n## US-001: TAWL 2\.0 - Agent Voice Signature - CT \(18-85\)/);
  assert.ok(first.story_markdown.includes('* **Product:** TAWL 2.0'));
  assert.ok(first.story_markdown.includes('* **Channel:** Agent Voice Signature'));
  assert.ok(first.story_markdown.includes('* **Applicable State(s):** CT'));
  assert.ok(first.story_markdown.includes('* **Target Age Range:** 18-85'));
  assert.ok(first.story_markdown.includes(`* **Scenario ID / Reference:** ${first.scenario_reference}`));
  assert.ok(
    first.story_markdown.includes(
      'As an insurance agent utilizing the **Agent Voice Signature** channel for **TAWL 2.0**,'
    )
  );
  assert.ok(
    first.story_markdown.includes(
      'I want the system to enforce that **Voice signature is not available**,'
    )
  );
  assert.ok(
    first.story_markdown.includes(
      '* **Given** an applicant residing in **CT** within the age bracket of **18-85**,'
    )
  );
  assert.ok(
    first.story_markdown.includes(
      '* **When** processing an application under the **TAWL 2.0** via **Agent Voice Signature**,'
    )
  );
  assert.ok(
    first.story_markdown.includes(
      '* **Then** the system must apply the rule: *Voice signature is not available*.'
    )
  );

  // Verify full Azure DevOps Wiki Markdown document has frontmatter, [[_TOC_]], and every independent story block
  assert.ok(result.markdown.startsWith('---\ntitle: "Cartesian Expanded User Stories"'));
  assert.ok(result.markdown.includes('[[_TOC_]]'));
  for (const id of ['US-001', 'US-002', 'US-003', 'US-004', 'US-005', 'US-006']) {
    assert.ok(result.markdown.includes(`## ${id}:`), `Expected ${id} block in Wiki Markdown`);
  }
});

test('executeCartesianExpansion expands "All" and "All except ..." across U.S. jurisdictions when configured', () => {
  const wb = makeWorkbook([
    ['TAWL 2.0', 'Agent Voice Signature', 'All', '18-70', 'Coverage rule A'],
    ['TAWL 2.0', 'Agent Voice Signature', 'All except CA and FL', '18-85', 'Authorization rule B'],
  ]);

  const expanded = executeCartesianExpansion([wb], { allStateMode: 'us-jurisdictions' });
  assert.equal(
    expanded.stories.length,
    US_JURISDICTIONS.length + (US_JURISDICTIONS.length - 2)
  );
  const ruleBStates = expanded.stories
    .filter(s => s.scenario === 'Authorization rule B')
    .map(s => s.state);
  assert.equal(ruleBStates.includes('CA'), false);
  assert.equal(ruleBStates.includes('FL'), false);
  assert.equal(ruleBStates.includes('TX'), true);
});

test('DAG pipeline Convert Workbook to JSON -> Cartesian Expansion -> Tab Data Table Result persists stories and serves Results view', async () => {
  const directory = await mkdtemp(path.join(tmpdir(), 'matrix-cartesian-'));
  const databasePath = path.join(directory, 'workflow.db');
  const excelPath = path.join(directory, 'State Requirements for FICUS eApp.xlsx');
  const jsonPath = path.join(directory, 'workbook.json');
  const mediaPath = path.join(directory, 'media');

  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(
    workbook,
    XLSX.utils.aoa_to_sheet([
      ['Product', 'Channel', 'State', 'Age', 'Scenario'],
      ['TAWL 2.0', 'Agent Voice Signature', 'CT, NY', '18-85', 'Voice signature is not available'],
      ['TAWL 2.0', 'Agent Voice Signature', 'All', '18-70', 'Coverage amounts are available from $5,000 - $100,000'],
    ]),
    'Test Scenarios'
  );
  XLSX.writeFile(workbook, excelPath);

  const graph: WorkflowGraph = {
    version: 1,
    nodes: [
      { id: 'cw', type: 'convert-workbook-to-json', label: 'Convert Workbook to JSON' },
      { id: 'ce', type: 'cartesian-expansion', label: 'Cartesian Expansion' },
      { id: 'tr', type: 'tab-data-table-result', label: 'Tab Data Table Result' },
    ],
    edges: [
      { id: 'cw--ce', source: 'cw', sourcePort: 'output', target: 'ce', targetPort: 'data' },
      { id: 'ce--tr', source: 'ce', sourcePort: 'output', target: 'tr', targetPort: 'data' },
    ],
  };

  const database = await WorkflowDatabase.open(databasePath);
  await saveGraph(database, graph);
  await database.saveNodeConfig('cw', {
    selectedFile: 'State Requirements for FICUS eApp.xlsx',
    selectedSheet: 'Test Scenarios',
    selectedSheets: ['Test Scenarios'],
  });
  await database.saveNodeConfig('ce', {
    sheetName: 'Test Scenarios',
    allStateMode: 'nationwide',
  });

  await runWorkflow(
    database,
    {
      workbookPath: excelPath,
      jsonPath,
      mediaPath,
      inputDir: directory,
      maxPhrases: 0,
      skipAzure: true,
      useEntraAuth: false,
      syncContent: false,
    },
    { onNodeState: () => undefined }
  );

  const persistedRows = await database.all<Record<string, unknown>>(
    'SELECT story_id, product, channel, state, age_range, scenario_reference FROM main.cartesian_user_stories ORDER BY id ASC'
  );
  assert.equal(persistedRows.length, 3);
  assert.deepEqual(
    persistedRows.map(r => r.state),
    ['CT', 'NY', DEFAULT_NATIONWIDE_LABEL]
  );
  await database.close();

  const app = express();
  app.use(express.json());
  registerWorkflowRoutes(app, databasePath, directory, () => false);
  const server = createServer(app);
  await new Promise<void>(resolve => server.listen(0, '127.0.0.1', resolve));
  const address = server.address();
  assert.ok(address && typeof address !== 'string');
  const base = `http://127.0.0.1:${address.port}`;

  try {
    const res = await fetch(`${base}/api/workflow/results-views`);
    assert.equal(res.status, 200);
    const body = (await res.json()) as {
      views: Array<{ nodeId: string; name: string; table?: { name: string; rows: Array<Record<string, unknown>> } }>;
    };
    assert.equal(body.views.length, 1);
    assert.equal(body.views[0].nodeId, 'tr');
    assert.ok(body.views[0].table);
    assert.equal(body.views[0].table!.rows.length, 3);

    // Select a subset of rows from Tab Data Table Result (e.g., CT and NY) and generate Wiki Markdown
    const selectedSubset = body.views[0].table!.rows.slice(0, 2);
    const wikiMd = buildCartesianWikiMarkdown(selectedSubset, 'Test Scenarios');
    assert.ok(wikiMd.includes('story_count: 2'));
    assert.ok(wikiMd.includes('## US-001: TAWL 2.0 - Agent Voice Signature - CT (18-85)'));
    assert.ok(wikiMd.includes('## US-002: TAWL 2.0 - Agent Voice Signature - NY (18-85)'));
    assert.equal(wikiMd.includes('## US-003:'), false);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) => server.close(err => (err ? reject(err) : resolve())));
    await rm(directory, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
});
