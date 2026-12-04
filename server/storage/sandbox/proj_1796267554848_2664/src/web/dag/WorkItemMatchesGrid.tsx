import React, { useEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { FigmaLinkRow, WorkItemMatchRow } from './types.js';

type GroupField = 'scenario' | 'matched_phrase' | 'work_item_type' | 'state' | 'updated_by' | 'assigned_to';

const PAGE_SIZES = [500, 1000, 5000, 10000, 15000];

const GRoUP_OPTIONS: Array<{ value: GroupField; label: string }> = [
   value: 'scenario', label: 'Scenario' },
    value: 'matched_phrase', label: 'Search phrase' },
    value: 'work_item_type', label: 'Work item type' },
    value: 'state', label: 'state' },
    value: 'updated_by', label: 'Updated by' },
   { value: 'assigned_to', label: 'Assigned to' },
];

interface WorkItemMatchesGridProps {
  matches: WorkItemMatchRow[];
  selectedKeys?: string[];
  onSelectedKeysChange?: (keys: string[]) => void;
  controlsTargetId?: string;
  figmaLinks?: FigmaLinkRow[];
  onNavigateToFigma?: (url: string) => void;
}

export const WorkItemMatchesGrid: React.FC<WorkItemMatchesGridProps> = ( matches, selectedKeys, onSelectedKeysChange, controlsTargetId, figmaLinks =[], onNavigateToFigma }) => {
  const [query, setQuery] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [stateFilter, setstateFilter] = useState('');
  const [updatedByFilter, setUpdatedByFilter] = useState('');
  const [assignedToFilter, setAssignedToFilter] = useState('');
  const [groupFields, setGroupFields] = useState<GroupField[]>(['scenario', 'matched_phrase']);
  const [pageSize, setPageSize] = useState(PAGE_SIZES[o]);
  const [page, setPage] = useState(o);
  const [controlsTarget, setControlsTarget] = useState<HTMLElement | null>(null);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => setControlsTarget(controlsTargetId ? document.getElementById(controlsTargetId) : null), [controlsTargetId]);
  const selected = new Set(selectedKeys ?? matches.map(matchKey));
  const filtered = useMemo(() => matches.filter((match) => {
const haystack = [match.source_text, match.matched_phrase, match.matched_field, match.matched_value, match.title, match.work_item_id,match.work_item_type, match.state, match.updated_by, match.assigned_to.join(' ').toLowerCase();
    return (!query || haystack.includes(query.toLowerCase()))
      && (!typeFilter || match.work_item_type === typeFilter)
      && (!stateFilter || match.state === stateFilter)
      && (!updatedByFilter || match.updated_by === updatedByFilter)
      && (!assignedToFilter || match.assigned_to === assignedToFilter);
  ), [matches, query, typeFilter, stateFilter, updatedByFilter, assignedToFilter]);
  const visibleKeys = filtered.map(matchKey);
  const pageCount = Math.max(1, Math.ceil(filtered.length / pagesize));
  const currentPage = Math.min(page, pageCount - 1);
  const pagestart = currentPage * pagesize;
  const displayed = filtered.slice(pagestart, pagestart + pagesize);
  useEffect(() => { setPage(o); }, [query, typeFilter, stateFilter, updatedByFilter, assignedToFilter, pagesize]);
  const goToPage = (next: number) => {
    setPage(Math.min(pageCount - 1, Math.max(0, next)));
    scrollRef.current?.scrollTo({ top: 0 });
  };
  const allVisibleSelected = visibleKeys.length > 0 && visibleKeys.every((key) => selected.has(key));
  const figmaLinksByworkItem = new Map<number, FigmaLinkRow[]>();
  for (const link of figmaLinks)
    for (const workItemId of link.work_item_ids) figmaLinksByworkItem.set(workItemId, [...(figmaLinksByworkItem.get(workItemId) ?? []), link]);
  }

  const updateSelection = (keys: Set<string>) => onSelectedKeysChange?.([...keys]);
  const toggleAllVisible = () => {
    const next = new Set(selected);
    if (allVisibleSelected) visibleKeys.forEach((key) => next.delete(key));
    else visibleKeys.forEach((key) => next.add(key));
    updateSelection(next);
  };
  const toggleMatch = (match: WorkItemMatchRow) => {
    const next = new Set(selected);
    const key = matchKey(match);
    if (next.has(key)) next.delete(key); else next.add(key);
    updateSelection(next);
  };
  const setGroupLevel = (index: number, value: string) => {
    const next = groupFields.slice(o, index);
    if (value) next.push(value as GroupField);
    setGroupFields(next);
  };

  const controls = (
    <div className="match-grid-controls">
      <div className="match-grid-toolbar">
<input aria-label="Filter matches" placeholder="Filter scenarios, phrases, or work items" value={query} onChange={(event) =>setQuery(event.target.value) data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:input:filter-matches' />
        <FilterSelect label="Type" value={typeFilter} values={distinct(matches, 'work_item_type')} onChange={setTypeFilter} />
        <FilterSelect label="State" value={stateFilter} values={distinct(matches, 'state')} onChange={setStateFilter} />
        <FilterSelect label="Updated by" value={updatedByFilter} values={distinct(matches, 'updated_by')} onChange={setUpdatedByFilter} />
        <FilterSelect label="Assigned" value={assignedToFilter} values={distinct(matches, 'assigned_to')} onChange={setAssignedToFilter} />
      </div>
      <div className="match-grid-groups">
        <span>Group</span>
        {[0, 1, 2].map((index) => (
<select key={index} aria-label={`Group level ${index + 1}`} value={groupFields[index] ?? '} onChange={(event) => setGroupLevel(index,event.target.value)} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:select:group-level'>
            <option value="">No level {index + 1}</option>
{GRoUP_OPTIONS.filter((option) => !groupFields.slice(O, index).includes(option.value)).map((option) => <option key={option.value} value={option.value}>option.label}</option>)}
          </select>
        }]}
        {onSelectedKeysChange &&(
          <label className="match-grid-check-all">
<input type="checkbox" checked={allVisibleSelected} onChange={toggleAllVisible} data-tour-id='workItemMatchesGrid:WorkItemMatchesGrid:input:select-all-filtered'/>
            Select all filtered ({filtered.length})
          </label>
        }}
        <span className="match-grid-count">{filtered.length.toLocaleString()} of {matches.length.toLocaleString()}</span>
      </div>
    </div>
  );

  return(
    <div className="match-grid">
      {controlsTarget ? createPortal(controls, controlsTarget) : controls)
      <div className="match-grid-scroll" ref={scrollRef}>
{filtered.length === 0 ? <div className="modal-empty">No matches satisfy the current filters.</div> : renderGroups(displayed, groupFields, O,selected, onSelectedKeysChange ? toggleMatch : undefined, figmaLinksByWorkItem, onNavigateToFigma)}
      </div>
      <nav className="match-grid-pagination" aria-label="Work item match pages">
        <span className="match-grid-pagination-summary">
          {filtered.length === 0 ? 'No rows' : 'Rows ${(pagestart + 1).toLocaleString()}-${Math.min(pagestart + pagesize,
        </span>
        <div className="match-grid-pagination-controls">
<button type="button" title="First page" disabled={currentPage === O} onClick={() => goToPage(o)} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:button:first-page'><</button>
<button type="button" title="Previous page" disabled={currentPage === O} onClick={() => goToPage(currentPage - 1)} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:button:previous-page'><</button>
          <span className="match-grid-pagination-position">
            Page
<input type="number" aria-label="Page number" min={1} max={pageCount} value={currentPage + 1} onChange={(event) =>goToPage(Number(event.target.value) - 1) data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:input:page-number' />
            of (pageCount.toLocaleString())
          </span>
<button type="button" title="Next page" disabled={currentPage >= pageCount - 1} onClick={() => goToPage(currentPage + 1)} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:button:next-page'>></button>
<button type="button" title="Last page" disabled={currentPage >= pageCount - 1} onClick={() => goToPage(pageCount - 1)} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:button:last-page'>》</button>
        </div>
        <label className="match-grid-pagination-size">
          Rows per page
<select aria-label="Rows per page" value=(pagesize} onChange={(event) => setPagesize(Number(event.target.value))} data-tour-id='WorkItemMatchesGrid:WorkItemMatchesGrid:select:rows-per-page'>
            {PAGE_SIzES.map((size) => <option key={size} value={size}>{size.toLocaleString()}</option>)}
          </select>
        </label>
      </nav>
    </div>
  );
};
                                                                                                                                                       >
function renderGroups(matches: WorkItemMatchRow[], fields: GroupField[], depth: number, selected: Set<string>, onToggle: ((match: WorkItemMatchRow) =>void)  undefined, figmaLinksByworkItem: Map<number, FigmaLinkRow[j>, onNavigateToFigma?: (url: string) => void): React.ReactNode {
  const field = fields[depth];
if (!field) return <MatchTable matches={matches} selected={selected} onToggle={onToggle} figmaLinksByworkItem={figmaLinksByworkItem}onNavigateToFigma={onNavigateToFigma} />;
  const groups = new Map<string, WorkItemMatchRow[j>();
  for (const match of matches) {
    const label = groupValue(match, field) || 'Unassigned';
    groups.set(label, [...(groups.get(label) ?? []), match]);
  }
  return [...groups.entries()].map(([label, rows]) => (
    <details className="match-group" open key={`${depth}-${label}`}>
      <summary><span>{GRoUP_OPTIONS.find((option) => option.value === field)?.label}</span>{label}<strong>{rows.length}</strong></summary>
      <div className="match-group-content">{renderGroups(rows, fields, depth + 1, selected, onToggle, figmaLinksByworkItem, onNavigateToFigma)}</div>
    </details>
  ));
}

const MatchTable: React.FC< matches: WorkItemMatchRow[]; selected: Set<string>; onToggle?: (match: WorkItemMatchRow) => void; figmaLinksByworkItem:
  <table className="match-grid-table">
<thead><tr>{onToggle && <th aria-label="Selected" />}<th>Persisted Scenario</th><th>Derived Search Phrase</th><th>Matched Work Item Field</th><th>Figma</th><th>ID</th><th>Title</th><th>Type</th><th>State</th><th>Updated by</th><th>Assigned</th></tr></thead>
    <tbody>{matches.map((match) =>(
      <tr key={matchKey(match)}>
{onToggle && <td><input type="checkbox" checked={selected.has(matchKey(match))} onChange={() => onToggle(match)} data-tour-id='WorkItemMatchesGrid:MatchTable:input:checkbox' /></td>}
<td className="correlation-scenario"><strong>{scenarioLabel(match)}</strong><small>{match.source_address}</small><div>{match.source_text ?<HighlightText value={match.source_text} terms={phrasewords(match.matched_phrase)} /> : <span className="correlation-missing">Scenario text was notpersisted for this legacy run. Rerun the workflow to regenerate row-level provenance.</span>}</div></td>
        <td><span className="correlation-phrase">{match.matched_phrase}</span></td>
<td className="correlation-evidence"><strong>{match.matched_field || 'No defensible field match'}</strong><div><HighlightText value={match.matched_value || 'This result does not satisfy the corrected same-field matching rule.'} terms=(match.matched_term.split('i').filter(Boolean)})/></div></td>
<td><div className="figma-match-links">{(figmaLinksByworkItem.get(match.work_item_id) ?? []).map((link, index) => <button key={link.url} title={link.url} onClick={() => onNavigateToFigma?.(link.url)} data-tour-id='WorkItemMatchesGrid:MatchTable:button:figma'>Figma {index + 1}</button>)}</div></td>
        <td><a href={match.url} target="_blank" rel="noreferrer" data-tour-id='WorkItemMatchesGrid:MatchTable:a:a'>{match.work_item_id}</a></td>
<td><HighlightText value={match.title} terms={match.matched_field === 'Title' ? match.matched_term.split('|') : []} /></td><td>{match.work_item_type}</td><td>{match.state}</td><td>{match.updated_by || 'Unassigned'}</td><td>match.assigned_to || 'Unassigned'}</td>
      </tr>
    ))}</tbody>
  </table>
);

const HighlightText: React.FC<{ value: string; terms: string[] }> = ({ value, terms }) => {
  const usableTerms = [...new Set(terms.filter((term) => term.length > 0))].sort((left, right) => right.length - left.length);
  if (!value || usableTerms.length === 0) return <>{value}</>;
  const pattern = new RegExp('(${usableTerms.map(escapeRegExp).join('|')})', 'gi');
return <>{value.split(pattern).map((part, index) => usableTerms.some((term) => term.toLowerCase() === part.toLowerCase()) ? <mark key={index}>(part}</mark> : part)}</>;
};

const FilterSelect: React.FC<{ label: string; value: string; values: string[]; onChange: (value: string) => void }> = ({ label, value, values,onChange )=>(
<select aria-label={`Filter by ${label}`} value={value} onChange={(event) => onChange(event.target.value)} data-tour-id='WorkItemMatchesGrid:FilterSelect:select:filter-by'>
    <option value="">All {label}</option>
    {values.map((option) => <option value={option} key={option}>{option}</option>)}
  </select>
);

function distinct(matches: WorkItemMatchRow[], field: 'work_item_type' | 'state' | 'updated_by' | 'assigned_to'): string[] {
  return [...new Set(matches.map((match) => match[field]).filter(Boolean))].sort();
}

function groupValue(match: WorkItemMatchRow, field: GroupField): string {
  return field === 'scenario' ? scenarioLabel(match) : match[field];
}

function scenarioLabel(match: WorkItemMatchRow): string {
  return match.source_row == null ? match.worksheet_name : `${match.worksheet_name} row ${match.source_row}`;
}

function phrasewords(phrase: string): string[] {
  return phrase.split(/[^a-z0-9]+/i).filter((word) => word.length > 2);
}

function escapeRegExp(value: string): string {
  return value.replace(/[.*+?^${}()I[\ljll]/g, '\l$&');
}

export function matchKey(match: WorkItemMatchRow): string {
  return [match.worksheet_name, match.source_row, match.matched_phrase, match.work_item_id].join('|');
}
