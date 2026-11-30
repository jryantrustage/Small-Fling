import assert from 'node:assert/strict';
import test from 'node:test';
import { deriveRequirementSearchProfile, deriveSearchPhrases } from './workbook-service.js';
import type { WorkbookDocument } from './types.js';

test('derives distinctive voice signature concepts instead of requirement sentence text', () => {
  const profile = deriveRequirementSearchProfile('When the voice signature API fails, the agent is informed to read authorization language and access number and access code are unavailable', 'REQ-1');

  assert.equal(profile.requirementId, 'REQ-1');
  assert.deepEqual(profile.primaryConcepts, ['voice signature', 'authorization language']);
  assert.deepEqual(profile.secondaryConcepts, ['access code', 'access number']);
  assert.ok(profile.keywordGroups.some((group) => group.includes('voice recording')));
  assert.ok(profile.wiqlSearchTerms.some((term) => term.includes('[Microsoft.VSTS.Common.AcceptanceCriteria]')));
  assert.ok(profile.figmaSearchTerms.includes('security code'));
});

test('ranks medical and payment anchors ahead of generic workflow language', () => {
  const workbook: WorkbookDocument = {
    sourceFile: 'test.xlsx',
    generatedAt: new Date(0).toISOString(),
    worksheets: [
      {
        name: 'Requirements',
        rows: [
          {
            row: 1,
            cells: [
              { column: 1, address: 'A1', value: 'If the applicant answers yes on the screen to CHF, AFib, dialysis, or credit card payment frequency question, display a modal.' },
            ],
          },
        ],
      },
    ],
  };

  const phrases = deriveSearchPhrases(workbook, 10).map((phrase) => phrase.phrase);

  assert.deepEqual(phrases.slice(0, 6), ['AFib', 'atrial fibrillation', 'CHF', 'congestive heart failure', 'dialysis', 'renal dialysis']);
  assert.ok(phrases.includes('credit card'));
  assert.ok(phrases.includes('payment frequency'));
  assert.ok(!phrases.includes('applicant'));
  assert.ok(!phrases.includes('screen'));
  assert.ok(!phrases.includes('question'));
});

test('zero phrase limit keeps row-level provenance without collapsing matching scenarios', () => {
  const workbook: WorkbookDocument = {
    sourceFile: 'test.xlsx',
    generatedAt: new Date(0).toISOString(),
    worksheets: [{
      name: 'Test Scenarios',
      rows: [
        { row: 4, cells: [{ column: 2, address: 'B4', value: 'Collect a routing number for direct bill payment.' }] },
        { row: 9, cells: [{ column: 2, address: 'B9', value: 'Validate the routing number before continuing.' }] },
      ],
    }],
  };

  const phrases = deriveSearchPhrases(workbook, 0).filter((phrase) => phrase.phrase === 'routing number');

  assert.equal(phrases.length, 2);
  assert.deepEqual(phrases.map((phrase) => phrase.sourceRow), [4, 9]);
  assert.deepEqual(phrases.map((phrase) => phrase.sourceAddress), ['B4', 'B9']);
  assert.match(phrases[0].sourceText, /direct bill/);
});

test('derives quoted phrases from scenario text as their own search phrases', () => {
  const workbook: WorkbookDocument = {
    sourceFile: 'test.xlsx',
    generatedAt: new Date(0).toISOString(),
    worksheets: [{
      name: 'Test Scenarios',
      rows: [{
        row: 7,
        cells: [{ column: 5, address: 'E7', value: 'Clicking "No, Continue Application" allows continuing while clicking "Yes, Cancel Application" cancels the application.' }],
      }],
    }],
  };

  const phrases = deriveSearchPhrases(workbook, 0).map((phrase) => phrase.phrase);

  assert.ok(phrases.includes('No, Continue Application'));
  assert.ok(phrases.includes('Yes, Cancel Application'));
});
