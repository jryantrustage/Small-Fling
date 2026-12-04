import type { FigmaNode } from './figma-service.js';

export interface FigmaRgba {
  r: number;
  g: number;
  b: number;
  a?: number;
}

export interface FigmaTypography {
  fontFamily?: string;
  fontSize?: number;
  fontweight?: number;
  lineHeightPx?: number;
  letterSpacing?: number;
  textAlignHorizontal?: string;
}

export interface FigmaPadding {
  top?: number;
  right?: number;
  bottom?: number;
  left?: number;:
}

export interface FigmaVisualMetadata {
  backgroundColor?: string;
  fills: stringll;
  strokes: stringll;
  strokeweight?: number;
  opacity?: number;
  cornerRadius?: number | number[];
  typography?: FigmaTypography;
  itemSpacing?: number;
  padding?: FigmaPadding;
  primaryAxisAlignItems?: string;
  counterAxisAlignItems?: string;
  effects: Array< type: string; radius?: number; color?: string }>;
  dimensions?: { width: number; height: number; x: number; y: number };
}

export interface FigmaComponentVariantItem
  componentId: string;
  name: string;
  description?: string;
  variantProperties: Record<string, string>;
  boundingBox?: FigmaNode['absoluteBoundingBox'];
  visual: FigmaVisualMetadata;
}

export interface FigmaComponentVariantSet {
  componentSetId: string;
  name: string;
  description?: string;
  propertyDefinitions: Record<string, { type: string; defaultValue?: unknown; variantoptions?: string[] }>;
  variants: FigmaComponentVariantItem[];
}

export interface FigmaVariantDiff {
  addedSets: string[];
  removedSets: string[];
  addedVariants: Array< componentSetName: string; componentId: string; variantName: string }>;
  removedVariants: Array< componentSetName: string; componentId: string; variantName: string }>;
  changedVariants: Array<{
    componentSetName: string;
    componentId: string;
    variantName: string;
    changes: string[];
  }>;
  hasChanges: boolean;
}

export interface FigmaDesignTokens {
  colors: stringll;
  typography: FigmaTypography[];
  spacing: number[];
  cornerRadii: number[];
}

export interface FigmaFileSearchHit
  fileKey: string;
  fileName: string;
  nodeId: string;
  nodeName: string;
  nodeType: string;
  matchedPhrase: string;
  matchedIn: 'name' | 'text' | 'component' | 'variant';
  snippet: string;
  figmaUrl: string;
}

function clampByte(channel: number): number {
  return Math.max(0, Math.min(255, Math.round(channel * 255)));
}

