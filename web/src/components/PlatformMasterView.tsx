import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  ArrowDownRight,
  ArrowUpLeft,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Copy,
  Cpu,
  Database,
  Download,
  FileCode2,
  FileDiff,
  FileJson,
  FilePlus2,
  Filter,
  FlaskConical,
  GitBranch,
  Globe,
  Layers,
  Link2,
  Loader2,
  Package,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Server,
  ShieldCheck,
  Sparkles,
  Trash2,
  Wand2,
  X,
} from 'lucide-react';
import type {
  PlatformHierarchyResponse,
  PlatformHierarchyTreeNode,
  PlatformProjectDashboardItem,
  PlatformProjectFileItem,
  PlatformProjectLinkItem,
  PlatformRelationType,
  PlatformRepoKind,
  PlatformScanDiffFileItem,
  PlatformScanDiffResponse,
} from '../types';
import { api, apiJson } from '../utils/apiClient';
import { formatBytesCompact } from '../utils/formatters';

export type PlatformFileStatusFilter = 'all' | 'confirmed' | 'auto_skipped' | 'modified' | 'new';
export type HierarchyTreeFilter = 'all' | 'captured' | 'awaiting_source';

export interface PlatformMasterViewProps {
  activeProjectId?: string | null;
  activeBundleName?: string | null;
  refreshSignal?: number;
  onMasterOverrideApplied?: () => void;
}

const CANONICAL_PLATFORM_SHORT_LABELS: Record<string, string> = {
  dixui: 'DIXUI',
  'common-ui': 'Common UI',
  'astro-ui': 'Astro UI',
  'insurance-app': 'Insurance App',
  'insurance-provider-adapter': 'Insurance Provider Adapter',
  'mock-ipa': 'Mock IPA',
  'life-product-config': 'Life Product Config',
  'entity-upgrader': 'Entity Upgrader',
};

const RELATION_BADGE_META: Record<
  PlatformRelationType,
  { short: string; label: string; cls: string }
> = {
  root: { short: 'ROOT', label: 'Frontend Root', cls: 'rel-root' },
  api_call: { short: 'API', label: 'API Call', cls: 'rel-api' },
  package_dep: { short: 'PKG', label: 'package.json Dep', cls: 'rel-pkg' },
  mock_adapter: { short: 'MOCK', label: 'Mock Adapter', cls: 'rel-mock' },
  shared_lib: { short: 'LIB', label: 'Shared / Tool', cls: 'rel-lib' },
  manual: { short: 'LINK', label: 'Linked Child', cls: 'rel-manual' },
};

