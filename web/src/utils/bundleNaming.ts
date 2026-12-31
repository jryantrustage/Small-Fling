import type { MultipartBundleState, ProjectBundleGroup, ProjectData } from '../types';

const TECH_STACK_RE =
  /\b(frontend|backend|config|shared|typescript|javascript|react|angular|vue|dotnet|csharp|python|java|sql|database|infra|devops|mobile|android|ios|api|web|ui|styles|docs|tests?|e2e|scripts|build|tools|core|common|services|cloud|azure|aws)\b/i;

export function stripTechStackSuffixUI(raw?: string | null): { parent: string; techStack: string } {
  const s = String(raw || '')
    .trim()
    .replace(/\.(?:md|markdown|txt)$/i, '')
    .replace(/^bundle[_\-\s]+/i, '')
    .replace(/[_\-\s]*(?:\(\s*)?(?:part|pt)[_\-\s#]*\d+(?:\s*(?:of|\.\.|\/)\s*\d+)?(?:\s*\))?$/i, '')
    .replace(/^[_\-\s]+|[_\-\s]+$/g, '');
  if (!s) return { parent: '', techStack: '' };
  const m = s.match(/^(.+?)_([a-z][a-z0-9]*(?:-[a-z][a-z0-9]*)+)$/i);
  if (m && m[1] && m[2] && !/\d{2}[-_]\d{2}[-_]\d{2}/.test(m[2]) && TECH_STACK_RE.test(m[2])) {
    return { parent: m[1].replace(/[_\-\s]+$/, ''), techStack: m[2].toLowerCase() };
  }
  return { parent: s, techStack: '' };
}

export function normalizeBundleStemUI(raw?: string | null): string {
  const { parent } = stripTechStackSuffixUI(raw);
  return parent
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '_')
    .replace(/^_+|_+$/g, '');
}

export function bundleStemsMatchUI(stemA: string, stemB: string): boolean {
  if (!stemA || !stemB) return true;
  if (stemA === stemB) return true;
  const tsRe = /(\d{2}_\d{2}_\d{2}(?:_\d{1,2}_\d{2}(?:am|pm)?)?)/i;
  const tsA = stemA.match(tsRe)?.[1]?.toLowerCase() || '';
  const tsB = stemB.match(tsRe)?.[1]?.toLowerCase() || '';
  if (tsA && tsB && tsA !== tsB) return false;
  const minLen = Math.min(stemA.length, stemB.length);
  if (minLen >= 8 && (stemA.startsWith(stemB) || stemB.startsWith(stemA))) {
    return true;
  }
  return stemA.startsWith(`${stemB}_`) || stemB.startsWith(`${stemA}_`);
}

export function doesDagP0RowMatchPart(
  row: any,
  opts: { bundleId?: string; bundleName?: string; partId?: string; partFileName?: string }
): boolean {
  if (!row) return false;
  if (opts.partId && row.project_id) {
    return String(row.project_id) === String(opts.partId);
  }
  const groupStem = normalizeBundleStemUI(opts.bundleName || opts.bundleId);
  const partStem = normalizeBundleStemUI(opts.partFileName);
  const rowStem = normalizeBundleStemUI(row.file_name || row.base_prefix || row.bundle_name || row.bundle_id);
  if (partStem && groupStem && !bundleStemsMatchUI(partStem, groupStem)) {
    return false;
  }
  if (rowStem) {
    const targetStem = partStem || groupStem;
    if (targetStem && !bundleStemsMatchUI(rowStem, targetStem)) return false;
    if (groupStem && !bundleStemsMatchUI(rowStem, groupStem)) return false;
  }
  const rowBid = String(row.bundle_id || '').trim().toLowerCase();
  const gBid = String(opts.bundleId || '').trim().toLowerCase();
  if (rowBid && gBid && rowBid !== gBid) {
    const rowBidStem = normalizeBundleStemUI(rowBid);
    if (!groupStem || !rowBidStem || !bundleStemsMatchUI(rowBidStem, groupStem)) {
      return false;
    }
  }
  return Boolean(
    (opts.partId && row.project_id === opts.partId) ||
    (rowBid && gBid) ||
    (rowStem && (partStem || groupStem))
  );
}

export function stripMapFileSuffixUI(raw?: string | null): string {
  return String(raw || '')
    .trim()
    .replace(/\.(?:md|markdown|txt)$/i, '')
    .replace(/[_\-\s]+map$/i, '')
    .replace(/^[_\-\s]+|[_\-\s]+$/g, '');
}

export function doesMultipartMatchBundleUI(
  multipartState: Pick<
    MultipartBundleState,
    'bundle_id' | 'base_prefix' | 'folder_name' | 'map_file_name' | 'bundle_map_summary' | 'predetermined_parts'
  >,
  bundleName?: string | null,
  bundleId?: string | null
): boolean {
  const targetStem = normalizeBundleStemUI(bundleName || bundleId);
  if (!targetStem) return false;
  const rawCandidate =
    multipartState.bundle_id ||
    multipartState.base_prefix ||
    multipartState.folder_name ||
    multipartState.bundle_map_summary?.bundle_id ||
    multipartState.bundle_map_summary?.bundle_name ||
    (multipartState.map_file_name ? stripMapFileSuffixUI(multipartState.map_file_name) : '') ||
    multipartState.predetermined_parts?.[0]?.base_prefix ||
    multipartState.predetermined_parts?.[0]?.file_name ||
    '';
  const mpStem = normalizeBundleStemUI(rawCandidate);
  if (!mpStem) return false;
  return bundleStemsMatchUI(targetStem, mpStem);
}

const slugifyBundleId = (src: string): string =>
  `bundle_${src.trim().toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')}`;

export function groupProjectsIntoBundles(
  projects: ProjectData[],
  activeProjectId: string | undefined,
  multipartState: MultipartBundleState
): ProjectBundleGroup[] {
  const groups: ProjectBundleGroup[] = [];
  const bundleMap = new Map<string, ProjectData[]>();

  const resolveEffectiveBundleId = (p: ProjectData): string => {
    const explicitBid = (p.bundle_id || '').trim();
    const fnCandidate = (p.part_file_name || p.name || '').trim();
    const m = fnCandidate.match(
      /^(.+?)[_\-\s]*part[_\-\s]*(\d+)(?:[_\-\s]*(?:of|\.\.)[_\-\s]*(\d+))?(?:\.(?:md|markdown))?$/i
    );
    if (explicitBid) {
      if (m && m[1]) {
        const fileStem = normalizeBundleStemUI(m[1]);
        const bidStem = normalizeBundleStemUI(explicitBid);
        if (fileStem && bidStem && !bundleStemsMatchUI(fileStem, bidStem)) {
          const sp = stripTechStackSuffixUI(m[1]);
          return slugifyBundleId(sp.parent || m[1]);
        }
      }
      const cleanBidStem = stripTechStackSuffixUI(explicitBid);
      if (cleanBidStem.techStack && cleanBidStem.parent) {
        return slugifyBundleId(cleanBidStem.parent);
      }
      return explicitBid;
    }
    if (m && m[1]) {
      const sp = stripTechStackSuffixUI(m[1]);
      return slugifyBundleId(sp.parent || m[1]);
    }
    const spDirect = stripTechStackSuffixUI(fnCandidate);
    if (spDirect.techStack && spDirect.parent) {
      return slugifyBundleId(spDirect.parent);
    }
    const mpMatchesProj = doesMultipartMatchBundleUI(multipartState, p.bundle_name || p.part_file_name || p.name, p.bundle_id);
    if (
      (p.total_parts && p.total_parts > 1) ||
      (p.id === activeProjectId &&
        mpMatchesProj &&
        (multipartState.is_multipart || (multipartState.predetermined_parts && multipartState.predetermined_parts.length > 0)))
    ) {
      const rawPrefix = p.bundle_name || (mpMatchesProj ? (multipartState.base_prefix || multipartState.folder_name) : '') || p.name || 'bundle';
      const spRaw = stripTechStackSuffixUI(rawPrefix);
      return slugifyBundleId(spRaw.parent || String(rawPrefix));
    }
    return '';
  };

  for (const p of projects) {
    const bid = resolveEffectiveBundleId(p);
    if (bid) {
      const list = bundleMap.get(bid) || [];
      list.push(p);
      bundleMap.set(bid, list);
    }
  }

  const handledBundles = new Set<string>();
  for (const p of projects) {
    const bid = resolveEffectiveBundleId(p);
    if (bid) {
      if (handledBundles.has(bid)) continue;
      handledBundles.add(bid);
      const sortedParts = [...(bundleMap.get(bid) || [p])].sort(
        (a, b) => (a.part_number || 0) - (b.part_number || 0) || a.name.localeCompare(b.name)
      );
      const bidStemForName = normalizeBundleStemUI(bid);
      const rawBName =
        sortedParts.find((pt) => {
          const bn = (pt.bundle_name || '').trim();
          if (!bn) return false;
          const bnStem = normalizeBundleStemUI(bn);
          return !bidStemForName || !bnStem || bundleStemsMatchUI(bnStem, bidStemForName);
        })?.bundle_name ||
        (sortedParts[0].part_file_name || sortedParts[0].name || '')
          .replace(/[_\-\s]*part[_\-\s]*\d+(?:[_\-\s]*(?:of|\.\.)[_\-\s]*\d+)?(?:\.(?:md|markdown))?$/i, '')
          .trim() ||
        bid;
      const bName = stripTechStackSuffixUI(rawBName).parent || rawBName;
      const isActive = sortedParts.some((pt) => pt.id === activeProjectId || Boolean(pt.is_active));
      const maxPartTotal = sortedParts.reduce((acc, pt) => Math.max(acc, pt.total_parts ?? 0, pt.part_number ?? 0), 0);
      const mpMatchesGroup = doesMultipartMatchBundleUI(multipartState, bName, p.bundle_id || bid);
      const matchingPredParts = mpMatchesGroup
        ? (multipartState.predetermined_parts || []).filter((pt) =>
            bundleStemsMatchUI(normalizeBundleStemUI(pt.base_prefix || pt.file_name), normalizeBundleStemUI(bName || bid))
          )
        : [];
      const uniquePredNums = new Set(matchingPredParts.map((pt) => pt.part_number).filter((n): n is number => Boolean(n && n > 0)));
      const matchingPredMax = uniquePredNums.size > 0 ? Math.max(...Array.from(uniquePredNums)) : 0;
      const expectedTotal =
        isActive && mpMatchesGroup
          ? Math.max(sortedParts.length, maxPartTotal, multipartState.total_parts || 0, matchingPredMax)
          : Math.max(sortedParts.length, maxPartTotal);

      groups.push({
        type: 'bundle',
        bundle_id: bid,
        bundle_name: bName,
        parts: sortedParts,
        total_parts_count: sortedParts.length,
        expected_total_parts: expectedTotal,
        total_frames: sortedParts.reduce((acc, pt) => acc + (pt.frame_count ?? 0), 0),
        total_lines: sortedParts.reduce((acc, pt) => acc + (pt.total_lines ?? pt.line_count ?? 0), 0),
        verified_lines: sortedParts.reduce((acc, pt) => acc + (pt.verified_lines ?? pt.line_count ?? 0), 0),
        is_active: isActive,
        project_download_count: sortedParts.reduce((acc, pt) => Math.max(acc, pt.project_download_count ?? 0), 0),
        markdown_download_count: sortedParts.reduce((acc, pt) => Math.max(acc, pt.markdown_download_count ?? 0), 0),
      });
    } else {
      const totalLines = p.total_lines ?? p.line_count ?? 0;
      groups.push({
        type: 'single',
        bundle_id: p.id,
        bundle_name: p.name,
        parts: [p],
        total_parts_count: 1,
        expected_total_parts: 1,
        total_frames: p.frame_count ?? 0,
        total_lines: totalLines,
        verified_lines: p.verified_lines ?? p.line_count ?? 0,
        is_active: p.id === activeProjectId || Boolean(p.is_active),
        project_download_count: p.project_download_count ?? 0,
        markdown_download_count: p.markdown_download_count ?? 0,
      });
    }
  }
  return groups;
}