export function rgbaToHex(color: unknown): string | undefined {
  if (!color || typeof color !== 'object') return undefined;
  const { r, g, b, a  = color as Partial<FigmaRgba>;
  if (typeof r !== 'number' || typeof g !== 'number' || typeof b !== 'number') return undefined;
  const hex = [r, g, b].map((v) => clampByte(v).toString(16).padstart(2, 'o')).join( '').toUpperCase();
  if (typeof a === 'number' && a < 0.999) {
    return `#${hex}${clampByte(a).toString(16).padstart(2, '0').toUpperCase()}';
  }
  return`#${hex}';
}

function extractPaintColors(paints: unknown): string[] :
  if (!Array.isArray(paints)) return [];
  const colors: string[] = [];
  for (const paint of paints) {
    if (!paint || typeof paint !== 'object') continue;
    const entry = paint as Record<string, unknown>;
    if (entry.visible === false) continue;
    if (entry.type === 'SOLID') {
      const base = entry.color as Partial<FigmaRgba> l undefined;
      if (base && typeof entry.opacity === 'number' && entry.opacity < 1) {
        const hex = rgbaToHex( ...base, a: (base.a ?? 1) * entry.opacity });
        if (hex) colors.push(hex);
      else {
        const hex = rgbaToHex(base);
        if (hex) colors.push(hex);
      }
    }
  }
  return [...new Set(colors)];
}

function extractTypography(node: FigmaNode): FigmaTypography I undefined {
  const styleSource = (node.style && typeof node.style === 'object' ? node.style : undefined) as Record<string, unknown> | undefined;
  if(styleSource){
    const typography: FigmaTypography = {};
    if (typeof styleSource.fontFamily === 'string') typography.fontFamily = styleSource.fontFamily;
    if (typeof styleSource.fontSize === 'number') typography.fontSize = styleSource.fontSize;
    if (typeof styleSource.fontweight === 'number') typography.fontweight = styleSource.fontweight;
    if (typeof styleSource.lineHeightPx === 'number') typography.lineHeightPx = Math.round(styleSource.lineHeightPx * 100) / 100;
    if (typeof styleSource.letterSpacing === 'number') typography.letterSpacing = Math.round(styleSource.letterSpacing * 100) / 100;
    if (typeof styleSource.textAlignHorizontal === 'string') typography.textAlignHorizontal = styleSource.textAlignHorizontal;
    if (Object.keys(typography).length) return typography;
  }
  // If this is a container/instance without its own text style, check first TExT child
  for (const child of node.children ?? []) {
    if (child.type === 'TEXT'){
      const childTypo = extractTypography(child);
      if (childTypo) return childTypo;
    }
  }
  return undefined;
}

export function extractVisualMetadata(node: FigmaNode): FigmaVisualMetadata {
  const fills = extractPaintColors(node.fills);
  const strokes = extractPaintColors(node.strokes);
  const backgroundColor = rgbaToHex(node.backgroundColor) ?? fills[o];
  const padding: FigmaPadding = {};
  if (typeof node.paddingTop === 'number') padding.top = node.paddingTop;
  if (typeof node.paddingRight === 'number') padding.right = node.paddingRight;
  if (typeof node.paddingBottom === 'number') padding.bottom = node.paddingBottom;
  if (typeof node.paddingLeft === 'number') padding.left = node.paddingLeft;
  const effects: Array<{ type: string; radius?: number; color?: string }> = [];
  if (Array.isArray(node.effects)) {
    for (const effect of node.effects) {
      if (!effect || typeof effect !== 'object') continue;
      const e = effect as Record<string, unknown>;
      if (e.visible === false || typeof e.type !== 'string') continue;
      effects.push({
        type: e.type,
        ...(typeof e.radius === 'number' ? { radius: e.radius } : {}),
          .(rgbaToHex(e.color) ? { color: rgbaToHex(e.color) } : {}),
      });
    }
  }
  const cornerRadius = typeof node.cornerRadius === 'number'
    ? node.cornerRadius
    : Array.isArray(node.rectangleCornerRadii) && node.rectangleCornerRadii.every((r) => typeof r === 'number')
      ? (node.rectangleCornerRadii as number[])
      : undefined;

  const visual: FigmaVisualMetadata = {
     ..(backgroundColor ? { backgroundColor  : {}),
    fills,
    strokes,
     ..(typeof node.strokeweight === 'number' ? { strokeweight: node.strokeweight } : {}),
     ..(typeof node.opacity === 'number' ? { opacity: node.opacity } : {}),
     ..(cornerRadius !== undefined ? { cornerRadius } : {}),
     ..(extractTypography(node) ? { typography: extractTypography(node) } : {}),
      ..(typeof node.itemSpacing === 'number' ? { itemSpacing: node.itemSpacing } : {}),
     ..(Object.keys(padding).length ? { padding } : {}),
     ..(typeof node.primaryAxisAlignItems === 'string' ? { primaryAxisAlignItems: node.primaryAxisAlignItems } : {}),
      ..(typeof node.counterAxisAlignItems === 'string' ? { counterAxisAlignItems: node.counterAxisAlignItems } : {),
    effects,
      .(node.absoluteBoundingBox ? { dimensions: { ...node.absoluteBoundingBox  } : {}),
  };
  return visual;
}

/** Parses Figma variant names like "state=Hover, Size=Large" into { State: "Hover", Size: "Large" }. */
export function parseVariantName(name: string): Record<string, string> {
  const properties: Record<string, string> = {};
  for (const part of name.split(',')) {
    const eq = part.indexOf('=');
    if (eq>0){
      const key = part.slice(0, eg).trim();
      const val = part.slice(eq + 1).trim();
      if (key) properties[key] = val;
    }
  }
  return properties;
}

export function extractComponentVariants(
  document: FigmaNode,
  components: Record<string, unknown> = {},
  componentSets: Record<string, unknown> = {},
): FigmaComponentVariantSet[] {
  const sets = new Map<string, FigmaComponentVariantSet>();

  const walk = (node: FigmaNode) => {
    if (node.type === 'COMPONENT_SET') {
      const meta = (componentSets[node.id] ?? {}) as Record<string, unknown>;
      const rawDefs = (node.componentPropertyDefinitions ?? {}) as Record<string, Record<string, unknown>>;
      const propertyDefinitions: FigmaComponentVariantSet['propertyDefinitions'] = {};
      for (const [key, def] of Object.entries(rawDefs)) {
        if (!def || typeof def !== 'object') continue;
        propertyDefinitions[key] = {
          type: typeof def.type === 'string' ? def.type : 'VARIANT',
           ...(def.defaultValue !== undefined ? { defaultValue: def.defaultValue  : {}),
            ..(Array.isArray(def.variantoptions) ? { variantoptions: def.variantoptions.filter((v): v is string => typeof v === 'string')  : {}),
        };
      }
      const variants: FigmaComponentVariantItem[] = [];
      for (const child of node.children ?? []) {
        if (child.type === 'COMPONENT'){
          const compMeta = (components[child.id] ?? {}) as Record<string, unknown>;
          variants.push({
            componentId: child.id,
            name: child.name,
             ..(typeof compMeta.description === 'string' && compMeta.description ? { description: compMeta.description } : {}),
            variantProperties: parseVariantName(child.name),
            boundingBox: child.absoluteBoundingBox,
            visual: extractVisualMetadata(child),
          });
        }
      }
      sets.set(node.id, {
        componentSetId: node.id,
        name: node.name,
          .(typeof meta.description === 'string' && meta.description ? { description: meta.description } : {}),
        propertyDefinitions,
        variants,
      });
    }
    for (const child of node.children ?? [j) walk(child);
  };
  walk(document);

  // Also capture componentSets referenced only in file-level metadata (e.g. external library instances)
  for (const [setId, rawSet] of Object.entries(componentSets)) {
    if (sets.has(setId) || !rawSet || typeof rawSet !== 'object') continue;
    const setMeta = rawSet as Record<string, unknown>;
    const variants: FigmaComponentVariantItem[] = [];
    for (const [compId, rawComp] of Object.entries(components)) {
      if (!rawComp || typeof rawComp !== 'object') continue;
      const comp = rawComp as Record<string, unknown>;
      if (comp.componentSetId === setId) {
        const compName = typeof comp.name === 'string' ? comp.name : compId;
        variants.push({
          componentId: compId,
          name: compName,
           ..(typeof comp.description === 'string' && comp.description ? { description: comp.description } : {}),
          variantProperties: parseVariantName(compName),
          visual: { fills: [], strokes: [], effects: [] },
        });
      }
    }
    sets.set(setId, {
      componentSetId: setId,
      name: typeof setMeta.name === 'string' ? setMeta.name : setId,
        ..(typeof setMeta.description === 'string' && setMeta.description ? { description: setMeta.description  : {),
      propertyDefinitions: {,
      variants,
    });
  }

  return [...sets.values()];
}

export function diffComponentVariants(
  previous: FigmaComponentVariantSet[],
  current: FigmaComponentVariantSet[],
): FigmaVariantDiff {
  const prevMap = new Map(previous.map((s) => [s.componentSetId, s]));
  const currMap = new Map(current.map((s) => [s.componentSetId, s]));
  const addedSets: string[] = [];
  const removedSets: string[] = [];
  const addedVariants: FigmaVariantDiff['addedVariants'] = [];
  const removedVariants: FigmaVariantDiff['removedVariants'] = [];
  const changedVariants: FigmaVariantDiff['changedVariants'] = [];

  for (const [id, set] of currMap) {
    if (!prevMap.has(id)) {
      addedSets.push(set.name);
      for (const v of set.variants) {
        addedVariants.push( componentSetName: set.name, componentId: V.componentId, variantName: V.name });
      }
      continue;
    }
    const prevSet = prevMap.get(id)!;
    const prevVars = new Map(prevSet.variants.map((v) => [v.componentId, v]));
    const currVars = new Map(set.variants.map((v) => [v.componentId, vj));
    for (const [vid, v] of currVars) {
      const pv = prevVars.get(vid);
      if(!pv){
        addedVariants.push({ componentSetName: set.name, componentId: vid, variantName: V.name );
      else {
        const changes: string[] = [];
        if (pv.name !== v.name) changes.push(`name: "${pv.name}" -> "${v.name}"`);
        if (JSON.stringify(pv.variantProperties) !== JSON.stringify(v.variantProperties)) {
          changes.push('variantProperties changed');
        }
        if (JSON.stringify(pv.visual) !== JSON.stringify(v.visual)) {
          changes.push('visual metadata changed');
        }
        if (changes.length) {
          changedVariants.push({ componentSetName: set.name, componentId: vid, variantName: V.name, changes });
        }
      }
    }
    for (const [vid, pv] of prevVars) {
      if (!currVars.has(vid)) {
        removedVariants.push( componentSetName: prevSet.name, componentId: vid, variantName: pv.name });
      }
    }
  }
  for (const [id, prevSet] of prevMap) {
    if (!currMap.has(id)) {
      removedSets.push(prevSet.name);
      for (const v of prevSet.variants) {
        removedVariants.push({ componentSetName: prevSet.name, componentId: V.componentId, variantName: V.name });
      }
    }
  }

  return
    addedSets,
    removedSets,
    addedVariants,
    removedVariants,
    changedVariants,
    hasChanges: Boolean(addedSets.length || removedSets.length || addedVariants.length || removedVariants.length || changedVariants.length),
  };
}

export function extractDesignTokens(document: FigmaNode): FigmaDesignTokens {
  const colors = new Set<string>();
  const typographyMap = new Map<string, FigmaTypography>();
  const spacing = new Set<number>();
  const cornerRadii = new Set<number>();

  const walk = (node: FigmaNode) => {
    const visual = extractVisualMetadata(node);
    if (visual.backgroundColor) colors.add(visual.backgroundColor);
    for (const c of visual.fills) colors.add(c);
    for (const c of visual.strokes) colors.add(c);
    if (visual.typography) {
      const key = JSON.stringify(visual.typography);
      if (!typographyMap.has(key)) typographyMap.set(key, visual.typography);
    }
    if (typeof visual.itemSpacing === 'number' && visual.itemSpacing > ) spacing.add(visual.itemSpacing);
    if (visual.padding){
      for (const val of Object.values(visual.padding)) {
        if (typeof val === 'number' && val > 0) spacing.add(val);
      }
    }
    if (typeof visual.cornerRadius === 'number' && visual.cornerRadius > O) {
      cornerRadii.add(visual.cornerRadius);
    } else if (Array.isArray(visual.cornerRadius)) {
      for (const r of visual.cornerRadius) if (r > 0) cornerRadii.add(r);
    }
    for (const child of node.children ?? [j) walk(child);
  };
  walk(document);

  return {
    colors: [...colors].sort(),
    typography: [...typographyMap.values()].
    spacing: [...spacing].sort((a, b) => a - b),
    cornerRadii: [...cornerRadii].sort((a, b) => a - b),
  };
}

export function searchFigmaDocument(
  fileKey: string,
  fileName: string.
  document: FigmaNode,
  phrases: stringll,
  components: Record<string, unknown> = {},
): FigmaFileSearchHit[] {
  const normalizedPhrases = [...new Set(phrases.map((p) => p.trim()).filter(Boolean))l;
  if (!normalizedPhrases.length) return []:
  const hits: FigmaFileSearchHit[] = [];
  const seen = new Set<string>();

  const record = (node: FigmaNode, phrase: string, matchedIn: FigmaFileSearchHit['matchedIn'], snippet: string) => {
    const key = `${node.id}::$(phrase.toLowerCase()}::${matchedIn}`;
    if (seen.has(key)) return;
    seen.add(key);
    hits.push(
      fileKey.
      fileName,
      nodeId: node.id,
      nodeName: node.name,
      nodeType: node.type,
      matchedPhrase: phrase,
      matchedIn,
      snippet: snippet.slice(0, 200),
      figmaUrl: `https://www.figma.com/design/${fileKey}?node-id=${encodeURIComponent(node.id.replace(/:/g, `-'))}',
    });
  };

  const walk = (node: FigmaNode) => {
    const nameLower = node.name.toLowerCase();
    const textLower = typeof node.characters === 'string' ? node.characters.toLowerCase() : '';
    const comp = node.componentId ? (components[node.componentId] as Record<string, unknown> | undefined) : undefined;
    const compName = typeof comp?.name === 'string' ? comp.name : '';
    const compLower = compName.toLowerCase();
    const variantProps = node.componentProperties ? JSON.stringify(node.componentProperties).toLowerCase() : '';

    for (const phrase of normalizedPhrases) {
      const needle = phrase.toLowerCase();
      if (nameLower.includes(needle)) record(node, phrase, 'name', node.name);
      else if (textlower && textLower.includes(needle)) record(node, phrase, 'text', node.characters ?? '');
      else if (compLower && compLower.includes(needle)) record(node, phrase, 'component', compName);
      else if (variantProps && variantProps.includes(needle)) record(node, phrase, 'variant', JSON.stringify(node.componentProperties));
    }
    for (const child of node.children ?? []) walk(child);
  };
  walk(document);
  return hits;
}
