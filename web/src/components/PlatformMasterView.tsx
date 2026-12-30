import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Database,
  Download,
  FileCode2,
  FileDiff,
  FilePlus2,
  Filter,
  Loader2,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import type {
  PlatformProjectDashboardItem,
  PlatformProjectFileItem,
  PlatformScanDiffFileItem,
  PlatformScanDiffResponse,
} from '../types';
import { api, apiJson } from '../utils/apiClient';
import { formatBytesCompact } from '../utils/formatters';

export type PlatformFileStatusFilter = 'all' | 'confirmed' | 'auto_skipped' | 'modified' | 'new';

export interface PlatformMasterViewProps {
  activeProjectId?: string | null;
  activeBundleName?: string | null;
  refreshSignal?: number;
  onMasterOverrideApplied?: () => void;
}

const CANONICAL_PLATFORM_SHORT_LABELS: Record<string, string> = {
  'insurance-provider-adapter': 'Insurance Provider Adapter',
  'common-ui': 'Common UI',
  'astro-ui': 'Astro UI',
  'insurance-app': 'Insurance App',
  'life-product-config': 'Life Product Config (Generator)',
  'mock-ipa': 'Mock IPA',
  'entity-upgrader': 'Entity Upgrader',
};

const FALLBACK_PLATFORMS: PlatformProjectDashboardItem[] = [
  'insurance-provider-adapter',
  'common-ui',
  'astro-ui',
  'insurance-app',
  'life-product-config',
  'mock-ipa',
  'entity-upgrader',
].map((id) => ({
  platform_project_id: id,
  slug: id,
  display_name: CANONICAL_PLATFORM_SHORT_LABELS[id] || id,
  path_aliases: [],
  total_master_files: 0,
  confirmed_100pct_count: 0,
  total_lines: 0,
  total_bytes: 0,
  last_scan_at: null,
  latest_scan_summary: {
    scan_id: null,
    bundle_id: null,
    bundle_name: null,
    unchanged_skipped: 0,
    modified: 0,
    new: 0,
    unconfirmed_master: 0,
    total_files: 0,
    estimated_lines_saved: 0,
  },
}));

const STATUS_FILTER_OPTIONS: Array<{ id: PlatformFileStatusFilter; label: string }> = [
  { id: 'all', label: 'All Files' },
  { id: 'confirmed', label: '100% Confirmed' },
  { id: 'auto_skipped', label: 'Master ✔ Skip' },
  { id: 'modified', label: 'Modified' },
  { id: 'new', label: 'New' },
];

function formatRelativeScanBadge(iso?: string | null): string {
  if (!iso) return 'No scan';
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return 'Scanned';
  const diffSec = Math.max(0, Math.floor((Date.now() - dt.getTime()) / 1000));
  if (diffSec < 60) return 'Just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 86400 * 14) return `${Math.floor(diffSec / 86400)}d ago`;
  return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric' });
}

function formatSignedDelta(delta: number, suffix = ''): string {
  if (!delta) return '';
  return `${delta > 0 ? '+' : ''}${delta.toLocaleString()}${suffix}`;
}

function resolveChangeStatusKind(
  file: PlatformProjectFileItem
): 'master_skip' | 'modified' | 'new' | 'confirmed' | 'unconfirmed' {
  const st = String(file.last_change_status || '').toLowerCase();
  if (file.auto_skipped || st === 'unchanged_master_match' || st === 'unchanged_skip') {
    return 'master_skip';
  }
  if (st === 'modified') return 'modified';
  if (st === 'new') return 'new';
  if (file.is_100pct_confirmed) return 'confirmed';
  return 'unconfirmed';
}

