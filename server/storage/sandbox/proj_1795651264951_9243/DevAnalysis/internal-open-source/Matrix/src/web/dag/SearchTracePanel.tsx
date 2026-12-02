import React from 'react';
import type { SearchTraceEvent } from './types.js';

interface SearchTracePanelProps {
  events: SearchTraceEvent[];
}

/** "Search Azure DevOps" node's live detail trace: streams each phrase's resolved WIQL and result count
 * as the search actually runs, via the search-trace socket events. */
export const SearchTracePanel: React.FC<SearchTracePanelProps> = ({ events }) => {
  return (
    <div className="form-field">
      <label>Live search trace</label>
      {events.length === 0 ? (
        <div className="modal-empty">No trace yet - trigger a run to see per-phrase WIQL and match counts here.</div>
      ) : (
        <div className="search-trace-panel">
          {events.map((event, i) => (
            <div className="search-trace-row" key={i}>
              <span className="search-trace-row-phrase">{event.phrase}</span>
              <span className="search-trace-row-wiql">{event.wiql}</span>
              {event.phase === 'result' && <span className="search-trace-row-result">{event.matchCount} match(es)</span>}
              {event.phase === 'error' && <span className="search-trace-row-error">Error: {event.error}</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
