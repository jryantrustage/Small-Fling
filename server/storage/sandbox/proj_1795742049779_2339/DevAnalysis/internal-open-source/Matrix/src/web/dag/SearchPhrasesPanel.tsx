import React, { useEffect, useMemo, useState } from 'react';
import { ConfigStep, ConnectedSources, ProgressBar, useElapsed } from './ConfigSteps.js';

const GROUP_PAGE = 60;

interface DerivedPhrase {
  worksheet_name: string;
  source_row: number;
  source_address: string;
  source_text: string;
  phrase: string;
}

export interface SearchPhraseSelection {
  excludedPhrases?: string[];
  additionalPhrases?: string[];
  additionalPhrasesByScenario?: Record<string, string[]>;
}

interface SearchPhrasesPanelProps {
  nodeId: string;
  selection: SearchPhraseSelection;
  onChange: (patch: SearchPhraseSelection) => void;
}

interface PhraseCandidates {
  phrases: Array<{ worksheetName: string; sourceRow: number; sourceAddress: string; sourceText: string; phrase: string }>;
  inputs: Array<{ nodeId: string; label: string; stale: boolean; preview: boolean }>;
  savedCount: number | null;
  stale: boolean;
  warnings: string[];
}

/** Chip editor over the connected data preview, scoped to this node instance. */
export const SearchPhrasesPanel: React.FC<SearchPhrasesPanelProps> = ({ nodeId, selection, onChange }) => {
  const [phrases, setPhrases] = useState<DerivedPhrase[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState('');
  const [draft, setDraft] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [source, setSource] = useState<PhraseCandidates | null>(null);
  const [visibleGroupCount, setVisibleGroupCount] = useState(GROUP_PAGE);
  const elapsed = useElapsed(loading);
  const [selectedScenarioPhrase, setSelectedScenarioPhrase] = useState<{ scenarioKey: string; phrase: string } | null>(null);

  const excluded = useMemo(() => new Set(selection.excludedPhrases ?? []), [selection.excludedPhrases]);
  const additional = selection.additionalPhrases ?? [];
  const additionalByScenario = selection.additionalPhrasesByScenario ?? {};

  useEffect(() => {
    fetch(`/api/nodes/${encodeURIComponent(nodeId)}/phrase-candidates`)
      .then(async (res) => { const body = await res.json(); if (!res.ok) throw new Error(body.error ?? 'Unable to load phrases.'); return body as PhraseCandidates; })
      .then((body) => {
        setSource(body);
        setError(null);
        setPhrases(body.phrases.map((phrase) => ({ worksheet_name: phrase.worksheetName, source_row: phrase.sourceRow, source_address: phrase.sourceAddress, source_text: phrase.sourceText, phrase: phrase.phrase })));
      })
      .catch((error) => setError(error instanceof Error ? error.message : String(error)))
      .finally(() => setLoading(false));
  }, [nodeId]);

  const uniqueDerived = useMemo(() => {
    const seen = new Set<string>();
    return phrases.filter((p) => {
      if (seen.has(p.phrase)) return false;
      seen.add(p.phrase);
      return true;
    });
  }, [phrases]);

  const groupedPhrases = useMemo(() => {
    const groups = new Map<string, DerivedPhrase[]>();
    for (const phrase of phrases) {
      const key = `${phrase.worksheet_name}|${phrase.source_row}|${phrase.source_address}|${phrase.source_text}`;
      const rows = groups.get(key) ?? [];
      if (!rows.some((row) => row.phrase === phrase.phrase)) rows.push(phrase);
      groups.set(key, rows);
    }
    return [...groups.values()].filter((rows) => {
      if (!filter) return true;
      const haystack = [rows[0].source_text, rows[0].worksheet_name, rows[0].source_address, ...rows.map((row) => row.phrase)].join(' ').toLowerCase();
      return haystack.includes(filter.toLowerCase());
    });
  }, [phrases, filter]);

  const scenarioAdditionalCount = Object.values(additionalByScenario).reduce((count, values) => count + values.length, 0);
  const selectedDerivedCount = uniqueDerived.filter((p) => !excluded.has(p.phrase)).length;
  const includedCount = selectedDerivedCount + additional.length + scenarioAdditionalCount;

  const toggleExcluded = (phrase: string) => {
    const next = new Set(excluded);
    if (next.has(phrase)) next.delete(phrase); else next.add(phrase);
    onChange({ excludedPhrases: [...next] });
  };

  const setScenarioExcluded = (rows: DerivedPhrase[], exclude: boolean) => {
    const next = new Set(excluded);
    rows.forEach((row) => {
      if (exclude) next.add(row.phrase);
      else next.delete(row.phrase);
    });
    onChange({ excludedPhrases: [...next] });
  };

  const addScenarioPhrase = (scenarioKey: string, phrase: string) => {
    const value = normalizeSelectedPhrase(phrase);
    if (!value) return;
    const current = additionalByScenario[scenarioKey] ?? [];
    if (current.some((existing) => existing.toLowerCase() === value.toLowerCase())) return;
    onChange({ additionalPhrasesByScenario: { ...additionalByScenario, [scenarioKey]: [...current, value] } });
  };

  const removeScenarioPhrase = (scenarioKey: string, phrase: string) => {
    const current = additionalByScenario[scenarioKey] ?? [];
    const next = current.filter((value) => value !== phrase);
    const nextByScenario = { ...additionalByScenario };
    if (next.length === 0) delete nextByScenario[scenarioKey];
    else nextByScenario[scenarioKey] = next;
    onChange({ additionalPhrasesByScenario: nextByScenario });
  };

  const addDraft = () => {
    const value = draft.trim();
    if (!value) return;
    if (!additional.includes(value)) onChange({ additionalPhrases: [...additional, value] });
    setDraft('');
  };

  const sheetCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const phrase of uniqueDerived) counts.set(phrase.worksheet_name, (counts.get(phrase.worksheet_name) ?? 0) + 1);
    return [...counts].sort((a, b) => b[1] - a[1]);
  }, [uniqueDerived]);
  const visibleGroups = groupedPhrases.slice(0, visibleGroupCount);
  const sourceTone = !source ? 'muted' : source.stale || source.warnings.length ? 'warn' : 'ok';

  return (
    <div className="phrase-chip-editor">
      <div className="phrase-chip-summary">
        <strong>{includedCount.toLocaleString()}</strong> phrase(s) will be searched
        <span>{uniqueDerived.length.toLocaleString()} derived · {excluded.size.toLocaleString()} removed · {(additional.length + scenarioAdditionalCount).toLocaleString()} custom</span>
      </div>

      <ConfigStep index={1} title="Review the connected source" tone={sourceTone}
        status={loading ? 'Loading...' : source ? `${uniqueDerived.length.toLocaleString()} phrase(s) from ${sheetCounts.length} source(s)${source.stale ? ' · preview (run to persist)' : ''}` : 'Unavailable'}>
        {error && <div role="alert" className="modal-error">{error}</div>}
        {loading && <ProgressBar label="Deriving phrases from connected data…" elapsedMs={elapsed} />}
        {source && <ConnectedSources inputs={source.inputs.map((input) => ({ ...input, detail: input.stale ? 'Run upstream nodes to refresh' : undefined }))} warnings={source.warnings} />}
        {sheetCounts.length > 0 && (
          <div className="phrase-source-chips">
            {sheetCounts.map(([sheet, count]) => (
              <button type="button" key={sheet} className={`wiql-chip ${filter === sheet ? 'is-active' : ''}`} title={`Filter to ${sheet}`} onClick={() => setFilter(filter === sheet ? '' : sheet)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:filter-to'>{sheet} <span className="sheet-multiselect-count">{count.toLocaleString()}</span></button>
            ))}
          </div>
        )}
        {source?.savedCount !== null && source?.savedCount !== undefined && <div className="form-field-help">Last saved run produced {source.savedCount.toLocaleString()} phrase(s) for this node.</div>}
      </ConfigStep>

      <ConfigStep index={2} title="Choose derived phrases" status={`${selectedDerivedCount.toLocaleString()} of ${uniqueDerived.length.toLocaleString()} selected`}>
        <div className="form-field phrase-chip-derived">
          <div className="phrase-chip-toolbar">
            <input type="text" value={filter} placeholder="Filter scenarios or phrases" onChange={(event) => { setFilter(event.target.value); setVisibleGroupCount(GROUP_PAGE); }} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:input:filter-scenarios-or-phra' />
            <button type="button" onClick={() => onChange({ excludedPhrases: [] })} disabled={excluded.size === 0} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:select-all'>Select all</button>
            <button type="button" onClick={() => onChange({ excludedPhrases: uniqueDerived.map((p) => p.phrase) })} disabled={uniqueDerived.length > 0 && excluded.size === uniqueDerived.length} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:clear-all'>Clear all</button>
          </div>
          {loading ? (
            <div className="modal-empty">Loading…</div>
          ) : uniqueDerived.length === 0 ? (
            <div className="modal-empty">No search phrases yet - connect a data source and run the upstream nodes.</div>
          ) : (
            <div className="phrase-scenario-scroll">
              {visibleGroups.map((rows) => {
                const scenario = rows[0];
                const key = scenarioKey(scenario);
                const enabledCount = rows.filter((row) => !excluded.has(row.phrase)).length;
                const scenarioCustomPhrases = additionalByScenario[key] ?? [];
                const quotedPhrases = extractQuotedPhrases(scenario.source_text).filter((phrase) => !rows.some((row) => row.phrase.toLowerCase() === phrase.toLowerCase()) && !scenarioCustomPhrases.some((custom) => custom.toLowerCase() === phrase.toLowerCase()));
                return (
                  <details className="phrase-scenario-group" key={key} open>
                    <summary>
                      <span>{scenario.worksheet_name} row {scenario.source_row} · {scenario.source_address}</span>
                      <strong>{enabledCount + scenarioCustomPhrases.length}/{rows.length + scenarioCustomPhrases.length}</strong>
                      <ScenarioText text={scenario.source_text} onSelectPhrase={(phrase) => setSelectedScenarioPhrase({ scenarioKey: key, phrase })} />
                    </summary>
                    <div className="phrase-scenario-actions">
                      {selectedScenarioPhrase?.scenarioKey === key && (
                        <button type="button" className="phrase-selection-add" onClick={() => { addScenarioPhrase(key, selectedScenarioPhrase.phrase); setSelectedScenarioPhrase(null); window.getSelection()?.removeAllRanges(); }} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:add-selected'>
                          Add selected: {selectedScenarioPhrase.phrase}
                        </button>
                      )}
                      {quotedPhrases.map((phrase) => <button type="button" key={phrase} onClick={() => addScenarioPhrase(key, phrase)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:add-quoted'>Add quoted: {phrase}</button>)}
                      <button type="button" onClick={() => setScenarioExcluded(rows, false)} disabled={enabledCount === rows.length} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:select-group'>Select group</button>
                      <button type="button" onClick={() => setScenarioExcluded(rows, true)} disabled={enabledCount === 0} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:clear-group'>Clear group</button>
                    </div>
                    <div className="phrase-chip-row">
                      {scenarioCustomPhrases.map((phrase) => (
                        <span className="phrase-chip phrase-chip-custom" key={phrase} title={scenario.source_text}>
                          <span className="phrase-chip-label">{phrase}</span>
                          <button type="button" aria-label={`Remove ${phrase}`} onClick={() => removeScenarioPhrase(key, phrase)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:remove'>×</button>
                        </span>
                      ))}
                      {rows.map((p) => {
                        const isExcluded = excluded.has(p.phrase);
                        return (
                          <span className={`phrase-chip ${isExcluded ? 'phrase-chip-excluded' : 'phrase-chip-selected'}`} key={p.phrase} title={p.source_text}>
                            <button type="button" className="phrase-chip-label" onClick={() => toggleExcluded(p.phrase)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:button'>{p.phrase}</button>
                            <button type="button" aria-label={`${isExcluded ? 'Restore' : 'Remove'} ${p.phrase}`} onClick={() => toggleExcluded(p.phrase)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:control'>{isExcluded ? '+' : '×'}</button>
                          </span>
                        );
                      })}
                    </div>
                  </details>
                );
              })}
              {groupedPhrases.length > visibleGroups.length && (
                <button type="button" className="btn-secondary phrase-show-more" onClick={() => setVisibleGroupCount((count) => count + GROUP_PAGE)} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:show-more-of-remaining-s'>
                  Show {Math.min(GROUP_PAGE, groupedPhrases.length - visibleGroups.length).toLocaleString()} more of {(groupedPhrases.length - visibleGroups.length).toLocaleString()} remaining scenario(s)
                </button>
              )}
            </div>
          )}
          <div className="form-field-help">Removed phrases are skipped on the next run. Select text in a scenario to add it as a scenario-specific phrase.</div>
        </div>
      </ConfigStep>

      <ConfigStep index={3} title="Add custom phrases" status={`${(additional.length + scenarioAdditionalCount).toLocaleString()} custom`} defaultOpen={additional.length > 0}>
        <div className="form-field">
          <div className="phrase-chip-add">
            <input type="text" value={draft} aria-label="Custom search phrase" placeholder="Type a phrase and press Enter" onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); addDraft(); } }} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:input:custom-search-phrase' />
            <button type="button" className="btn-primary" onClick={addDraft} disabled={!draft.trim()} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:add'>Add</button>
          </div>
          {additional.length > 0 && (
            <div className="phrase-chip-row">
              {additional.map((phrase) => (
                <span className="phrase-chip phrase-chip-custom" key={phrase}>
                  <span className="phrase-chip-label">{phrase}</span>
                  <button type="button" aria-label={`Remove ${phrase}`} onClick={() => onChange({ additionalPhrases: additional.filter((value) => value !== phrase) })} data-tour-id='SearchPhrasesPanel:SearchPhrasesPanel:button:remove-2'>×</button>
                </span>
              ))}
            </div>
          )}
          <div className="form-field-help">Custom phrases are searched alongside the derived ones.</div>
        </div>
      </ConfigStep>
    </div>
  );
};

const ScenarioText: React.FC<{ text: string; onSelectPhrase: (phrase: string) => void }> = ({ text, onSelectPhrase }) => {
  const captureSelection = (event: React.MouseEvent<HTMLParagraphElement>) => {
    const selection = window.getSelection();
    const value = normalizeSelectedPhrase(selection?.toString() ?? '');
    if (!value || !event.currentTarget.contains(selection?.anchorNode ?? null) || !event.currentTarget.contains(selection?.focusNode ?? null)) return;
    onSelectPhrase(value);
  };

  return (
    <p className="phrase-scenario-text" onMouseUp={captureSelection}>
      {text}
    </p>
  );
};

function scenarioKey(scenario: DerivedPhrase): string {
  return `${scenario.worksheet_name}|${scenario.source_row}|${scenario.source_address}|${scenario.source_text}`;
}

function normalizeSelectedPhrase(value: string): string {
  return value.replace(/^["“”']+|["“”']+$/g, '').replace(/\s+/g, ' ').trim();
}

function extractQuotedPhrases(value: string): string[] {
  const phrases: string[] = [];
  const pattern = /["“”']([^"“”']{2,120})["“”']/g;
  let match: RegExpExecArray | null;
  while ((match = pattern.exec(value)) !== null) {
    const phrase = normalizeSelectedPhrase(match[1]);
    if (phrase && !phrases.some((existing) => existing.toLowerCase() === phrase.toLowerCase())) phrases.push(phrase);
  }
  return phrases;
}