const FALLBACK_PLATFORMS: PlatformProjectDashboardItem[] = [
  { id: 'dixui', parent: null, kind: 'frontend_root', rel: 'root', pkg: 'dix-ui', env: '' },
  { id: 'common-ui', parent: 'dixui', kind: 'ui_library', rel: 'package_dep', pkg: 'commonui', env: '' },
  { id: 'astro-ui', parent: 'common-ui', kind: 'ui_library', rel: 'package_dep', pkg: 'astro-ui', env: '' },
  {
    id: 'insurance-app',
    parent: 'dixui',
    kind: 'microservice',
    rel: 'api_call',
    pkg: 'cmfg.dlx.insurance-app-service',
    env: 'REACT_APP_INSURANCE_APP_API_BASE_URL',
  },
  {
    id: 'insurance-provider-adapter',
    parent: 'insurance-app',
    kind: 'microservice',
    rel: 'api_call',
    pkg: 'insurance-provider-adapter',
    env: 'INSURANCE_PROVIDER_ADAPTER_API_BASE_URL',
  },
  {
    id: 'mock-ipa',
    parent: 'insurance-provider-adapter',
    kind: 'mock_adapter',
    rel: 'mock_adapter',
    pkg: 'MockInsuranceProviderAdapter',
    env: '',
  },
  { id: 'life-product-config', parent: 'insurance-app', kind: 'generator', rel: 'shared_lib', pkg: 'life-product-config', env: '' },
  { id: 'entity-upgrader', parent: 'insurance-app', kind: 'tool', rel: 'shared_lib', pkg: 'entity-upgrader', env: '' },
].map((spec, idx) => ({
  platform_project_id: spec.id,
  slug: spec.id,
  display_name: CANONICAL_PLATFORM_SHORT_LABELS[spec.id] || spec.id,
  path_aliases: [],
  parent_project_id: spec.parent,
  repo_kind: spec.kind as PlatformRepoKind,
  relation_type: spec.rel as PlatformRelationType,
  package_name: spec.pkg,
  api_env_var: spec.env,
  source_status: 'awaiting_source',
  sort_order: idx * 10,
  is_canonical: true,
  outgoing_links: [],
  incoming_links: [],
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

function buildFallbackTree(flat: PlatformProjectDashboardItem[]): PlatformHierarchyTreeNode[] {
  const byId = new Map<string, PlatformHierarchyTreeNode>();
  for (const p of flat) {
    byId.set(p.platform_project_id, {
      ...p,
      depth: 0,
      ancestor_ids: [],
      child_count: 0,
      descendant_count: 0,
      subtree_master_files: p.total_master_files,
      subtree_confirmed_count: p.confirmed_100pct_count,
      subtree_total_lines: p.total_lines,
      subtree_total_bytes: p.total_bytes,
      awaiting_source_descendants: 0,
      children: [],
    });
  }
  const roots: PlatformHierarchyTreeNode[] = [];
  for (const node of byId.values()) {
    const pid = node.parent_project_id;
    if (pid && byId.has(pid) && pid !== node.platform_project_id) {
      byId.get(pid)!.children.push(node);
    } else {
      roots.push(node);
    }
  }
  const assignDepth = (n: PlatformHierarchyTreeNode, depth: number, anc: string[]) => {
    n.depth = depth;
    n.ancestor_ids = anc;
    n.child_count = n.children.length;
    let desc = 0;
    for (const c of n.children) {
      assignDepth(c, depth + 1, [...anc, n.platform_project_id]);
      desc += 1 + c.descendant_count;
      n.subtree_confirmed_count += c.subtree_confirmed_count;
      n.subtree_master_files += c.subtree_master_files;
      n.subtree_total_lines += c.subtree_total_lines;
      n.subtree_total_bytes += c.subtree_total_bytes;
    }
    n.descendant_count = desc;
  };
  roots.forEach((r) => assignDepth(r, 0, []));
  return roots;
}

function collectDescendantIds(node: PlatformHierarchyTreeNode | undefined): Set<string> {
  const out = new Set<string>();
  if (!node) return out;
  const walk = (cur: PlatformHierarchyTreeNode) => {
    for (const ch of cur.children || []) {
      out.add(ch.platform_project_id);
      walk(ch);
    }
  };
  walk(node);
  return out;
}

function RepoKindIcon({ kind, size = 12 }: { kind?: PlatformRepoKind; size?: number }) {
  switch (kind) {
    case 'frontend_root':
      return <Globe size={size} className="pm-kind-icon kind-root" />;
    case 'ui_library':
      return <Layers size={size} className="pm-kind-icon kind-ui" />;
    case 'internal_package':
      return <Package size={size} className="pm-kind-icon kind-pkg" />;
    case 'mock_adapter':
      return <FlaskConical size={size} className="pm-kind-icon kind-mock" />;
    case 'generator':
    case 'tool':
      return <Cpu size={size} className="pm-kind-icon kind-tool" />;
    default:
      return <Server size={size} className="pm-kind-icon kind-svc" />;
  }
}

export const PlatformMasterView: React.FC<PlatformMasterViewProps> = ({
  activeProjectId,
  activeBundleName,
  refreshSignal = 0,
  onMasterOverrideApplied,
}) => {
  const [projects, setProjects] = useState<PlatformProjectDashboardItem[]>(FALLBACK_PLATFORMS);
  const [treeRoots, setTreeRoots] = useState<PlatformHierarchyTreeNode[]>(() =>
    buildFallbackTree(FALLBACK_PLATFORMS)
  );
  const [allLinks, setAllLinks] = useState<PlatformProjectLinkItem[]>([]);
  const [selectedPlatformId, setSelectedPlatformId] = useState<string>('dixui');
  const [hasInitializedSelection, setHasInitializedSelection] = useState(false);

  // Tree collapse & filter state (expand DIXUI + Insurance App + IPA by default)
  const [collapsedNodes, setCollapsedNodes] = useState<Record<string, boolean>>({});
  const [treeFilter, setTreeFilter] = useState<HierarchyTreeFilter>('all');

  const [statusFilter, setStatusFilter] = useState<PlatformFileStatusFilter>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [scopeToLatestScan, setScopeToLatestScan] = useState(false);

  const [files, setFiles] = useState<PlatformProjectFileItem[]>([]);
  const [scanDiffMap, setScanDiffMap] = useState<Record<string, PlatformScanDiffFileItem>>({});
  const [isLoadingProjects, setIsLoadingProjects] = useState(false);
  const [isLoadingFiles, setIsLoadingFiles] = useState(false);
  const [isDiscovering, setIsDiscovering] = useState(false);
  const [isSyncingRegistry, setIsSyncingRegistry] = useState(false);
  const [isUpdatingHierarchy, setIsUpdatingHierarchy] = useState(false);
  const [overridingPaths, setOverridingPaths] = useState<Record<string, boolean>>({});
  const [feedbackBanner, setFeedbackBanner] = useState<{ kind: 'success' | 'error'; message: string } | null>(null);

  // Add Child / Import package.json modal state
  const [showAddChildModal, setShowAddChildModal] = useState(false);
  const [addModalTab, setAddModalTab] = useState<'manual' | 'package_json'>('manual');
  const [newChildName, setNewChildName] = useState('');
  const [newChildParent, setNewChildParent] = useState('dixui');
  const [newChildRelation, setNewChildRelation] = useState<PlatformRelationType>('api_call');
  const [newChildKind, setNewChildKind] = useState<PlatformRepoKind>('microservice');
  const [newChildPkgName, setNewChildPkgName] = useState('');
  const [newChildEnvVar, setNewChildEnvVar] = useState('');
  const [newChildAliases, setNewChildAliases] = useState('');
  const [pastedPackageJson, setPastedPackageJson] = useState('');
  const [isSavingChild, setIsSavingChild] = useState(false);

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

  useEffect(() => {
    const h = window.setTimeout(() => setDebouncedSearch(searchQuery.trim()), 140);
    return () => window.clearTimeout(h);
  }, [searchQuery]);

  const applyHierarchyPayload = useCallback(
    (payload: Partial<PlatformHierarchyResponse> & { projects?: PlatformProjectDashboardItem[]; tree?: PlatformHierarchyTreeNode[] }) => {
      const nextProjects =
        Array.isArray(payload.projects) && payload.projects.length > 0 ? payload.projects : null;
      const nextRoots =
        Array.isArray(payload.roots) && payload.roots.length > 0
          ? payload.roots
          : Array.isArray(payload.tree) && payload.tree.length > 0
          ? payload.tree
          : nextProjects
          ? buildFallbackTree(nextProjects)
          : null;

      if (nextProjects) setProjects(nextProjects);
      if (nextRoots) setTreeRoots(nextRoots);
      if (Array.isArray(payload.links)) setAllLinks(payload.links);
    },
    []
  );

  const fetchPlatformProjects = useCallback(async () => {
    setIsLoadingProjects(true);
    try {
      const data = await apiJson<
        Partial<PlatformHierarchyResponse> & {
          status: string;
          projects?: PlatformProjectDashboardItem[];
          tree?: PlatformHierarchyTreeNode[];
        }
      >('/api/platform/projects');
      if (data?.projects && Array.isArray(data.projects) && data.projects.length > 0) {
        applyHierarchyPayload(data);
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
          const dixuiNode = data.projects.find((p) => p.platform_project_id === 'dixui');
          const firstPopulated =
            matchedFromBundle ||
            dixuiNode ||
            data.projects.find((p) => p.total_master_files > 0 || p.last_scan_at) ||
            data.projects[0];
          if (firstPopulated) {
            setSelectedPlatformId(firstPopulated.platform_project_id);
          }
        }
      }
    } finally {
      setIsLoadingProjects(false);
    }
  }, [activeBundleName, hasInitializedSelection, applyHierarchyPayload]);

  const treeNodeById = useMemo(() => {
    const map = new Map<string, PlatformHierarchyTreeNode>();
    const walk = (nodes: PlatformHierarchyTreeNode[]) => {
      for (const n of nodes) {
        map.set(n.platform_project_id, n);
        if (n.children?.length) walk(n.children);
      }
    };
    walk(treeRoots);
    return map;
  }, [treeRoots]);

  const projectById = useMemo(() => {
    const map = new Map<string, PlatformProjectDashboardItem>();
    for (const p of projects) {
      map.set(p.platform_project_id, p);
    }
    return map;
  }, [projects]);

  const selectedPlatform = useMemo(
    () =>
      projects.find((p) => p.platform_project_id === selectedPlatformId) ||
      projects[0] ||
      FALLBACK_PLATFORMS[0],
    [projects, selectedPlatformId]
  );

  const selectedTreeNode = treeNodeById.get(selectedPlatform.platform_project_id);
  const selectedDescendantIds = useMemo(
    () => collectDescendantIds(selectedTreeNode),
    [selectedTreeNode]
  );

  const validParentChoices = useMemo(() => {
    return projects.filter(
      (p) =>
        p.platform_project_id !== selectedPlatform.platform_project_id &&
        !selectedDescendantIds.has(p.platform_project_id)
    );
  }, [projects, selectedPlatform.platform_project_id, selectedDescendantIds]);

  const selectedBreadcrumbs = useMemo(() => {
    const ids = [...(selectedTreeNode?.ancestor_ids || []), selectedPlatform.platform_project_id];
    return ids
      .map((id) => projectById.get(id))
      .filter((x): x is PlatformProjectDashboardItem => Boolean(x));
  }, [selectedTreeNode, selectedPlatform.platform_project_id, projectById]);

  const selectedOutgoingLinks = useMemo(() => {
    const pid = selectedPlatform.platform_project_id;
    const raw = (selectedPlatform.outgoing_links && selectedPlatform.outgoing_links.length > 0)
      ? selectedPlatform.outgoing_links
      : allLinks.filter((l) => l.source_project_id === pid);
    const byKey = new Map<string, PlatformProjectLinkItem>();
    for (const lnk of raw) {
      const k = `${lnk.target_project_id}::${lnk.link_type}`;
      const prev = byKey.get(k);
      if (!prev) {
        byKey.set(k, { ...lnk });
      } else {
        const refs = new Set(
          [prev.reference_name, lnk.reference_name]
            .flatMap((v) => String(v || '').split(','))
            .map((s) => s.trim())
            .filter(Boolean)
        );
        byKey.set(k, {
          ...prev,
          reference_name: Array.from(refs).join(', '),
          source_file_path: prev.source_file_path || lnk.source_file_path,
        });
      }
    }
    return Array.from(byKey.values());
  }, [selectedPlatform, allLinks]);

  const selectedIncomingLinks = useMemo(() => {
    const pid = selectedPlatform.platform_project_id;
    const raw = (selectedPlatform.incoming_links && selectedPlatform.incoming_links.length > 0)
      ? selectedPlatform.incoming_links
      : allLinks.filter((l) => l.target_project_id === pid);
    const byKey = new Map<string, PlatformProjectLinkItem>();
    for (const lnk of raw) {
      const k = `${lnk.source_project_id}::${lnk.link_type}`;
      const prev = byKey.get(k);
      if (!prev) {
        byKey.set(k, { ...lnk });
      } else {
        const refs = new Set(
          [prev.reference_name, lnk.reference_name]
            .flatMap((v) => String(v || '').split(','))
            .map((s) => s.trim())
            .filter(Boolean)
        );
        byKey.set(k, {
          ...prev,
          reference_name: Array.from(refs).join(', '),
          source_file_path: prev.source_file_path || lnk.source_file_path,
        });
      }
    }
    return Array.from(byKey.values());
  }, [selectedPlatform, allLinks]);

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

  useEffect(() => {
    if (!feedbackBanner) return;
    const h = window.setTimeout(() => setFeedbackBanner(null), 5500);
    return () => window.clearTimeout(h);
  }, [feedbackBanner]);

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

  const handleSyncRegistry = useCallback(async () => {
    setIsSyncingRegistry(true);
    setFeedbackBanner(null);
    try {
      const res = await api('/api/platform/registry/sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ run_ast_validation: true, run_hierarchy_discovery: true }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setFeedbackBanner({
          kind: 'error',
          message: data.detail || `Registry sync failed (HTTP ${res.status}).`,
        });
        return;
      }
      if (data.hierarchy) {
        applyHierarchyPayload(data.hierarchy);
      } else {
        await fetchPlatformProjects();
      }
      await fetchPlatformFilesAndDiff();
      const bCount = Number(data.bundles_synced || 0);
      const mapCount = Number(data.total_map_files_ingested || 0);
      const confTotal = Number(data.manifest_summary?.totalFiles || 0);
      setFeedbackBanner({
        kind: 'success',
        message: `Synced ${bCount} bundle map${bCount === 1 ? '' : 's'} (${mapCount.toLocaleString()} mapped files) — ${confTotal.toLocaleString()} confirmed files ready for Analyzer manifest export.`,
      });
    } finally {
      setIsSyncingRegistry(false);
    }
  }, [applyHierarchyPayload, fetchPlatformProjects, fetchPlatformFilesAndDiff]);

  const handleDiscoverDependencies = useCallback(async () => {
    setIsDiscovering(true);
    setFeedbackBanner(null);
    try {
      const res = await api('/api/platform/hierarchy/discover', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setFeedbackBanner({
          kind: 'error',
          message: data.detail || `Dependency discovery failed (HTTP ${res.status}).`,
        });
        return;
      }
      if (data.hierarchy) {
        applyHierarchyPayload(data.hierarchy);
      } else {
        await fetchPlatformProjects();
      }
      const createdCnt = Number(data.created_count || 0);
      const linksCnt = Number(data.links_upserted_count || 0);
      const pkgCnt = Array.isArray(data.scanned_package_jsons) ? data.scanned_package_jsons.length : 0;
      const apiCnt = Array.isArray(data.scanned_api_files) ? data.scanned_api_files.length : 0;
      setFeedbackBanner({
        kind: 'success',
        message: `Scanned ${pkgCnt} package.json + ${apiCnt} API files → ${createdCnt} new child branch${createdCnt === 1 ? '' : 'es'} added, ${linksCnt} dependency link${linksCnt === 1 ? '' : 's'} synced.`,
      });
    } catch (err: any) {
      setFeedbackBanner({
        kind: 'error',
        message: `Discovery error: ${err?.message || String(err)}`,
      });
    } finally {
      setIsDiscovering(false);
    }
  }, [applyHierarchyPayload, fetchPlatformProjects]);

  const handleReparentSelected = useCallback(
    async (newParentId: string) => {
      setIsUpdatingHierarchy(true);
      setFeedbackBanner(null);
      try {
        const res = await api(
          `/api/platform/projects/${encodeURIComponent(selectedPlatform.platform_project_id)}/hierarchy`,
          {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              update_parent: true,
              parent_project_id: newParentId || null,
            }),
          }
        );
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setFeedbackBanner({
            kind: 'error',
            message: data.detail || `Could not reparent ${selectedPlatform.display_name}.`,
          });
          return;
        }
        if (data.hierarchy) applyHierarchyPayload(data.hierarchy);
        setFeedbackBanner({
          kind: 'success',
          message: newParentId
            ? `Moved "${selectedPlatform.display_name}" under "${projectById.get(newParentId)?.display_name || newParentId}".`
            : `Promoted "${selectedPlatform.display_name}" to top-level root.`,
        });
      } finally {
        setIsUpdatingHierarchy(false);
      }
    },
    [selectedPlatform, projectById, applyHierarchyPayload]
  );

  const handleChangeRelationType = useCallback(
    async (nextRel: PlatformRelationType) => {
      setIsUpdatingHierarchy(true);
      try {
        const res = await api(
          `/api/platform/projects/${encodeURIComponent(selectedPlatform.platform_project_id)}/hierarchy`,
          {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ relation_type: nextRel }),
          }
        );
        const data = await res.json().catch(() => ({}));
        if (res.ok && data.hierarchy) {
          applyHierarchyPayload(data.hierarchy);
        }
      } finally {
        setIsUpdatingHierarchy(false);
      }
    },
    [selectedPlatform.platform_project_id, applyHierarchyPayload]
  );

  const handleDeleteCustomNode = useCallback(async () => {
    if (selectedPlatform.is_canonical) return;
    setIsUpdatingHierarchy(true);
    setFeedbackBanner(null);
    try {
      const res = await api(
        `/api/platform/projects/${encodeURIComponent(selectedPlatform.platform_project_id)}`,
        { method: 'DELETE' }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setFeedbackBanner({
          kind: 'error',
          message: data.detail || `Cannot remove "${selectedPlatform.display_name}".`,
        });
        return;
      }
      if (data.hierarchy) applyHierarchyPayload(data.hierarchy);
      setSelectedPlatformId(selectedPlatform.parent_project_id || 'dixui');
      setFeedbackBanner({
        kind: 'success',
        message: `Removed "${selectedPlatform.display_name}" from hierarchy.`,
      });
    } finally {
      setIsUpdatingHierarchy(false);
    }
  }, [selectedPlatform, applyHierarchyPayload]);

  const openAddChildModal = useCallback(
    (tab: 'manual' | 'package_json' = 'manual') => {
      setAddModalTab(tab);
      setNewChildParent(selectedPlatform.platform_project_id || 'dixui');
      setNewChildName('');
      setNewChildPkgName('');
      setNewChildEnvVar('');
      setNewChildAliases('');
      setNewChildRelation(tab === 'package_json' ? 'package_dep' : 'api_call');
      setNewChildKind(tab === 'package_json' ? 'internal_package' : 'microservice');
      setPastedPackageJson('');
      setShowAddChildModal(true);
    },
    [selectedPlatform.platform_project_id]
  );

  const handleSubmitAddChild = useCallback(
    async (e: React.FormEvent) => {
      e.preventDefault();
      setIsSavingChild(true);
      setFeedbackBanner(null);
      try {
        if (addModalTab === 'package_json') {
          if (!pastedPackageJson.trim()) {
            setFeedbackBanner({ kind: 'error', message: 'Paste a package.json payload first.' });
            return;
          }
          const res = await api('/api/platform/hierarchy/discover', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              source_project_id: newChildParent || 'dixui',
              package_json_text: pastedPackageJson,
              source_file_path: 'package.json',
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) {
            setFeedbackBanner({ kind: 'error', message: data.detail || 'Could not parse package.json.' });
            return;
          }
          if (data.hierarchy) applyHierarchyPayload(data.hierarchy);
          setShowAddChildModal(false);
          setFeedbackBanner({
            kind: 'success',
            message: `Parsed package.json under "${projectById.get(newChildParent)?.display_name || newChildParent}" → ${data.created_count || 0} child branch(es) added, ${data.links_upserted_count || 0} link(s) wired.`,
          });
        } else {
          if (!newChildName.trim()) {
            setFeedbackBanner({ kind: 'error', message: 'Display name is required.' });
            return;
          }
          const aliasesList = newChildAliases
            .split(',')
            .map((s) => s.trim())
            .filter(Boolean);
          const res = await api('/api/platform/projects', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              display_name: newChildName.trim(),
              parent_project_id: newChildParent || null,
              relation_type: newChildRelation,
              repo_kind: newChildKind,
              package_name: newChildPkgName.trim(),
              api_env_var: newChildEnvVar.trim(),
              path_aliases: aliasesList,
            }),
          });
          const data = await res.json().catch(() => ({}));
          if (!res.ok) {
            setFeedbackBanner({ kind: 'error', message: data.detail || 'Could not add child project.' });
            return;
          }
          if (data.hierarchy) applyHierarchyPayload(data.hierarchy);
          if (data.project?.platform_project_id) {
            setSelectedPlatformId(data.project.platform_project_id);
          }
          setShowAddChildModal(false);
          setFeedbackBanner({
            kind: 'success',
            message: `Added "${newChildName.trim()}" under "${projectById.get(newChildParent)?.display_name || 'Root'}" (awaiting source).`,
          });
        }
      } finally {
        setIsSavingChild(false);
      }
    },
    [
      addModalTab,
      pastedPackageJson,
      newChildParent,
      newChildName,
      newChildRelation,
      newChildKind,
      newChildPkgName,
      newChildEnvVar,
      newChildAliases,
      projectById,
      applyHierarchyPayload,
    ]
  );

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

  const capturedRepoCount = useMemo(
    () => projects.filter((p) => p.confirmed_100pct_count > 0).length,
    [projects]
  );
  const awaitingRepoCount = useMemo(
    () => projects.filter((p) => p.confirmed_100pct_count === 0).length,
    [projects]
  );

  const nodeMatchesTreeFilter = useCallback(
    (node: PlatformHierarchyTreeNode): boolean => {
      if (treeFilter === 'all') return true;
      const selfOk =
        treeFilter === 'captured'
          ? node.confirmed_100pct_count > 0
          : node.confirmed_100pct_count === 0;
      if (selfOk) return true;
      return (node.children || []).some((ch) => nodeMatchesTreeFilter(ch));
    },
    [treeFilter]
  );

  const toggleNodeCollapsed = useCallback((pid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setCollapsedNodes((prev) => ({ ...prev, [pid]: !prev[pid] }));
  }, []);

  const renderTreeNodes = (nodes: PlatformHierarchyTreeNode[]) => {
    return nodes
      .filter((n) => nodeMatchesTreeFilter(n))
      .map((node) => {
        const pid = node.platform_project_id;
        const isSelected = pid === selectedPlatform.platform_project_id;
        const hasChildren = (node.children || []).length > 0;
        const isCollapsed = Boolean(collapsedNodes[pid]);
        const relMeta =
          RELATION_BADGE_META[(node.relation_type || 'manual') as PlatformRelationType] ||
          RELATION_BADGE_META.manual;
        const isCaptured = node.confirmed_100pct_count > 0;
        const shortLabel = CANONICAL_PLATFORM_SHORT_LABELS[pid] || node.display_name;

        return (
          <div key={pid} className="pm-tree-branch" data-depth={node.depth}>
            <div
              role="treeitem"
              aria-selected={isSelected}
              aria-expanded={hasChildren ? !isCollapsed : undefined}
              tabIndex={0}
              className={`pm-tree-item ${isSelected ? 'is-selected' : ''} ${
                isCaptured ? 'is-captured' : 'is-awaiting'
              } ${node.depth === 0 ? 'is-root-node' : ''}`}
              style={{ paddingLeft: `${8 + node.depth * 14}px` }}
              data-testid={`platform-repo-tab-${pid}`}
              onClick={() => {
                setSelectedPlatformId(pid);
                setScopeToLatestScan(false);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  setSelectedPlatformId(pid);
                  setScopeToLatestScan(false);
                }
              }}
              title={`${node.display_name}${node.package_name ? `\nPackage: ${node.package_name}` : ''}${
                node.api_env_var ? `\nAPI Env: ${node.api_env_var}` : ''
              }\n${node.confirmed_100pct_count}/${node.total_master_files} confirmed · ${node.total_lines.toLocaleString()} L${
                node.descendant_count > 0
                  ? `\nSubtree: ${node.subtree_confirmed_count.toLocaleString()} confirmed across ${node.descendant_count + 1} repos`
                  : ''
              }`}
            >
              <button
                type="button"
                className={`pm-tree-chevron ${hasChildren ? 'has-kids' : 'leaf'}`}
                onClick={(e) => hasChildren && toggleNodeCollapsed(pid, e)}
                tabIndex={-1}
                aria-label={isCollapsed ? `Expand ${shortLabel}` : `Collapse ${shortLabel}`}
              >
                {hasChildren ? (
                  isCollapsed ? (
                    <ChevronRight size={11} />
                  ) : (
                    <ChevronDown size={11} />
                  )
                ) : (
                  <span className="pm-tree-dot" />
                )}
              </button>

              <RepoKindIcon kind={node.repo_kind} size={12} />

              <div className="pm-tree-label-wrap">
                <span className="pm-tree-name">{shortLabel}</span>
                <span className={`pm-rel-pill ${relMeta.cls}`}>{relMeta.short}</span>
              </div>

              <div className="pm-tree-right-badges">
                {isCaptured ? (
                  <span
                    className="pm-repo-count-badge confirmed"
                    data-testid={`platform-repo-confirmed-${pid}`}
                  >
                    <ShieldCheck size={9} />
                    <span>{node.confirmed_100pct_count.toLocaleString()}</span>
                  </span>
                ) : (
                  <span
                    className="pm-awaiting-badge"
                    data-testid={`platform-repo-confirmed-${pid}`}
                    title="Referenced in architecture — source not yet captured"
                  >
                    Awaiting
                  </span>
                )}
                {isCollapsed && node.descendant_count > 0 && (
                  <span className="pm-subtree-chip" title={`${node.descendant_count} nested child repos`}>
                    +{node.descendant_count}
                  </span>
                )}
              </div>
            </div>

            {hasChildren && !isCollapsed && (
              <div className="pm-tree-children" role="group">
                {renderTreeNodes(node.children)}
              </div>
            )}
          </div>
        );
      });
  };

  return (
    <div className="platform-master-view" data-testid="platform-master-view">
      {/* 0. Platform Master Header Bar — "Export for Analyzer" Action Group */}
      <div className="pm-export-header-bar" data-testid="platform-export-analyzer-bar">
        <div className="pm-export-brand">
          <Database size={13} color="#2dd4bf" />
          <span className="pm-export-title">Platform Master Registry</span>
          <span
            className="pm-export-count-pill"
            data-testid="pm-export-confirmed-count"
            title={`Number of 100%-confirmed files included in ${exportScope === 'all' ? `All ${projects.length} Platforms` : selectedPlatform.display_name} manifest export`}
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
              title={`Export 100%-confirmed files across all ${projects.length} platform repositories`}
            >
              All Platforms ({projects.length})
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
            <span>SHA-256</span>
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
              <span>Download Manifest (.json)</span>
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
              <span>{justCopiedManifest ? 'Copied ✔' : 'Copy JSON'}</span>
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

      {/* Main 2-Pane Hierarchical Platform Workbench */}
      <div className="pm-hierarchy-layout">
        {/* LEFT PANE: Hierarchical Platform Tree rooted at DIXUI */}
        <aside className="pm-hierarchy-sidebar" data-testid="platform-hierarchy-tree">
          <div className="pm-hierarchy-header">
            <div className="pm-hierarchy-title">
              <GitBranch size={12} color="#2dd4bf" />
              <span>Architecture Tree</span>
            </div>
            <div className="pm-hierarchy-actions">
              <button
                type="button"
                className="pm-tree-action-btn"
                data-testid="platform-sync-maps-btn"
                disabled={isSyncingRegistry || isDiscovering}
                onClick={() => {
                  void handleSyncRegistry();
                }}
                title="Sync all captured bundle _map.md files and 100%-verified AST-clean files into the Platform Master Registry & Analyzer manifest"
              >
                {isSyncingRegistry ? <Loader2 size={10} className="spin" /> : <Database size={10} />}
                <span>Sync</span>
              </button>
              <button
                type="button"
                className="pm-tree-action-btn discover"
                data-testid="platform-discover-btn"
                disabled={isDiscovering || isSyncingRegistry}
                onClick={() => {
                  void handleDiscoverDependencies();
                }}
                title="Auto-discover backend API microservices and internal package.json dependencies from captured repositories"
              >
                {isDiscovering ? <Loader2 size={10} className="spin" /> : <Wand2 size={10} />}
                <span>Discover</span>
              </button>
              <button
                type="button"
                className="pm-tree-action-btn"
                data-testid="platform-add-child-btn"
                onClick={() => openAddChildModal('manual')}
                title="Add a child microservice / internal package or import from package.json"
              >
                <Plus size={11} />
                <span>Child</span>
              </button>
              <button
                type="button"
                className="pm-refresh-btn compact"
                data-testid="platform-master-refresh-btn"
                onClick={() => {
                  void handleRefreshAll();
                }}
                disabled={isLoadingProjects || isLoadingFiles}
                title="Refresh Platform Master Registry hierarchy & files"
              >
                <RefreshCw size={11} className={isLoadingProjects || isLoadingFiles ? 'spin' : ''} />
              </button>
            </div>
          </div>

          <div className="pm-tree-filter-bar" role="group" aria-label="Filter hierarchy by source status">
            <button
              type="button"
              className={`pm-tree-filter-pill ${treeFilter === 'all' ? 'active' : ''}`}
              onClick={() => setTreeFilter('all')}
            >
              All ({projects.length})
            </button>
            <button
              type="button"
              className={`pm-tree-filter-pill ${treeFilter === 'captured' ? 'active' : ''}`}
              onClick={() => setTreeFilter('captured')}
            >
              Captured ({capturedRepoCount})
            </button>
            <button
              type="button"
              className={`pm-tree-filter-pill ${treeFilter === 'awaiting_source' ? 'active' : ''}`}
              onClick={() => setTreeFilter('awaiting_source')}
            >
              Awaiting ({awaitingRepoCount})
            </button>
          </div>

          <div className="pm-tree-scroll" role="tree" aria-label="Platform Hierarchy">
            {renderTreeNodes(treeRoots)}
          </div>
        </aside>

        {/* RIGHT PANE: Selected Node Architecture Details + Cumulative Master File Table */}
        <div className="pm-detail-pane">
          {/* Selected Node Architecture Bar (Breadcrumbs, Reparent, Metadata & Cross-Links) */}
          <div className="pm-node-arch-bar" data-testid="platform-node-arch-bar">
            <div className="pm-node-arch-top">
              <div className="pm-node-breadcrumbs" data-testid="platform-node-breadcrumbs">
                {selectedBreadcrumbs.map((crumb, idx) => {
                  const isLast = idx === selectedBreadcrumbs.length - 1;
                  const lbl = CANONICAL_PLATFORM_SHORT_LABELS[crumb.platform_project_id] || crumb.display_name;
                  return (
                    <React.Fragment key={crumb.platform_project_id}>
                      {idx > 0 && <ChevronRight size={11} className="pm-crumb-sep" />}
                      <button
                        type="button"
                        className={`pm-crumb-btn ${isLast ? 'is-current' : ''}`}
                        onClick={() => setSelectedPlatformId(crumb.platform_project_id)}
                      >
                        {isLast && <RepoKindIcon kind={crumb.repo_kind} size={12} />}
                        <span>{lbl}</span>
                      </button>
                    </React.Fragment>
                  );
                })}
                {selectedPlatform.package_name && (
                  <span className="pm-meta-chip pkg" title={`package.json name: ${selectedPlatform.package_name}`}>
                    <Package size={9} />
                    <span>{selectedPlatform.package_name}</span>
                  </span>
                )}
                {selectedPlatform.api_env_var && (
                  <span className="pm-meta-chip env" title={`API Base URL Env: ${selectedPlatform.api_env_var}`}>
                    <Link2 size={9} />
                    <span>{selectedPlatform.api_env_var}</span>
                  </span>
                )}
                <span
                  className="pm-repo-scan-badge scanned"
                  data-testid={`platform-repo-lastscan-${selectedPlatform.platform_project_id}`}
                >
                  <Clock size={9} />
                  <span>{formatRelativeScanBadge(selectedPlatform.last_scan_at)}</span>
                </span>
              </div>

              <div className="pm-node-hierarchy-controls">
                <label className="pm-inline-select-wrap" title="Move this project under a different parent branch">
                  <span>Parent:</span>
                  <select
                    className="pm-inline-select"
                    data-testid="platform-reparent-select"
                    value={selectedPlatform.parent_project_id || ''}
                    disabled={isUpdatingHierarchy || selectedPlatform.platform_project_id === 'dixui'}
                    onChange={(e) => {
                      void handleReparentSelected(e.target.value);
                    }}
                  >
                    <option value="">(Top-Level Root)</option>
                    {validParentChoices.map((p) => (
                      <option key={p.platform_project_id} value={p.platform_project_id}>
                        {CANONICAL_PLATFORM_SHORT_LABELS[p.platform_project_id] || p.display_name}
                      </option>
                    ))}
                  </select>
                </label>

                {selectedPlatform.platform_project_id !== 'dixui' && (
                  <label className="pm-inline-select-wrap" title="Relationship type to parent branch">
                    <span>Type:</span>
                    <select
                      className="pm-inline-select"
                      data-testid="platform-relation-select"
                      value={selectedPlatform.relation_type || 'manual'}
                      disabled={isUpdatingHierarchy}
                      onChange={(e) => {
                        void handleChangeRelationType(e.target.value as PlatformRelationType);
                      }}
                    >
                      <option value="api_call">API Call</option>
                      <option value="package_dep">package.json Dep</option>
                      <option value="mock_adapter">Mock Adapter</option>
                      <option value="shared_lib">Shared / Tool</option>
                      <option value="manual">Manual Link</option>
                    </select>
                  </label>
                )}

                <button
                  type="button"
                  className="pm-tree-action-btn"
                  onClick={() => openAddChildModal('package_json')}
                  title={`Paste ${selectedPlatform.display_name}'s package.json to auto-extract internal child dependencies`}
                >
                  <FileJson size={10} />
                  <span>Import pkg</span>
                </button>

                {!selectedPlatform.is_canonical && selectedPlatform.confirmed_100pct_count === 0 && (
                  <button
                    type="button"
                    className="pm-tree-action-btn danger"
                    disabled={isUpdatingHierarchy}
                    onClick={() => {
                      void handleDeleteCustomNode();
                    }}
                    title="Remove this custom placeholder node from the hierarchy"
                  >
                    <Trash2 size={10} />
                  </button>
                )}
              </div>
            </div>

            {/* Incoming Callers & Outgoing References Strip */}
            {(selectedIncomingLinks.length > 0 || selectedOutgoingLinks.length > 0) && (
              <div className="pm-node-links-strip" data-testid="platform-node-links">
                {selectedIncomingLinks.length > 0 && (
                  <div className="pm-link-group">
                    <span className="pm-link-group-label">
                      <ArrowUpLeft size={10} />
                      <span>Referenced by:</span>
                    </span>
                    {selectedIncomingLinks.map((lnk) => {
                      const src = projectById.get(lnk.source_project_id);
                      const rMeta = RELATION_BADGE_META[lnk.link_type] || RELATION_BADGE_META.manual;
                      return (
                        <button
                          key={lnk.link_id}
                          type="button"
                          className={`pm-link-chip incoming ${rMeta.cls}`}
                          onClick={() => setSelectedPlatformId(lnk.source_project_id)}
                          title={`${src?.display_name || lnk.source_project_id} → ${selectedPlatform.display_name}\nRef: ${lnk.reference_name || rMeta.label}${lnk.source_file_path ? `\nFile: ${lnk.source_file_path}` : ''}`}
                        >
                          <span className="pm-link-chip-tag">{rMeta.short}</span>
                          <span>{CANONICAL_PLATFORM_SHORT_LABELS[lnk.source_project_id] || src?.display_name || lnk.source_project_id}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {selectedOutgoingLinks.length > 0 && (
                  <div className="pm-link-group">
                    <span className="pm-link-group-label">
                      <ArrowDownRight size={10} />
                      <span>Connects to ({selectedOutgoingLinks.length}):</span>
                    </span>
                    {selectedOutgoingLinks.map((lnk) => {
                      const tgt = projectById.get(lnk.target_project_id);
                      const rMeta = RELATION_BADGE_META[lnk.link_type] || RELATION_BADGE_META.manual;
                      const tgtCaptured = (tgt?.confirmed_100pct_count || 0) > 0;
                      return (
                        <button
                          key={lnk.link_id}
                          type="button"
                          className={`pm-link-chip outgoing ${rMeta.cls} ${tgtCaptured ? 'captured' : 'awaiting'}`}
                          onClick={() => setSelectedPlatformId(lnk.target_project_id)}
                          title={`${selectedPlatform.display_name} → ${tgt?.display_name || lnk.target_project_id}\nRef: ${lnk.reference_name || rMeta.label}${lnk.source_file_path ? `\nFile: ${lnk.source_file_path}` : ''}\nStatus: ${tgtCaptured ? `${tgt?.confirmed_100pct_count} confirmed` : 'Awaiting source'}`}
                        >
                          <span className="pm-link-chip-tag">{rMeta.short}</span>
                          <span>{CANONICAL_PLATFORM_SHORT_LABELS[lnk.target_project_id] || tgt?.display_name || lnk.target_project_id}</span>
                          {!tgtCaptured && <span className="pm-link-chip-dot" title="Awaiting source" />}
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            )}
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
                <span>100% Confirmed Files</span>
              </div>
              <div className="pm-kpi-value">
                {selectedPlatform.confirmed_100pct_count.toLocaleString()}
                {selectedPlatform.total_master_files > selectedPlatform.confirmed_100pct_count && (
                  <span className="pm-kpi-sub">/{selectedPlatform.total_master_files.toLocaleString()}</span>
                )}
              </div>
              <div className="pm-kpi-foot">
                {selectedPlatform.total_lines.toLocaleString()} L · {formatBytesCompact(selectedPlatform.total_bytes)}
                {selectedTreeNode && selectedTreeNode.descendant_count > 0 && (
                  <> · Tree: {selectedTreeNode.subtree_confirmed_count.toLocaleString()}✔</>
                )}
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
                <span>Auto-Skipped</span>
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
                <span>Modified</span>
              </div>
              <div className="pm-kpi-value">{(summary.modified || 0).toLocaleString()}</div>
              <div className="pm-kpi-foot">Attribute delta</div>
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

          {/* Transient feedback banner */}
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
                <RepoKindIcon kind={selectedPlatform.repo_kind} size={22} />
                <div>
                  <strong>
                    {debouncedSearch || statusFilter !== 'all'
                      ? 'No files match this filter'
                      : `${selectedPlatform.display_name} — Awaiting Source Capture`}
                  </strong>
                  <p>
                    {debouncedSearch || statusFilter !== 'all'
                      ? 'Try clearing your search or selecting "All Files".'
                      : `Capture & verify a _map.md bundle matching aliases [${(selectedPlatform.path_aliases || []).slice(0, 4).join(', ') || selectedPlatform.slug}] to populate its permanent 100%-confirmed master files, or click "Import pkg" to pre-wire its child dependencies from package.json.`}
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
      </div>

      {/* Add Child Branch / Import package.json Modal */}
      {showAddChildModal && (
        <div
          className="pm-modal-backdrop"
          data-testid="platform-add-child-modal"
          onClick={() => setShowAddChildModal(false)}
        >
          <div className="pm-modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="pm-modal-header">
              <div className="pm-modal-title">
                <GitBranch size={13} color="#2dd4bf" />
                <span>Add Hierarchical Branch</span>
              </div>
              <button
                type="button"
                className="pm-feedback-close"
                onClick={() => setShowAddChildModal(false)}
                aria-label="Close modal"
              >
                <X size={13} />
              </button>
            </div>

            <div className="pm-modal-tabs">
              <button
                type="button"
                className={`pm-modal-tab ${addModalTab === 'manual' ? 'active' : ''}`}
                onClick={() => setAddModalTab('manual')}
              >
                <Plus size={11} />
                <span>Add Microservice / Package</span>
              </button>
              <button
                type="button"
                className={`pm-modal-tab ${addModalTab === 'package_json' ? 'active' : ''}`}
                onClick={() => setAddModalTab('package_json')}
              >
                <FileJson size={11} />
                <span>Extract from package.json</span>
              </button>
            </div>

            <form className="pm-modal-form" onSubmit={(e) => void handleSubmitAddChild(e)}>
              <label className="pm-form-field">
                <span>Parent Branch</span>
                <select
                  value={newChildParent}
                  onChange={(e) => setNewChildParent(e.target.value)}
                >
                  {projects.map((p) => (
                    <option key={p.platform_project_id} value={p.platform_project_id}>
                      {CANONICAL_PLATFORM_SHORT_LABELS[p.platform_project_id] || p.display_name} ({p.platform_project_id})
                    </option>
                  ))}
                </select>
              </label>

              {addModalTab === 'manual' ? (
                <>
                  <label className="pm-form-field">
                    <span>Display Name *</span>
                    <input
                      type="text"
                      required
                      value={newChildName}
                      onChange={(e) => setNewChildName(e.target.value)}
                      placeholder="e.g. Tenant Service or CMFG DLX Common"
                    />
                  </label>

                  <div className="pm-form-row-2">
                    <label className="pm-form-field">
                      <span>Connection Type</span>
                      <select
                        value={newChildRelation}
                        onChange={(e) => setNewChildRelation(e.target.value as PlatformRelationType)}
                      >
                        <option value="api_call">API Call (Microservice)</option>
                        <option value="package_dep">package.json Dependency</option>
                        <option value="mock_adapter">Mock Adapter</option>
                        <option value="shared_lib">Shared Library / Tool</option>
                        <option value="manual">Manual Link</option>
                      </select>
                    </label>
                    <label className="pm-form-field">
                      <span>Repository Kind</span>
                      <select
                        value={newChildKind}
                        onChange={(e) => setNewChildKind(e.target.value as PlatformRepoKind)}
                      >
                        <option value="microservice">Backend Microservice</option>
                        <option value="internal_package">Internal npm Package</option>
                        <option value="ui_library">UI Library</option>
                        <option value="mock_adapter">Mock Adapter</option>
                        <option value="generator">Generator</option>
                        <option value="tool">Tool / Utility</option>
                      </select>
                    </label>
                  </div>

                  <div className="pm-form-row-2">
                    <label className="pm-form-field">
                      <span>npm package name (optional)</span>
                      <input
                        type="text"
                        value={newChildPkgName}
                        onChange={(e) => setNewChildPkgName(e.target.value)}
                        placeholder="e.g. cmfg-dlx-common"
                      />
                    </label>
                    <label className="pm-form-field">
                      <span>API Base URL Env Var (optional)</span>
                      <input
                        type="text"
                        value={newChildEnvVar}
                        onChange={(e) => setNewChildEnvVar(e.target.value)}
                        placeholder="e.g. REACT_APP_TENANT_API_BASE_URL"
                      />
                    </label>
                  </div>

                  <label className="pm-form-field">
                    <span>Path / Folder Aliases (comma-separated)</span>
                    <input
                      type="text"
                      value={newChildAliases}
                      onChange={(e) => setNewChildAliases(e.target.value)}
                      placeholder="e.g. TenantService, dlx-tenant, tenant-service"
                    />
                  </label>
                </>
              ) : (
                <label className="pm-form-field">
                  <span>Paste package.json (internal packages are auto-detected & added as child branches)</span>
                  <textarea
                    rows={10}
                    required
                    value={pastedPackageJson}
                    onChange={(e) => setPastedPackageJson(e.target.value)}
                    placeholder={'{\n  "name": "cmfg.dlx.insurance-app-service",\n  "dependencies": {\n    "cmfg-dlx-common": "^8.1.16",\n    "ficus-integration-sdk": "^1.7.6"\n  }\n}'}
                  />
                </label>
              )}

              <div className="pm-modal-footer">
                <button
                  type="button"
                  className="pm-tree-action-btn"
                  onClick={() => setShowAddChildModal(false)}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="pm-export-btn primary"
                  disabled={isSavingChild}
                >
                  {isSavingChild ? <Loader2 size={11} className="spin" /> : <Check size={11} />}
                  <span>
                    {addModalTab === 'package_json'
                      ? 'Extract & Wire Child Branches'
                      : 'Add Child Branch'}
                  </span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
