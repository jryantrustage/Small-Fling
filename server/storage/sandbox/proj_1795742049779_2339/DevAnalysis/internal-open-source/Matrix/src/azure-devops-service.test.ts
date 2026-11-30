import assert from 'node:assert/strict';
import test from 'node:test';
import { resolveWiql } from './azure-devops-service.js';

test('resolves AreaPath values with a single backslash separator', () => {
  const wiql = resolveWiql(
    "SELECT [System.Id] FROM WorkItems WHERE @@PROJECT_FILTER@@@@TITLE_FILTER@@[System.AreaPath] = 'CXU\\\\Product\\\\Chimera'",
    'Requirement ID',
    'CXU',
  );

  assert.equal(
    wiql,
    "SELECT [System.Id] FROM WorkItems WHERE [System.TeamProject] = 'CXU' AND ([System.Title] CONTAINS WORDS 'Requirement ID' OR [System.Description] CONTAINS WORDS 'Requirement ID' OR [System.Tags] CONTAINS 'requirement-id' OR [Microsoft.VSTS.Common.AcceptanceCriteria] CONTAINS WORDS 'Requirement ID') AND [System.AreaPath] = 'CXU\\Product\\Chimera'",
  );
});