export const PlatformMasterView: React.FC<PlatformMasterViewProps> = ({
  activeProjectId,
  activeBundleName,
  refreshSignal = 0,
  onMasterOverrideApplied,
}) => {
  const [projects, setProjects] = useState<PlatformProjectDashboardItem[]>(FALLBACK_PLATFORMS);
  const [selectedPlatformId, setSelectedPlatformId] = useState<string>('insurance-app');
  const [hasInitializedSelection, setHasInitializedSelection] = useState(false);

  const [statusFilter, setStatusFilter] = useState<PlatformFileStatusFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [scopeToLatestScan, setScopeToLatestScan] = useState(false);

  const [files, setFiles] = useState<PlatformProjectFileItem[]>([]);
  const [scanDiffMap, setScanDiffMap] = useState<Record<string, PlatformScanDiffFileItem>>({});
  const [isLoadingProjects, setIsLoadingProjects] = useState(false);
  const [isLoadingFiles, setIsLoadingFiles] = useState(false);
  const [overridingPaths, setOverridingPaths] = useState<Record<string, boolean>>({});
  const [feedbackBanner, setFeedbackBanner] = useState<{ kind: 'success' | 'error'; message: string } | null>(null);

  // "Export for Analyzer" header action group state
  const [exportScope, setExportScope] = useState<'current' | 'all'>('current');
  const [includeSha256, setIncludeSha256] = useState(true);
  const [isDownloadingManifest, setIsDownloadingManifest] = useState(false);
  const [isCopyingManifest, setIsCopyingManifest] = useState(false);
  const [justCopiedManifest, setJustCopiedManifest] = useState(false);
  const [exportToast, setExportToast] = useState<{
    kind: 'success' | 'error';
    title: string;
    detail: string;
  } | null>(null);

  // Debounce search query slightly so rapid typing stays smooth
  useEffect(() => {
    const h = window.setTimeout(() => setDebouncedSearch(searchQuery.trim()), 140);
    return () => window.clearTimeout(h);
  }, [searchQuery]);

  const fetchPlatformProjects = useCallback(async () => {
    setIsLoadingProjects(true);
    try {
      const data = await apiJson<{ status: string; projects?: PlatformProjectDashboardItem[] }>(
        '/api/platform/projects'
      );
      if (data?.projects && Array.isArray(data.projects) && data.projects.length > 0) {
        setProjects(data.projects);
        if (!hasInitializedSelection) {
          setHasInitializedSelection(true);
          const bundleLow = String(activeBundleName || '').toLowerCase();
          const matchedFromBundle = bundleLow
            ? data.projects.find((p) =>
                [p.platform_project_id, p.slug, ...(p.path_aliases || [])].some((a) =>
                  bundleLow.includes(String(a || '').toLowerCase())
                )
              )
            : undefined;
          const firstPopulated =
            matchedFromBundle ||
            data.projects.find((p) => p.total_master_files > 0 || p.last_scan_at) ||
            data.projects.find((p) => p.platform_project_id === 'insurance-app') ||
            data.projects[0];
          if (firstPopulated) {
            setSelectedPlatformId(firstPopulated.platform_project_id);
          }
        }
      }
    } finally {
      setIsLoadingProjects(false);
    }
  }, [activeBundleName, hasInitializedSelection]);

  const selectedPlatform = useMemo(
    () =>
      projects.find((p) => p.platform_project_id === selectedPlatformId) ||
      projects[0] ||
      FALLBACK_PLATFORMS[0],
    [projects, selectedPlatformId]
  );

  const activeScanId = selectedPlatform?.latest_scan_summary?.scan_id || null;

  const fetchPlatformFilesAndDiff = useCallback(async () => {
    if (!selectedPlatformId) return;
    setIsLoadingFiles(true);
    try {
      const qs = new URLSearchParams();
      if (statusFilter && statusFilter !== 'all') qs.set('status', statusFilter);
      if (debouncedSearch) qs.set('search', debouncedSearch);
      if (scopeToLatestScan && activeScanId) qs.set('scan_id', activeScanId);

      const filesUrl = `/api/platform/projects/${encodeURIComponent(selectedPlatformId)}/files${
        qs.toString() ? `?${qs.toString()}` : ''
      }`;
      const [filesRes, diffRes] = await Promise.all([
        apiJson<{ status: string; files?: PlatformProjectFileItem[] }>(filesUrl),
        activeScanId
          ? apiJson<PlatformScanDiffResponse>(`/api/platform/scans/${encodeURIComponent(activeScanId)}/diff`)
          : Promise.resolve(null),
      ]);

      setFiles(Array.isArray(filesRes?.files) ? filesRes.files : []);
      if (diffRes && Array.isArray(diffRes.files)) {
        const map: Record<string, PlatformScanDiffFileItem> = {};
        for (const item of diffRes.files) {
          if (item.platform_project_id === selectedPlatformId && item.normalized_path) {
            map[item.normalized_path.toLowerCase()] = item;
          }
        }
        setScanDiffMap(map);
      } else {
        setScanDiffMap({});
      }
    } finally {
      setIsLoadingFiles(false);
    }
  }, [selectedPlatformId, statusFilter, debouncedSearch, scopeToLatestScan, activeScanId]);

  useEffect(() => {
    void fetchPlatformProjects();
  }, [fetchPlatformProjects, refreshSignal]);

  useEffect(() => {
    void fetchPlatformFilesAndDiff();
  }, [fetchPlatformFilesAndDiff, refreshSignal]);

  // Auto-dismiss transient feedback banner after 5s
  useEffect(() => {
    if (!feedbackBanner) return;
    const h = window.setTimeout(() => setFeedbackBanner(null), 5000);
    return () => window.clearTimeout(h);
  }, [feedbackBanner]);

  // Auto-dismiss Export for Analyzer confirmation toast after 5s
  useEffect(() => {
    if (!exportToast) return;
    const h = window.setTimeout(() => setExportToast(null), 5000);
    return () => window.clearTimeout(h);
  }, [exportToast]);

  const exportableConfirmedCount = useMemo(() => {
    if (exportScope === 'all') {
      return projects.reduce((sum, p) => sum + Number(p.confirmed_100pct_count || 0), 0);
    }
    return Number(selectedPlatform.confirmed_100pct_count || 0);
  }, [exportScope, projects, selectedPlatform]);

  const buildManifestExportUrl = useCallback(
    (download: boolean) => {
      const qs = new URLSearchParams();
      if (exportScope === 'current' && selectedPlatformId) {
        qs.set('platform_id', selectedPlatformId);
      }
      qs.set('confirmed_only', 'true');
      qs.set('include_sha256', includeSha256 ? 'true' : 'false');
      qs.set('download', download ? 'true' : 'false');
      return `/api/platform/export-manifest?${qs.toString()}`;
    },
    [exportScope, selectedPlatformId, includeSha256]
  );

  const handleDownloadManifest = useCallback(async () => {
    setIsDownloadingManifest(true);
    setExportToast(null);
    try {
      const res = await api(buildManifestExportUrl(true));
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        setExportToast({
          kind: 'error',
          title: 'Manifest Download Failed',
          detail: err.detail || err.message || `HTTP ${res.status}`,
        });
        return;
      }
      const rawText = await res.text();
      let parsed: any = null;
      try {
        parsed = JSON.parse(rawText);
      } catch {}

      const cd = res.headers.get('Content-Disposition') || '';
      const fnMatch = cd.match(/filename="?([^";]+)"?/i);
      const filename = fnMatch?.[1]?.trim() || 'rehydrate_acquired_manifest.json';

      const blob = new Blob([rawText], { type: 'application/json;charset=utf-8' });
      const blobUrl = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);

      const projCnt = Number(parsed?.totalProjects ?? (exportScope === 'all' ? projects.length : 1));
      const fileCnt = Number(parsed?.totalFiles ?? exportableConfirmedCount);
      const lineCnt = Number(parsed?.totalLines ?? 0);
      setExportToast({
        kind: 'success',
        title: `Downloaded ${filename}`,
        detail: `${projCnt} project${projCnt === 1 ? '' : 's'} · ${fileCnt.toLocaleString()} confirmed file${fileCnt === 1 ? '' : 's'} · ${lineCnt.toLocaleString()} lines covered`,
      });
    } catch (err: any) {
      setExportToast({
        kind: 'error',
        title: 'Manifest Download Failed',
        detail: err?.message || String(err),
      });
    } finally {
      setIsDownloadingManifest(false);
    }
  }, [buildManifestExportUrl, exportScope, projects.length, exportableConfirmedCount]);

  const handleCopyManifestJson = useCallback(async () => {
    setIsCopyingManifest(true);
    setExportToast(null);
    try {
      const res = await api(buildManifestExportUrl(false));
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        setExportToast({
          kind: 'error',
          title: 'Copy Manifest Failed',
          detail: err.detail || err.message || `HTTP ${res.status}`,
        });
        return;
      }
      const parsed = await res.json();
      const prettyJson = JSON.stringify(parsed, null, 2);

      let copied = false;
      if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
        try {
          await navigator.clipboard.writeText(prettyJson);
          copied = true;
        } catch {}
      }
      if (!copied) {
        const ta = document.createElement('textarea');
        ta.value = prettyJson;
        ta.style.position = 'fixed';
        ta.style.left = '-9999px';
        ta.style.top = '0';
        document.body.appendChild(ta);
        ta.focus();
        ta.select();
        try {
          copied = document.execCommand('copy');
        } finally {
          document.body.removeChild(ta);
        }
      }

      if (!copied) {
        setExportToast({
          kind: 'error',
          title: 'Clipboard Unavailable',
          detail: 'Browser blocked clipboard access — use Download Acquired Manifest (.json) instead.',
        });
        return;
      }

      setJustCopiedManifest(true);
      window.setTimeout(() => setJustCopiedManifest(false), 2000);

      const projCnt = Number(parsed?.totalProjects ?? (exportScope === 'all' ? projects.length : 1));
      const fileCnt = Number(parsed?.totalFiles ?? exportableConfirmedCount);
      const lineCnt = Number(parsed?.totalLines ?? 0);
      setExportToast({
        kind: 'success',
        title: 'Manifest JSON Copied to Clipboard',
        detail: `${projCnt} project${projCnt === 1 ? '' : 's'} · ${fileCnt.toLocaleString()} confirmed file${fileCnt === 1 ? '' : 's'} · ${lineCnt.toLocaleString()} lines covered`,
      });
    } catch (err: any) {
      setExportToast({
        kind: 'error',
        title: 'Copy Manifest Failed',
        detail: err?.message || String(err),
      });
    } finally {
      setIsCopyingManifest(false);
    }
  }, [buildManifestExportUrl, exportScope, projects.length, exportableConfirmedCount]);

  const handleRefreshAll = useCallback(async () => {
    await fetchPlatformProjects();
    await fetchPlatformFilesAndDiff();
  }, [fetchPlatformProjects, fetchPlatformFilesAndDiff]);

  const handleForceRecapture = useCallback(
    async (file: PlatformProjectFileItem) => {
      const pathKey = file.normalized_path;
      setOverridingPaths((prev) => ({ ...prev, [pathKey]: true }));
      setFeedbackBanner(null);
      try {
        const targetProjectId = file.source_project_id || activeProjectId || undefined;
        const res = await api(
          `/api/platform/projects/${encodeURIComponent(selectedPlatformId)}/files/override-skip`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              normalized_path: file.normalized_path,
              project_id: targetProjectId,
              force_recapture: true,
            }),
          }
        );
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setFeedbackBanner({
            kind: 'error',
            message:
              data.detail ||
              data.message ||
              `Could not force recapture for ${file.normalized_path} (ensure a scan project containing this file exists).`,
          });
          return;
        }
        setFeedbackBanner({
          kind: 'success',
          message: `Force Recapture enabled for ${file.normalized_path} — unskipped for G3 capture.`,
        });
        await Promise.all([fetchPlatformProjects(), fetchPlatformFilesAndDiff()]);
        onMasterOverrideApplied?.();
      } catch (err: any) {
        setFeedbackBanner({
          kind: 'error',
          message: `Override request failed: ${err?.message || String(err)}`,
        });
      } finally {
        setOverridingPaths((prev) => {
          const next = { ...prev };
          delete next[pathKey];
          return next;
        });
      }
    },
    [selectedPlatformId, activeProjectId, fetchPlatformProjects, fetchPlatformFilesAndDiff, onMasterOverrideApplied]
  );

  const summary = selectedPlatform.latest_scan_summary || {
    scan_id: null,
    bundle_id: null,
    bundle_name: null,
    unchanged_skipped: 0,
    modified: 0,
    new: 0,
    estimated_lines_saved: 0,
  };

  return (
    <div className="platform-master-view" data-testid="platform-master-view">
      {/* 0. Platform Master Header Bar — "Export for Analyzer" Action Group */}
      <div className="pm-export-header-bar" data-testid="platform-export-analyzer-bar">
        <div className="pm-export-brand">
          <Database size={13} color="#2dd4bf" />
          <span className="pm-export-title">Export for Analyzer</span>
          <span
            className="pm-export-count-pill"
            data-testid="pm-export-confirmed-count"
            title={`Number of 100%-confirmed files included in ${exportScope === 'all' ? 'All 7 Platforms' : selectedPlatform.display_name} manifest export`}
          >
            <ShieldCheck size={10} />
            <span>{exportableConfirmedCount.toLocaleString()} confirmed</span>
          </span>
        </div>

        <div className="pm-export-controls">
          <div
            className="pm-export-scope-toggle"
            data-testid="pm-export-scope-toggle"
            role="group"
            aria-label="Manifest export scope"
          >
            <button
              type="button"
              className={`pm-scope-btn ${exportScope === 'current' ? 'active' : ''}`}
              data-testid="pm-export-scope-current"
              onClick={() => setExportScope('current')}
              title={`Export 100%-confirmed files for ${selectedPlatform.display_name} only`}
            >
              Current Platform
            </button>
            <button
              type="button"
              className={`pm-scope-btn ${exportScope === 'all' ? 'active' : ''}`}
              data-testid="pm-export-scope-all"
              onClick={() => setExportScope('all')}
              title="Export 100%-confirmed files across all 7 platform repositories"
            >
              All 7 Platforms
            </button>
          </div>

          <label
            className="pm-export-sha-checkbox"
            data-testid="pm-export-sha256-label"
            title="Include SHA-256 content hashes alongside verified lines, bytes, and chars"
          >
            <input
              type="checkbox"
              data-testid="pm-export-sha256-checkbox"
              checked={includeSha256}
              onChange={(e) => setIncludeSha256(e.target.checked)}
            />
            <span>Include SHA-256 checksums</span>
          </label>

          <div className="pm-export-btn-group">
            <button
              type="button"
              className="pm-export-btn primary"
              data-testid="pm-download-manifest-btn"
              disabled={isDownloadingManifest || isCopyingManifest}
              onClick={() => {
                void handleDownloadManifest();
              }}
              title="Download verified acquired manifest (.json) to exclude unchanged files in Analyzer"
            >
              {isDownloadingManifest ? <Loader2 size={11} className="spin" /> : <Download size={11} />}
              <span>Download Acquired Manifest (.json)</span>
            </button>

            <button
              type="button"
              className={`pm-export-btn secondary ${justCopiedManifest ? 'copied' : ''}`}
              data-testid="pm-copy-manifest-btn"
              disabled={isCopyingManifest || isDownloadingManifest}
              onClick={() => {
                void handleCopyManifestJson();
              }}
              title="Copy acquired manifest JSON directly to clipboard for remote/KVM transfer into Analyzer"
            >
              {isCopyingManifest ? (
                <Loader2 size={11} className="spin" />
              ) : justCopiedManifest ? (
                <Check size={11} />
              ) : (
                <Copy size={11} />
              )}
              <span>{justCopiedManifest ? 'Copied ✔' : 'Copy Manifest JSON'}</span>
            </button>
          </div>
        </div>
      </div>

      {/* Confirmation Toast for Export for Analyzer */}
      {exportToast && (
        <div
          className={`pm-export-toast ${exportToast.kind}`}
          data-testid="pm-export-toast"
          role="status"
          aria-live="polite"
        >
          {exportToast.kind === 'success' ? <CheckCircle2 size={14} /> : <AlertCircle size={14} />}
          <div className="pm-export-toast-body">
            <strong>{exportToast.title}</strong>
            <span>{exportToast.detail}</span>
          </div>
          <button
            type="button"
            className="pm-feedback-close"
            onClick={() => setExportToast(null)}
            aria-label="Dismiss export notification"
          >
            <X size={12} />
          </button>
        </div>
      )}

      {/* 1. Top Platform Selector Bar (7 Canonical Platform Repositories) */}
      <div className="pm-selector-bar" data-testid="platform-selector-bar" role="tablist" aria-label="Platform Repositories">
        <div className="pm-selector-scroll">
          {projects.map((proj) => {
            const isSelected = proj.platform_project_id === selectedPlatform.platform_project_id;
            const shortLabel =
              CANONICAL_PLATFORM_SHORT_LABELS[proj.platform_project_id] || proj.display_name;
            const scanLabel = formatRelativeScanBadge(proj.last_scan_at);
            const hasConfirmed = proj.confirmed_100pct_count > 0;
            return (
              <button
                key={proj.platform_project_id}
                type="button"
                role="tab"
                aria-selected={isSelected}
                className={`pm-repo-tab ${isSelected ? 'is-selected' : ''} ${hasConfirmed ? 'has-confirmed' : ''}`}
                data-testid={`platform-repo-tab-${proj.platform_project_id}`}
                onClick={() => {
                  setSelectedPlatformId(proj.platform_project_id);
                  setScopeToLatestScan(false);
                }}
                title={`${proj.display_name}\n${proj.confirmed_100pct_count}/${proj.total_master_files} confirmed master files · ${proj.total_lines.toLocaleString()} lines · ${formatBytesCompact(proj.total_bytes)}${proj.last_scan_at ? `\nLast scan: ${new Date(proj.last_scan_at).toLocaleString()}` : '\nNo scans recorded yet'}`}
              >
                <div className="pm-repo-tab-top">
                  <span className="pm-repo-name">{shortLabel}</span>
                </div>
                <div className="pm-repo-tab-meta">
                  <span
                    className={`pm-repo-count-badge ${hasConfirmed ? 'confirmed' : ''}`}
                    data-testid={`platform-repo-confirmed-${proj.platform_project_id}`}
                  >
                    <ShieldCheck size={10} />
                    <span>{proj.confirmed_100pct_count.toLocaleString()}</span>
                  </span>
                  <span
                    className={`pm-repo-scan-badge ${proj.last_scan_at ? 'scanned' : ''}`}
                    data-testid={`platform-repo-lastscan-${proj.platform_project_id}`}
                  >
                    <Clock size={9} />
                    <span>{scanLabel}</span>
                  </span>
                </div>
              </button>
            );
          })}
        </div>

        <button
          type="button"
          className="pm-refresh-btn"
          data-testid="platform-master-refresh-btn"
          onClick={() => {
            void handleRefreshAll();
          }}
          disabled={isLoadingProjects || isLoadingFiles}
          title="Refresh Platform Master Registry stats & file table"
        >
          <RefreshCw size={12} className={isLoadingProjects || isLoadingFiles ? 'spin' : ''} />
        </button>
      </div>

      {/* 2. Summary KPI Strip */}
      <div className="pm-kpi-strip" data-testid="platform-kpi-strip">
        <button
          type="button"
          className={`pm-kpi-card kpi-confirmed ${statusFilter === 'confirmed' ? 'is-active' : ''}`}
          data-testid="pm-kpi-confirmed"
          onClick={() => setStatusFilter((s) => (s === 'confirmed' ? 'all' : 'confirmed'))}
          title="Click to filter to 100% Confirmed Master Files"
        >
          <div className="pm-kpi-label">
            <ShieldCheck size={12} />
            <span>100% Confirmed Master Files</span>
          </div>
          <div className="pm-kpi-value">
            {selectedPlatform.confirmed_100pct_count.toLocaleString()}
            {selectedPlatform.total_master_files > selectedPlatform.confirmed_100pct_count && (
              <span className="pm-kpi-sub">/{selectedPlatform.total_master_files.toLocaleString()}</span>
            )}
          </div>
          <div className="pm-kpi-foot">
            {selectedPlatform.total_lines.toLocaleString()} L · {formatBytesCompact(selectedPlatform.total_bytes)}
          </div>
        </button>

        <button
          type="button"
          className={`pm-kpi-card kpi-autoskipped ${statusFilter === 'auto_skipped' ? 'is-active' : ''}`}
          data-testid="pm-kpi-autoskipped"
          onClick={() => setStatusFilter((s) => (s === 'auto_skipped' ? 'all' : 'auto_skipped'))}
          title="Unchanged files automatically skipped during G3 and hydrated from master repo"
        >
          <div className="pm-kpi-label">
            <CheckCircle2 size={12} />
            <span>Auto-Skipped (Unchanged)</span>
          </div>
          <div className="pm-kpi-value">{(summary.unchanged_skipped || 0).toLocaleString()}</div>
          <div className="pm-kpi-foot">MASTER ✔ reused</div>
        </button>

        <button
          type="button"
          className={`pm-kpi-card kpi-modified ${statusFilter === 'modified' ? 'is-active' : ''}`}
          data-testid="pm-kpi-modified"
          onClick={() => setStatusFilter((s) => (s === 'modified' ? 'all' : 'modified'))}
          title="Files whose lines/bytes/chars changed since last master confirmation"
        >
          <div className="pm-kpi-label">
            <FileDiff size={12} />
            <span>Modified (Needs Capture)</span>
          </div>
          <div className="pm-kpi-value">{(summary.modified || 0).toLocaleString()}</div>
          <div className="pm-kpi-foot">Attribute delta detected</div>
        </button>

        <button
          type="button"
          className={`pm-kpi-card kpi-new ${statusFilter === 'new' ? 'is-active' : ''}`}
          data-testid="pm-kpi-new"
          onClick={() => setStatusFilter((s) => (s === 'new' ? 'all' : 'new'))}
          title="Files not yet stored in Platform Master Registry"
        >
          <div className="pm-kpi-label">
            <FilePlus2 size={12} />
            <span>New Files</span>
          </div>
          <div className="pm-kpi-value">{(summary.new || 0).toLocaleString()}</div>
          <div className="pm-kpi-foot">Queued for capture</div>
        </button>

        <div className="pm-kpi-card kpi-saved" data-testid="pm-kpi-lines-saved">
          <div className="pm-kpi-label">
            <Sparkles size={12} />
            <span>Lines Saved</span>
          </div>
          <div className="pm-kpi-value">{(summary.estimated_lines_saved || 0).toLocaleString()}</div>
          <div className="pm-kpi-foot">
            {summary.bundle_name ? `Scan: ${summary.bundle_name}` : 'Latest scan savings'}
          </div>
        </div>
      </div>

      {/* Transient feedback banner for Force Recapture / Override actions */}
      {feedbackBanner && (
        <div
          className={`pm-feedback-banner ${feedbackBanner.kind}`}
          data-testid="platform-master-feedback"
        >
          {feedbackBanner.kind === 'success' ? <CheckCircle2 size={12} /> : <AlertCircle size={12} />}
          <span>{feedbackBanner.message}</span>
          <button
            type="button"
            className="pm-feedback-close"
            onClick={() => setFeedbackBanner(null)}
            aria-label="Dismiss message"
          >
            <X size={11} />
          </button>
        </div>
      )}

      {/* 3. Filter & Search Toolbar */}
      <div className="pm-table-toolbar">
        <div className="pm-search-wrap">
          <Search size={12} className="pm-search-icon" />
          <input
            type="text"
            className="pm-search-input"
            data-testid="platform-files-search-input"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder={`Search ${selectedPlatform.display_name} files by path, dir, or .ext...`}
            aria-label="Search platform master files"
          />
          {searchQuery && (
            <button
              type="button"
              className="pm-search-clear"
              onClick={() => setSearchQuery('')}
              aria-label="Clear search"
            >
              <X size={11} />
            </button>
          )}
        </div>

        <div className="pm-status-pills" role="group" aria-label="Filter files by status">
          <Filter size={11} color="#64748b" style={{ marginRight: 2, flexShrink: 0 }} />
          {STATUS_FILTER_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              className={`pm-filter-pill ${statusFilter === opt.id ? 'active' : ''}`}
              data-testid={`platform-status-filter-${opt.id}`}
              onClick={() => setStatusFilter(opt.id)}
            >
              {opt.label}
            </button>
          ))}
        </div>

        {activeScanId && (
          <label
            className="pm-scan-scope-toggle"
            title={`Show only files present in latest scan (${activeScanId})`}
          >
            <input
              type="checkbox"
              checked={scopeToLatestScan}
              onChange={(e) => setScopeToLatestScan(e.target.checked)}
            />
            <span>Latest scan only</span>
          </label>
        )}

        <span className="pm-result-count" data-testid="platform-files-count">
          {files.length.toLocaleString()} file{files.length === 1 ? '' : 's'}
        </span>
      </div>

      {/* 4. Searchable / Filterable Cumulative Master File Table */}
      <div className="pm-table-wrap" data-testid="platform-files-table-wrap">
        {isLoadingFiles && files.length === 0 ? (
          <div className="pm-empty-state">
            <Loader2 size={18} className="spin" color="#34d399" />
            <span>Loading {selectedPlatform.display_name} master registry…</span>
          </div>
        ) : files.length === 0 ? (
          <div className="pm-empty-state" data-testid="platform-files-empty">
            <Database size={20} color="#475569" />
            <div>
              <strong>No files match this view</strong>
              <p>
                {debouncedSearch || statusFilter !== 'all'
                  ? 'Try clearing your search or selecting "All Files".'
                  : `Capture & verify a bundle for ${selectedPlatform.display_name} to populate its permanent 100%-confirmed master store.`}
              </p>
            </div>
          </div>
        ) : (
          <table className="pm-files-table" data-testid="platform-files-table">
            <thead>
              <tr>
                <th className="col-path">Path</th>
                <th className="col-num">Lines</th>
                <th className="col-num">Bytes</th>
                <th className="col-num">Chars</th>
                <th className="col-status">Change Status</th>
                <th className="col-action">Action</th>
              </tr>
            </thead>
            <tbody>
              {files.map((file) => {
                const statusKind = resolveChangeStatusKind(file);
                const diffItem = scanDiffMap[file.normalized_path.toLowerCase()];
                const isModified = statusKind === 'modified';
                const displayLines =
                  file.verified_lines > 0 ? file.verified_lines : Number(file.scan_lines || 0);
                const displayBytes =
                  file.verified_bytes > 0 ? file.verified_bytes : Number(file.scan_bytes || 0);
                const displayChars =
                  file.verified_chars > 0 ? file.verified_chars : Number(file.scan_chars || 0);
                const isBusy = Boolean(overridingPaths[file.normalized_path]);
                const leafName = file.file_name || file.normalized_path.split('/').pop() || file.normalized_path;
                const dirDisplay =
                  file.dir_path && file.dir_path !== '.' ? `${file.dir_path}/` : '';

                return (
                  <tr
                    key={`${file.platform_project_id}:${file.normalized_path}`}
                    className={`pm-file-row status-${statusKind}`}
                    data-testid="platform-file-row"
                    data-normalized-path={file.normalized_path}
                    data-change-status={statusKind}
                  >
                    <td className="col-path" title={file.normalized_path}>
                      <div className="pm-path-cell">
                        <FileCode2 size={12} className="pm-file-icon" />
                        <div className="pm-path-text">
                          <span className="pm-path-dir">{dirDisplay}</span>
                          <span className="pm-path-name">{leafName}</span>
                        </div>
                        {file.ext && <span className="pm-ext-tag">{file.ext}</span>}
                      </div>
                    </td>

                    <td className="col-num">
                      <span>{displayLines.toLocaleString()}</span>
                      {isModified && diffItem && diffItem.lines_delta !== 0 && (
                        <span
                          className={`pm-delta-tag ${diffItem.lines_delta > 0 ? 'pos' : 'neg'}`}
                          title={`Master: ${diffItem.master_lines ?? 0} → Scan: ${diffItem.scan_lines}`}
                        >
                          {formatSignedDelta(diffItem.lines_delta, 'L')}
                        </span>
                      )}
                    </td>

                    <td className="col-num" title={`${displayBytes.toLocaleString()} bytes`}>
                      <span>{formatBytesCompact(displayBytes)}</span>
                      {isModified && diffItem && diffItem.bytes_delta !== 0 && (
                        <span
                          className={`pm-delta-tag ${diffItem.bytes_delta > 0 ? 'pos' : 'neg'}`}
                          title={`Master: ${diffItem.master_bytes ?? 0} B → Scan: ${diffItem.scan_bytes} B`}
                        >
                          {formatSignedDelta(diffItem.bytes_delta, 'B')}
                        </span>
                      )}
                    </td>

                    <td className="col-num">
                      <span>{displayChars.toLocaleString()}</span>
                      {isModified && diffItem && diffItem.chars_delta !== 0 && (
                        <span
                          className={`pm-delta-tag ${diffItem.chars_delta > 0 ? 'pos' : 'neg'}`}
                          title={`Master: ${diffItem.master_chars ?? 0} → Scan: ${diffItem.scan_chars}`}
                        >
                          {formatSignedDelta(diffItem.chars_delta)}
                        </span>
                      )}
                    </td>

                    <td className="col-status">
                      {statusKind === 'master_skip' && (
                        <span
                          className="pm-status-badge master-skip"
                          data-testid="platform-status-badge"
                          title={
                            file.confirmed_at
                              ? `100% confirmed master reused (confirmed ${new Date(file.confirmed_at).toLocaleString()})`
                              : '100% confirmed master reused — auto-skipped during capture'
                          }
                        >
                          MASTER ✔ SKIP
                        </span>
                      )}
                      {statusKind === 'modified' && (
                        <span
                          className="pm-status-badge modified"
                          data-testid="platform-status-badge"
                          title="Attributes differ from stored master copy — scheduled for capture"
                        >
                          MODIFIED
                        </span>
                      )}
                      {statusKind === 'new' && (
                        <span
                          className="pm-status-badge new-file"
                          data-testid="platform-status-badge"
                          title="New file not yet promoted to Platform Master"
                        >
                          NEW
                        </span>
                      )}
                      {statusKind === 'confirmed' && (
                        <span
                          className="pm-status-badge confirmed"
                          data-testid="platform-status-badge"
                          title={
                            file.confirmed_at
                              ? `100% confirmed master (confirmed ${new Date(file.confirmed_at).toLocaleString()})`
                              : '100% confirmed master'
                          }
                        >
                          CONFIRMED ✔
                        </span>
                      )}
                      {statusKind === 'unconfirmed' && (
                        <span
                          className="pm-status-badge unconfirmed"
                          data-testid="platform-status-badge"
                          title="Master entry is unconfirmed or missing on-disk copy — requires capture"
                        >
                          UNCONFIRMED
                        </span>
                      )}
                    </td>

                    <td className="col-action">
                      <button
                        type="button"
                        className={`pm-force-recapture-btn ${statusKind === 'master_skip' ? 'prominent' : ''}`}
                        data-testid="platform-force-recapture-btn"
                        disabled={isBusy}
                        onClick={() => {
                          void handleForceRecapture(file);
                        }}
                        title={`Force G3 to recapture ${file.normalized_path} (calls override-skip with force_recapture=true)`}
                      >
                        {isBusy ? <Loader2 size={10} className="spin" /> : <RotateCcw size={10} />}
                        <span>Force Recapture</span>
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
};
