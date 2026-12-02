import React, { useMemo } from 'react';
import { useNodeContext } from './MetadataPanels';
import { isWorkbook } from '../../workflow-values';
import {
  DEFAULT_NATIONWIDE_LABEL,
  executeCartesianExpansion,
  type AllStateExpansionMode,
  type CartesianExpansionConfig,
} from '../../cartesian-expansion';

interface CartesianExpansionPanelProps {
  nodeId: string;
  config: Record<string, unknown>;
  onChange: (value: Record<string, unknown>) => void;
}

export const CartesianExpansionPanel: React.FC<CartesianExpansionPanelProps> = ({
  nodeId,
  config,
  onChange,
}) => {
  const { context, error } = useNodeContext(nodeId);
  const settings = config as CartesianExpansionConfig;

  const inputPayloads = useMemo(
    () => (context?.inputs ?? []).map(inp => inp.artifact.data).filter(d => d != null),
    [context?.inputs]
  );

  const availableSheets = useMemo(() => {
    const names: string[] = [];
    for (const payload of inputPayloads) {
      if (isWorkbook(payload)) {
        for (const sheet of payload.worksheets) {
          if (!names.includes(sheet.name)) names.push(sheet.name);
        }
      }
    }
    return names;
  }, [inputPayloads]);

  const previewResult = useMemo(() => {
    if (inputPayloads.length === 0) return null;
    try {
      return { result: executeCartesianExpansion(inputPayloads, settings), error: null as string | null };
    } catch (err) {
      return { result: null, error: err instanceof Error ? err.message : String(err) };
    }
  }, [inputPayloads, settings]);

  const update = (patch: Partial<CartesianExpansionConfig>) => {
    onChange({ ...config, ...patch });
  };

  const sheetName = settings.sheetName ?? 'Test Scenarios';
  const allStateMode: AllStateExpansionMode = settings.allStateMode ?? 'nationwide';

  return (
    <div className="data-node-panel cartesian-expansion-panel">
      {error && (
        <div role="alert" className="dag-node-error">
          {error}
        </div>
      )}
      {previewResult?.error && (
        <div role="alert" className="dag-node-error">
          {previewResult.error}
        </div>
      )}

      <div className="data-node-actions" style={{ flexWrap: 'wrap', gap: 12 }}>
        <label style={{ flex: '1 1 220px' }}>
          Source worksheet name
          {availableSheets.length > 0 ? (
            <select
              aria-label="Source worksheet name"
              value={availableSheets.includes(sheetName) ? sheetName : (availableSheets.find(s => s.toLowerCase() === sheetName.toLowerCase()) ?? availableSheets[0])}
              onChange={e => update({ sheetName: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:select:sheet-name"
            >
              {availableSheets.map(name => (
                <option key={name} value={name}>
                  {name}
                </option>
              ))}
            </select>
          ) : (
            <input
              type="text"
              aria-label="Source worksheet name"
              placeholder="Test Scenarios"
              value={sheetName}
              onChange={e => update({ sheetName: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:sheet-name"
            />
          )}
        </label>

        <label style={{ flex: '1 1 260px' }}>
          &quot;All&quot; State disaggregation policy
          <select
            aria-label="All State disaggregation policy"
            value={allStateMode}
            onChange={e => update({ allStateMode: e.target.value as AllStateExpansionMode })}
            data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:select:all-state-mode"
          >
            <option value="nationwide">
              Generalized Nationwide / Default Tag (&quot;{DEFAULT_NATIONWIDE_LABEL}&quot;)
            </option>
            <option value="us-jurisdictions">
              Expand &quot;All&quot; to All 51 U.S. Jurisdictions (50 States + DC)
            </option>
            <option value="product-jurisdictions">
              Expand &quot;All&quot; to Applicable Product-Line Jurisdictions
            </option>
          </select>
        </label>

        <label style={{ flex: '0 0 120px' }}>
          Story ID prefix
          <input
            type="text"
            aria-label="Story ID prefix"
            placeholder="US"
            value={settings.storyIdPrefix ?? 'US'}
            onChange={e => update({ storyIdPrefix: e.target.value })}
            data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:story-id-prefix"
          />
        </label>
      </div>

      <fieldset className="query-editor" style={{ marginTop: 8 }}>
        <legend>Input Column Mapping (Test Scenarios)</legend>
        <div className="data-node-actions" style={{ flexWrap: 'wrap', gap: 10 }}>
          <label style={{ flex: '1 1 130px' }}>
            Product column
            <input
              type="text"
              placeholder="Product"
              value={settings.productColumn ?? 'Product'}
              onChange={e => update({ productColumn: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:product-column"
            />
          </label>
          <label style={{ flex: '1 1 130px' }}>
            Channel column
            <input
              type="text"
              placeholder="Channel"
              value={settings.channelColumn ?? 'Channel'}
              onChange={e => update({ channelColumn: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:channel-column"
            />
          </label>
          <label style={{ flex: '1 1 130px' }}>
            State column
            <input
              type="text"
              placeholder="State"
              value={settings.stateColumn ?? 'State'}
              onChange={e => update({ stateColumn: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:state-column"
            />
          </label>
          <label style={{ flex: '1 1 130px' }}>
            Age column
            <input
              type="text"
              placeholder="Age"
              value={settings.ageColumn ?? 'Age'}
              onChange={e => update({ ageColumn: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:age-column"
            />
          </label>
          <label style={{ flex: '1 1 150px' }}>
            Scenario column
            <input
              type="text"
              placeholder="Scenario"
              value={settings.scenarioColumn ?? 'Scenario'}
              onChange={e => update({ scenarioColumn: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:scenario-column"
            />
          </label>
        </div>

        {allStateMode !== 'nationwide' && (
          <label style={{ display: 'block', marginTop: 8 }}>
            Custom applicable jurisdictions override (optional comma-separated codes)
            <input
              type="text"
              placeholder="Leave blank to use standard U.S. / product-line jurisdictions (e.g., CA, FL, TX, WA)"
              value={settings.customJurisdictions ?? ''}
              onChange={e => update({ customJurisdictions: e.target.value })}
              data-tour-id="CartesianExpansionPanel:CartesianExpansionPanel:input:custom-jurisdictions"
            />
          </label>
        )}
      </fieldset>

      {inputPayloads.length === 0 ? (
        <div className="panel-empty">
          Connect <strong>Convert Workbook to JSON</strong> (or Persist JSON / Map Data Splitter) to preview disaggregated user stories.
        </div>
      ) : previewResult?.result ? (
        <section style={{ marginTop: 10 }}>
          <div className="run-stat-grid" style={{ marginBottom: 10 }}>
            <div className="run-stat">
              <span>{previewResult.result.metrics.inputRowCount.toLocaleString()}</span>
              <label>Source Rows ({previewResult.result.metrics.sourceWorksheet})</label>
            </div>
            <div className="run-stat">
              <span>{previewResult.result.metrics.expandedStoryCount.toLocaleString()}</span>
              <label>Unique User Stories</label>
            </div>
            <div className="run-stat">
              <span>{previewResult.result.metrics.uniqueStates.toLocaleString()}</span>
              <label>Applicable Jurisdictions</label>
            </div>
            <div className="run-stat">
              <span>{previewResult.result.metrics.uniqueAgeRanges.toLocaleString()}</span>
              <label>Age Brackets</label>
            </div>
          </div>

          <h4>
            Cartesian Expansion Preview (showing {Math.min(8, previewResult.result.stories.length)} of{' '}
            {previewResult.result.stories.length.toLocaleString()} distinct stories)
          </h4>
          <div className="data-table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Story ID</th>
                  <th>Product</th>
                  <th>Channel</th>
                  <th>State</th>
                  <th>Age</th>
                  <th>Scenario</th>
                  <th>Reference</th>
                </tr>
              </thead>
              <tbody>
                {previewResult.result.stories.slice(0, 8).map(story => (
                  <tr key={story.story_id}>
                    <td>{story.story_id}</td>
                    <td>{story.product}</td>
                    <td>{story.channel}</td>
                    <td>{story.state}</td>
                    <td>{story.age_range}</td>
                    <td title={story.scenario}>
                      {story.scenario.length > 72 ? `${story.scenario.slice(0, 72)}…` : story.scenario}
                    </td>
                    <td>
                      <code>{story.scenario_reference}</code>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {previewResult.result.stories[0] && (
            <details style={{ marginTop: 10 }}>
              <summary>Sample Azure DevOps Wiki Markdown Story ({previewResult.result.stories[0].story_id})</summary>
              <pre style={{ whiteSpace: 'pre-wrap', fontSize: 12, marginTop: 6 }}>
                {previewResult.result.stories[0].story_markdown}
              </pre>
            </details>
          )}
        </section>
      ) : null}
    </div>
  );
};
