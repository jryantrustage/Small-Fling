import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import * as monaco from 'monaco-editor';
import EditorWorker from 'monaco-editor/editor/editor.worker?worker';
import JsonWorker from 'monaco-editor/language/json/json.worker?worker';
import CssWorker from 'monaco-editor/language/css/css.worker?worker';
import HtmlWorker from 'monaco-editor/language/html/html.worker?worker';
import TsWorker from 'monaco-editor/language/typescript/ts.worker?worker';
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Code2,
  GitCompare,
  Map as MapIcon,
  RotateCw,
  Save,
  ScanLine,
  Search,
  Terminal,
  X,
  XCircle,
} from 'lucide-react';
import type { HierarchicalLineRecord } from '../../types/dag';
import { formatDiagCode, type CompilerDiagnostic, type VfsFileEntry } from './analyzerHelpers';

// Configure local Vite worker once (zero CDN dependency, no noisy client-side TS worker diagnostics)
let monacoInitialized = false;
function ensureMonacoConfigured(): void {
  if (monacoInitialized) return;
  monacoInitialized = true;

  if (typeof self !== 'undefined') {
    const g = self as unknown as {
      MonacoEnvironment?: { getWorker?: (workerId: string, label: string) => Worker };
    };
    g.MonacoEnvironment = {
      getWorker: (_workerId: string, label: string) => {
        if (label === 'json') return new JsonWorker();
        if (label === 'css' || label === 'scss' || label === 'less') return new CssWorker();
        if (label === 'html' || label === 'handlebars' || label === 'razor') return new HtmlWorker();
        if (label === 'typescript' || label === 'javascript') return new TsWorker();
        return new EditorWorker();
      },
    };
  }

  // Disable browser-side TS/JS/JSON/CSS diagnostics so Monaco markers strictly reflect
  // Rehydrate's authoritative backend AST compiler diagnostics for the selected file only.
  try {
    const m = monaco as unknown as {
      typescript?: {
        typescriptDefaults?: { setDiagnosticsOptions?: (o: Record<string, unknown>) => void };
        javascriptDefaults?: { setDiagnosticsOptions?: (o: Record<string, unknown>) => void };
      };
      json?: {
        jsonDefaults?: { setDiagnosticsOptions?: (o: Record<string, unknown>) => void };
      };
      css?: {
        cssDefaults?: { setOptions?: (o: Record<string, unknown>) => void };
      };
    };
    m.typescript?.typescriptDefaults?.setDiagnosticsOptions?.({
      noSemanticValidation: true,
      noSyntaxValidation: true,
      noSuggestionDiagnostics: true,
    });
    m.typescript?.javascriptDefaults?.setDiagnosticsOptions?.({
      noSemanticValidation: true,
      noSyntaxValidation: true,
      noSuggestionDiagnostics: true,
    });
    m.json?.jsonDefaults?.setDiagnosticsOptions?.({ validate: false });
    m.css?.cssDefaults?.setOptions?.({ validate: false });
  } catch {
    // Non-fatal across Monaco versions
  }

  try {
    monaco.editor.defineTheme('rehydrate-obsidian', {
      base: 'vs-dark',
      inherit: true,
      rules: [
        { token: 'comment', foreground: '64748b', fontStyle: 'italic' },
        { token: 'keyword', foreground: '60a5fa' },
        { token: 'string', foreground: 'fbbf24' },
        { token: 'number', foreground: '34d399' },
        { token: 'type', foreground: '38bdf8' },
        { token: 'identifier', foreground: 'e2e8f0' },
        { token: 'delimiter', foreground: '94a3b8' },
      ],
      colors: {
        'editor.background': '#090d16',
        'editor.foreground': '#e2e8f0',
        'editor.lineHighlightBackground': '#131c2e',
        'editor.lineHighlightBorder': '#1e293b',
        'editorLineNumber.foreground': '#475569',
        'editorLineNumber.activeForeground': '#00ff9d',
        'editorGutter.background': '#080c14',
        'editor.selectionBackground': '#1d4ed855',
        'editor.inactiveSelectionBackground': '#1e3a8a44',
        'editor.findMatchBackground': '#eab30855',
        'editor.findMatchHighlightBackground': '#eab30833',
        'editorCursor.foreground': '#00ff9d',
        'minimap.background': '#070b12',
        'minimapSlider.background': '#38bdf822',
        'minimapSlider.hoverBackground': '#38bdf844',
        'minimapSlider.activeBackground': '#00ff9d44',
        'editorStickyScroll.background': '#0d1424',
        'editorStickyScrollHover.background': '#162038',
        'diffEditor.insertedTextBackground': '#10b98124',
        'diffEditor.removedTextBackground': '#f8514924',
      },
    });
  } catch {
    // Theme already registered
  }
}

export function detectMonacoLanguage(filePath?: string, ext?: string): string {
  const raw = (ext || '').toLowerCase().trim();
  const fileName = (filePath || '').toLowerCase().split('/').pop() || '';
  const suffix = raw
    ? raw.startsWith('.')
      ? raw
      : `.${raw}`
    : fileName.includes('.')
      ? `.${fileName.split('.').pop()}`
      : '';

  if (fileName === 'dockerfile' || fileName.startsWith('dockerfile.')) return 'dockerfile';
  switch (suffix) {
    case '.ts':
    case '.tsx':
    case '.mts':
    case '.cts':
      return 'typescript';
    case '.js':
    case '.jsx':
    case '.mjs':
    case '.cjs':
      return 'javascript';
    case '.json':
    case '.jsonc':
      return 'json';
    case '.yml':
    case '.yaml':
      return 'yaml';
    case '.ps1':
    case '.psm1':
    case '.psd1':
      return 'powershell';
    case '.py':
      return 'python';
    case '.css':
      return 'css';
    case '.scss':
      return 'scss';
    case '.less':
      return 'less';
    case '.html':
    case '.htm':
      return 'html';
    case '.xml':
    case '.svg':
    case '.csproj':
    case '.config':
    case '.props':
    case '.targets':
      return 'xml';
    case '.md':
    case '.mdx':
      return 'markdown';
    case '.sql':
    case '.ddl':
      return 'sql';
    case '.sh':
    case '.bash':
    case '.zsh':
      return 'shell';
    case '.cs':
      return 'csharp';
    case '.java':
      return 'java';
    case '.kt':
    case '.kts':
      return 'kotlin';
    case '.go':
      return 'go';
    case '.rs':
      return 'rust';
    case '.ini':
    case '.env':
    case '.properties':
      return 'ini';
    default:
      return 'plaintext';
  }
}

export interface SelectedFileAstPayload {
  filePath: string;
  diagnostics: CompilerDiagnostic[];
  syntacticDiagnostics?: CompilerDiagnostic[];
  semanticDiagnostics?: CompilerDiagnostic[];
  rawContent?: string;
  hasDiff?: boolean;
  parsed100Pct?: boolean;
  accuracyPct?: number;
  varianceKinds?: string[];
  loading?: boolean;
}

export interface MonacoSandboxEditorProps {
  activeFile: VfsFileEntry | null;
  content: string;
  rawContent: string;
  isDirty: boolean;
  isSaving: boolean;
  focusedFileLine: number;
  syncScrollToken: number;
  activePartNumber: number;
  resolvedGutterLine: number;
  resolvedBundleLine: number;
  resolvedFrameId: string;
  activeFileLineMap: Record<string, HierarchicalLineRecord>;
  selectedFileDiagnostics: CompilerDiagnostic[];
  isLoadingFileAst?: boolean;
  parsed100Pct: boolean;
  varianceKinds: string[];
  externalSearchTerm?: string;
  diffMode: boolean;
  onToggleDiffMode: (next: boolean) => void;
  onChangeContent: (nextContent: string) => void;
  onCursorLineChange: (fileLine: number) => void;
  onSave: (overrideContent?: string) => void;
  onInspectSourceGutter?: (frameId: string, lineNumber: number, sourceLabel?: string) => void;
}

export const MonacoSandboxEditor: React.FC<MonacoSandboxEditorProps> = ({
  activeFile,
  content,
  rawContent,
  isDirty,
  isSaving,
  focusedFileLine,
  syncScrollToken,
  activePartNumber,
  resolvedGutterLine,
  resolvedBundleLine,
  resolvedFrameId,
  activeFileLineMap,
  selectedFileDiagnostics,
  isLoadingFileAst = false,
  parsed100Pct,
  varianceKinds,
  externalSearchTerm = '',
  diffMode,
  onToggleDiffMode,
  onChangeContent,
  onCursorLineChange,
  onSave,
  onInspectSourceGutter,
}) => {
  const editorHostRef = useRef<HTMLDivElement>(null);
  const diffHostRef = useRef<HTMLDivElement>(null);
  const codeEditorRef = useRef<monaco.editor.IStandaloneCodeEditor | null>(null);
  const diffEditorRef = useRef<monaco.editor.IStandaloneDiffEditor | null>(null);
  const decorationsRef = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const diffDecorationsRef = useRef<monaco.editor.IEditorDecorationsCollection | null>(null);
  const isApplyingExternalValueRef = useRef(false);
  const isApplyingExternalCursorRef = useRef(false);

  const [showMinimap, setShowMinimap] = useState<boolean>(true);
  const [findTerm, setFindTerm] = useState<string>(externalSearchTerm);
  const [matchRanges, setMatchRanges] = useState<monaco.Range[]>([]);
  const [activeMatchIdx, setActiveMatchIdx] = useState<number>(0);
  const [astDockExpanded, setAstDockExpanded] = useState<boolean>(true);

  // Latest callback refs so Monaco event listeners never go stale
  const onChangeContentRef = useRef(onChangeContent);
  onChangeContentRef.current = onChangeContent;
  const onCursorLineChangeRef = useRef(onCursorLineChange);
  onCursorLineChangeRef.current = onCursorLineChange;
  const onSaveRef = useRef(onSave);
  onSaveRef.current = onSave;

  // Sync external VFS search free-text token into Monaco's find bar
  useEffect(() => {
    setFindTerm(externalSearchTerm || '');
  }, [externalSearchTerm]);

  const filePath = activeFile?.normalized_path || activeFile?.path || '';
  const languageId = useMemo(
    () => detectMonacoLanguage(filePath, activeFile?.ext),
    [filePath, activeFile?.ext]
  );

  // Collect OCR auto-healed line numbers for Minimap amber emphasis
  const healedLineNumbers = useMemo(() => {
    const set = new Set<number>();
    for (const [k, rec] of Object.entries(activeFileLineMap || {})) {
      const ln = Number(k);
      if (ln <= 0 || !rec) continue;
      const fixCount =
        rec.fix_count ??
        (Array.isArray(rec.fixes_applied) ? rec.fixes_applied.length : Number(rec.fixes_applied || 0));
      if (fixCount > 0) set.add(ln);
    }
    if (rawContent && content && rawContent !== content) {
      const rLines = rawContent.split('\n');
      const cLines = content.split('\n');
      const lim = Math.min(Math.max(rLines.length, cLines.length), 15000);
      for (let i = 0; i < lim; i++) {
        if ((rLines[i] ?? '') !== (cLines[i] ?? '')) set.add(i + 1);
      }
    }
    return Array.from(set).sort((a, b) => a - b);
  }, [activeFileLineMap, rawContent, content]);

  const hasDiff = Boolean(rawContent && rawContent !== content);

  // 1. Mount / unmount Standard Monaco Code Editor when !diffMode and activeFile exists
  useEffect(() => {
    if (diffMode || !activeFile || !editorHostRef.current) return;
    ensureMonacoConfigured();

    const model = monaco.editor.createModel(content, languageId);
    const editor = monaco.editor.create(editorHostRef.current, {
      model,
      theme: 'rehydrate-obsidian',
      automaticLayout: true,
      fontSize: 12.5,
      lineHeight: 20,
      fontFamily: "var(--font-mono), 'JetBrains Mono', 'Cascadia Code', Consolas, monospace",
      fontLigatures: true,
      glyphMargin: true,
      folding: true,
      renderLineHighlight: 'all',
      scrollBeyondLastLine: false,
      smoothScrolling: true,
      cursorBlinking: 'smooth',
      overviewRulerLanes: 3,
      overviewRulerBorder: false,
      inlayHints: { enabled: 'off' },
      codeLens: false,
      lightbulb: { enabled: monaco.editor.ShowLightbulbIconMode.Off },
      stickyScroll: { enabled: true, maxLineCount: 3 },
      minimap: {
        enabled: showMinimap,
        side: 'right',
        showSlider: 'always',
        renderCharacters: true,
        maxColumn: 120,
        scale: 1,
      },
      scrollbar: {
        verticalScrollbarSize: 10,
        horizontalScrollbarSize: 10,
      },
      padding: { top: 8, bottom: 16 },
    });

    codeEditorRef.current = editor;
    decorationsRef.current = editor.createDecorationsCollection([]);

    const contentSub = editor.onDidChangeModelContent(() => {
      if (isApplyingExternalValueRef.current) return;
      onChangeContentRef.current(editor.getValue());
    });

    const cursorSub = editor.onDidChangeCursorPosition((e) => {
      if (isApplyingExternalCursorRef.current) return;
      if (e.position?.lineNumber) {
        onCursorLineChangeRef.current(e.position.lineNumber);
      }
    });

    editor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
      onSaveRef.current(editor.getValue());
    });

    return () => {
      contentSub.dispose();
      cursorSub.dispose();
      decorationsRef.current?.clear();
      decorationsRef.current = null;
      editor.dispose();
      model.dispose();
      codeEditorRef.current = null;
    };
    // Intentionally recreate only when switching between code/diff mode or when activeFile mounts from null
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [diffMode, Boolean(activeFile)]);

  // 2. Mount / unmount Monaco Diff Editor when diffMode && activeFile
  useEffect(() => {
    if (!diffMode || !activeFile || !diffHostRef.current) return;
    ensureMonacoConfigured();

    const originalModel = monaco.editor.createModel(rawContent || content, languageId);
    const modifiedModel = monaco.editor.createModel(content, languageId);

    const diffEditor = monaco.editor.createDiffEditor(diffHostRef.current, {
      theme: 'rehydrate-obsidian',
      automaticLayout: true,
      renderSideBySide: true,
      readOnly: false,
      originalEditable: false,
      fontSize: 12,
      lineHeight: 19,
      fontFamily: "var(--font-mono), 'JetBrains Mono', 'Cascadia Code', Consolas, monospace",
      scrollBeyondLastLine: false,
      overviewRulerLanes: 3,
      minimap: {
        enabled: showMinimap,
        showSlider: 'always',
      },
    });
    diffEditor.setModel({ original: originalModel, modified: modifiedModel });
    diffEditorRef.current = diffEditor;

    const modEditor = diffEditor.getModifiedEditor();
    diffDecorationsRef.current = modEditor.createDecorationsCollection([]);

    const modSub = modEditor.onDidChangeModelContent(() => {
      if (isApplyingExternalValueRef.current) return;
      onChangeContentRef.current(modEditor.getValue());
    });

    const cursorSub = modEditor.onDidChangeCursorPosition((e) => {
      if (isApplyingExternalCursorRef.current) return;
      if (e.position?.lineNumber) {
        onCursorLineChangeRef.current(e.position.lineNumber);
      }
    });

    modEditor.addCommand(monaco.KeyMod.CtrlCmd | monaco.KeyCode.KeyS, () => {
      onSaveRef.current(modEditor.getValue());
    });

    return () => {
      modSub.dispose();
      cursorSub.dispose();
      diffDecorationsRef.current?.clear();
      diffDecorationsRef.current = null;
      diffEditor.dispose();
      originalModel.dispose();
      modifiedModel.dispose();
      diffEditorRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [diffMode, Boolean(activeFile)]);

  // 3. Synchronize content + language when active file or content updates externally
  useEffect(() => {
    if (!diffMode && codeEditorRef.current) {
      const model = codeEditorRef.current.getModel();
      if (model) {
        if (model.getLanguageId() !== languageId) {
          monaco.editor.setModelLanguage(model, languageId);
        }
        if (model.getValue() !== content) {
          isApplyingExternalValueRef.current = true;
          isApplyingExternalCursorRef.current = true;
          try {
            model.setValue(content);
          } finally {
            isApplyingExternalValueRef.current = false;
            isApplyingExternalCursorRef.current = false;
          }
        }
      }
    } else if (diffMode && diffEditorRef.current) {
      const models = diffEditorRef.current.getModel();
      if (models?.original && models?.modified) {
        if (models.original.getLanguageId() !== languageId) {
          monaco.editor.setModelLanguage(models.original, languageId);
        }
        if (models.modified.getLanguageId() !== languageId) {
          monaco.editor.setModelLanguage(models.modified, languageId);
        }
        const targetOrig = rawContent || content;
        if (models.original.getValue() !== targetOrig) {
          models.original.setValue(targetOrig);
        }
        if (models.modified.getValue() !== content) {
          isApplyingExternalValueRef.current = true;
          isApplyingExternalCursorRef.current = true;
          try {
            models.modified.setValue(content);
          } finally {
            isApplyingExternalValueRef.current = false;
            isApplyingExternalCursorRef.current = false;
          }
        }
      }
    }
  }, [diffMode, content, rawContent, languageId, filePath]);

  // 4. Toggle Minimap live without recreating editor
  useEffect(() => {
    codeEditorRef.current?.updateOptions({
      minimap: { enabled: showMinimap, showSlider: 'always', side: 'right', renderCharacters: true },
    });
    diffEditorRef.current?.updateOptions({
      minimap: { enabled: showMinimap, showSlider: 'always' },
    });
  }, [showMinimap]);

  // 5. Find matches inside active Monaco model + compute match ranges
  useEffect(() => {
    const targetEditor = diffMode
      ? diffEditorRef.current?.getModifiedEditor()
      : codeEditorRef.current;
    const model = targetEditor?.getModel();
    const q = findTerm.trim();
    if (!model || !q) {
      setMatchRanges([]);
      setActiveMatchIdx(0);
      return;
    }
    const found = model.findMatches(q, false, false, false, null, false, 500);
    const ranges = found.map((m) => m.range);
    setMatchRanges(ranges);
    setActiveMatchIdx(0);
  }, [findTerm, content, filePath, diffMode]);

  // 6. Apply Authoritative Selected-File AST Markers + Minimap Line Emphasis Decorations!
  useEffect(() => {
    const targetEditor = diffMode
      ? diffEditorRef.current?.getModifiedEditor()
      : codeEditorRef.current;
    const decCollection = diffMode ? diffDecorationsRef.current : decorationsRef.current;
    const model = targetEditor?.getModel();
    if (!targetEditor || !model || !decCollection) return;

    const lineCount = Math.max(1, model.getLineCount());
    const clampedFocusLine = Math.min(Math.max(1, focusedFileLine || 1), lineCount);

    // 6a. Set Monaco Markers strictly for THIS selected file's AST errors
    const markers: monaco.editor.IMarkerData[] = selectedFileDiagnostics.map((d) => {
      const ln = Math.min(Math.max(1, Number(d.line) || 1), lineCount);
      const col = Math.max(1, Number(d.column) || 1);
      const lineLen = model.getLineLength(ln) + 1;
      const startCol = Math.min(col, lineLen);
      const endCol = Math.min(Math.max(startCol + 1, lineLen), lineLen);
      return {
        severity:
          (d.category || '').toLowerCase() === 'warning'
            ? monaco.MarkerSeverity.Warning
            : monaco.MarkerSeverity.Error,
        code: formatDiagCode(d.code),
        source: 'Rehydrate AST (Selected File)',
        message: d.message,
        startLineNumber: ln,
        startColumn: startCol,
        endLineNumber: ln,
        endColumn: endCol,
      };
    });
    monaco.editor.setModelMarkers(model, 'rehydrate-ast', markers);

    // 6b. Build Minimap + OverviewRuler + Line Emphasis Decorations
    const decs: monaco.editor.IModelDeltaDecoration[] = [];

    // Correlated OCR -> Markdown -> VFS Active Line (bright emerald #00ff9d)
    decs.push({
      range: new monaco.Range(clampedFocusLine, 1, clampedFocusLine, 1),
      options: {
        isWholeLine: true,
        className: 'monaco-correlated-line-bg',
        glyphMarginClassName: 'monaco-correlated-glyph',
        glyphMarginHoverMessage: {
          value: `**OCR ↔ Markdown Correlated Line**\n\nPart ${activePartNumber} · Gutter \`G${resolvedGutterLine}\` · Bundle \`L${resolvedBundleLine}\`${resolvedFrameId ? ` · Frame \`${resolvedFrameId}\`` : ''}`,
        },
        minimap: {
          color: '#00ff9d',
          position: monaco.editor.MinimapPosition.Inline,
        },
        overviewRuler: {
          color: '#00ff9d',
          position: monaco.editor.OverviewRulerLane.Full,
        },
      },
    });

    // Selected-File AST Error Lines (crimson #f85149 on Minimap + Gutter)
    const diagByLine = new Map<number, CompilerDiagnostic[]>();
    for (const d of selectedFileDiagnostics) {
      const ln = Math.min(Math.max(1, Number(d.line) || 1), lineCount);
      const list = diagByLine.get(ln) || [];
      list.push(d);
      diagByLine.set(ln, list);
    }
    for (const [ln, diags] of diagByLine.entries()) {
      const mdLines = diags
        .map((d) => `- **[${formatDiagCode(d.code)}]** Ln ${d.line}:${d.column} — ${d.message}`)
        .join('\n');
      decs.push({
        range: new monaco.Range(ln, 1, ln, 1),
        options: {
          isWholeLine: true,
          className: 'monaco-ast-error-line-bg',
          glyphMarginClassName: 'monaco-ast-error-glyph',
          glyphMarginHoverMessage: { value: `**Selected-File AST Error (${diags.length})**\n\n${mdLines}` },
          minimap: {
            color: '#f85149',
            position: monaco.editor.MinimapPosition.Inline,
          },
          overviewRuler: {
            color: '#f85149',
            position: monaco.editor.OverviewRulerLane.Right,
          },
        },
      });
    }

    // OCR Auto-Healed / Diff Lines (amber #f59e0b on Minimap)
    for (const ln of healedLineNumbers) {
      if (ln < 1 || ln > lineCount) continue;
      decs.push({
        range: new monaco.Range(ln, 1, ln, 1),
        options: {
          isWholeLine: true,
          linesDecorationsClassName: 'monaco-healed-line-bar',
          minimap: {
            color: '#f59e0b',
            position: monaco.editor.MinimapPosition.Inline,
          },
          overviewRuler: {
            color: '#f59e0b',
            position: monaco.editor.OverviewRulerLane.Center,
          },
        },
      });
    }

    // Find Matches (gold #eab308 on Minimap + inline highlights)
    matchRanges.forEach((range, idx) => {
      if (range.startLineNumber < 1 || range.startLineNumber > lineCount) return;
      const isCurrent = idx === activeMatchIdx;
      decs.push({
        range,
        options: {
          inlineClassName: isCurrent ? 'monaco-search-match-active' : 'monaco-search-match-highlight',
          minimap: {
            color: isCurrent ? '#fde047' : '#eab308',
            position: monaco.editor.MinimapPosition.Inline,
          },
          overviewRuler: {
            color: '#eab308',
            position: monaco.editor.OverviewRulerLane.Left,
          },
        },
      });
    });

    decCollection.set(decs);
  }, [
    diffMode,
    focusedFileLine,
    activePartNumber,
    resolvedGutterLine,
    resolvedBundleLine,
    resolvedFrameId,
    selectedFileDiagnostics,
    healedLineNumbers,
    matchRanges,
    activeMatchIdx,
    content,
    filePath,
  ]);

  // 7. Smoothly scroll & position Monaco when external OCR / Explorer / Tree correlation updates focusedFileLine
  useEffect(() => {
    const targetEditor = diffMode
      ? diffEditorRef.current?.getModifiedEditor()
      : codeEditorRef.current;
    const model = targetEditor?.getModel();
    if (!targetEditor || !model || !focusedFileLine) return;

    const clamped = Math.min(Math.max(1, focusedFileLine), Math.max(1, model.getLineCount()));
    const currentPos = targetEditor.getPosition();
    if (!currentPos || currentPos.lineNumber !== clamped) {
      isApplyingExternalCursorRef.current = true;
      try {
        targetEditor.setPosition({ lineNumber: clamped, column: 1 });
      } finally {
        isApplyingExternalCursorRef.current = false;
      }
    }
    targetEditor.revealLineInCenterIfOutsideViewport(clamped, monaco.editor.ScrollType.Smooth);
  }, [focusedFileLine, syncScrollToken, filePath, diffMode]);

  const jumpToMatch = useCallback(
    (nextIdx: number) => {
      if (matchRanges.length === 0) return;
      const wrapped = ((nextIdx % matchRanges.length) + matchRanges.length) % matchRanges.length;
      setActiveMatchIdx(wrapped);
      const range = matchRanges[wrapped];
      const targetEditor = diffMode
        ? diffEditorRef.current?.getModifiedEditor()
        : codeEditorRef.current;
      if (targetEditor && range) {
        targetEditor.revealRangeInCenter(range, monaco.editor.ScrollType.Smooth);
        isApplyingExternalCursorRef.current = true;
        try {
          targetEditor.setSelection(range);
        } finally {
          isApplyingExternalCursorRef.current = false;
        }
        onCursorLineChangeRef.current(range.startLineNumber);
      }
    },
    [matchRanges, diffMode]
  );

  const jumpToDiagnostic = useCallback(
    (diag: CompilerDiagnostic) => {
      const ln = Math.max(1, Number(diag.line) || 1);
      const col = Math.max(1, Number(diag.column) || 1);
      const targetEditor = diffMode
        ? diffEditorRef.current?.getModifiedEditor()
        : codeEditorRef.current;
      if (targetEditor) {
        targetEditor.revealLineInCenter(ln, monaco.editor.ScrollType.Smooth);
        isApplyingExternalCursorRef.current = true;
        try {
          targetEditor.setPosition({ lineNumber: ln, column: col });
          targetEditor.focus();
        } finally {
          isApplyingExternalCursorRef.current = false;
        }
      }
      onCursorLineChangeRef.current(ln);
    },
    [diffMode]
  );

  if (!activeFile) {
    return (
      <div className="monaco-sandbox-shell monaco-empty-shell" data-testid="monaco-vfs-editor">
        <div className="monaco-empty-state">
          <Code2 size={24} color="#38bdf8" style={{ opacity: 0.7 }} />
          <div>Select a file from the VFS Branch Hierarchy to inspect in Monaco Editor.</div>
        </div>
      </div>
    );
  }

  return (
    <div className="monaco-sandbox-shell" data-testid="monaco-vfs-editor">
      {/* Header matching the Analyzer Workbench Reference (path, saved pill, find bar, Map, Diff View, Save) */}
      <div className="monaco-sandbox-header">
        <div className="monaco-header-row monaco-header-top">
          <div className="monaco-file-title-group">
            <Code2 size={14} color="#38bdf8" style={{ flexShrink: 0 }} />
            <span className="monaco-file-path" title={filePath} data-testid="monaco-active-file-path">
              {filePath}
            </span>
            {isDirty ? (
              <span className="monaco-save-pill dirty" data-testid="monaco-save-status">
                ● Modified
              </span>
            ) : (
              <span className="monaco-save-pill saved" data-testid="monaco-save-status">
                <Check size={10} />
                <span>Saved</span>
              </span>
            )}
            <span
              className={`monaco-parse-pill ${parsed100Pct ? 'ok' : 'partial'}`}
              data-testid="monaco-parse-status-pill"
              title={
                parsed100Pct
                  ? '100% parsed from bundle markdown (lines, size, chars & tags matched) — any AST errors below are isolated to this file.'
                  : `Partial parse variance: ${varianceKinds.join(', ') || 'metadata mismatch'}`
              }
            >
              {parsed100Pct ? '100% Parsed' : `Partial (${varianceKinds.join('/') || 'var'})`}
            </span>
          </div>

          <div className="monaco-header-meta-right">
            <span
              className={`monaco-isolated-ast-pill ${selectedFileDiagnostics.length > 0 ? 'has-errors' : 'clean'}`}
              data-testid="monaco-selected-file-ast-badge"
              onClick={() => setAstDockExpanded((v) => !v)}
              title="AST errors strictly isolated to this selected file only"
            >
              {isLoadingFileAst ? (
                <RotateCw size={10} className="spin" />
              ) : selectedFileDiagnostics.length > 0 ? (
                <XCircle size={10} />
              ) : (
                <CheckCircle2 size={10} />
              )}
              <span>
                File AST: {selectedFileDiagnostics.length}
              </span>
            </span>
            <span className="monaco-corr-badge" title="Correlated OCR line highlighted in green on the Minimap">
              P{activePartNumber}·G{resolvedGutterLine} ⇄ F{focusedFileLine}
            </span>
          </div>
        </div>

        <div className="monaco-header-row monaco-header-controls">
          {/* Inline Find Pill with 1/N ∧ ∨ × */}
          <div className={`monaco-find-widget-pill ${findTerm.trim() ? 'active' : ''}`} data-testid="monaco-find-bar">
            <Search size={11} color="#eab308" style={{ flexShrink: 0 }} />
            <input
              type="text"
              className="monaco-find-input"
              placeholder="Find in file..."
              value={findTerm}
              onChange={(e) => setFindTerm(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  e.preventDefault();
                  jumpToMatch(e.shiftKey ? activeMatchIdx - 1 : activeMatchIdx + 1);
                } else if (e.key === 'Escape') {
                  setFindTerm('');
                }
              }}
              data-testid="monaco-find-input"
            />
            {findTerm.trim() && (
              <>
                <span className="monaco-find-counter" data-testid="monaco-find-counter">
                  {matchRanges.length > 0 ? `${activeMatchIdx + 1}/${matchRanges.length}` : '0/0'}
                </span>
                <button
                  type="button"
                  className="monaco-find-nav-btn"
                  onClick={() => jumpToMatch(activeMatchIdx - 1)}
                  disabled={matchRanges.length === 0}
                  title="Previous match (Shift+Enter)"
                  data-testid="monaco-find-prev"
                >
                  <ChevronUp size={11} />
                </button>
                <button
                  type="button"
                  className="monaco-find-nav-btn"
                  onClick={() => jumpToMatch(activeMatchIdx + 1)}
                  disabled={matchRanges.length === 0}
                  title="Next match (Enter)"
                  data-testid="monaco-find-next"
                >
                  <ChevronDown size={11} />
                </button>
                <button
                  type="button"
                  className="monaco-find-nav-btn"
                  onClick={() => setFindTerm('')}
                  title="Clear search"
                >
                  <X size={11} />
                </button>
              </>
            )}
          </div>

          <button
            type="button"
            className={`monaco-ctrl-btn map-btn ${showMinimap ? 'active' : ''}`}
            onClick={() => setShowMinimap((v) => !v)}
            data-testid="monaco-toggle-minimap-btn"
            title="Toggle Monaco Minimap line emphasis (Green: OCR correlated line · Red: File AST errors · Amber: Healed · Gold: Search matches)"
          >
            <MapIcon size={12} />
            <span>Map</span>
          </button>

          <button
            type="button"
            className={`monaco-ctrl-btn diff-btn ${diffMode ? 'active' : ''}`}
            onClick={() => onToggleDiffMode(!diffMode)}
            data-testid="monaco-toggle-diff-btn"
            title={hasDiff ? 'Compare Raw OCR Markdown vs Auto-Healed VFS in Monaco Diff Editor' : 'Open side-by-side Monaco Diff View'}
          >
            <GitCompare size={12} />
            <span>Diff View</span>
            {hasDiff && <span className="monaco-diff-dot" />}
          </button>

          {onInspectSourceGutter && (
            <button
              type="button"
              className="monaco-ctrl-btn ocr-btn"
              onClick={() =>
                onInspectSourceGutter(
                  resolvedFrameId,
                  resolvedGutterLine,
                  `${filePath}:${focusedFileLine}`
                )
              }
              data-testid="monaco-jump-ocr-gutter-btn"
              title={`Jump to exact source OCR image gutter line G${resolvedGutterLine}`}
            >
              <ScanLine size={12} />
              <span>G{resolvedGutterLine}</span>
            </button>
          )}

          <button
            type="button"
            className={`monaco-ctrl-btn save-btn ${isDirty ? 'dirty' : ''}`}
            onClick={() => onSave()}
            disabled={isSaving}
            data-testid="monaco-save-btn"
            title="Save file to VFS & re-run incremental AST check (Ctrl+S)"
          >
            {isSaving ? <RotateCw size={12} className="spin" /> : <Save size={12} />}
          </button>

          {/* Minimap color legend */}
          {showMinimap && (
            <div className="monaco-minimap-legend" title="Minimap line emphasis colors">
              <span className="mm-dot emerald">OCR</span>
              <span className="mm-dot crimson">AST</span>
              {healedLineNumbers.length > 0 && <span className="mm-dot amber">Fix</span>}
              {matchRanges.length > 0 && <span className="mm-dot gold">Find</span>}
            </div>
          )}
        </div>
      </div>

      {/* Real Monaco Editor or DiffEditor Surface */}
      <div className="monaco-editor-viewport">
        {diffMode ? (
          <div
            ref={diffHostRef}
            className="monaco-editor-host"
            data-testid="monaco-diff-editor-host"
          />
        ) : (
          <div
            ref={editorHostRef}
            className="monaco-editor-host"
            data-testid="monaco-code-editor-host"
          />
        )}
      </div>

      {/* Isolated Selected-File AST Diagnostics Dock (Strictly ONLY this file's AST errors) */}
      <div
        className={`monaco-selected-file-ast-dock ${astDockExpanded ? 'expanded' : 'collapsed'}`}
        data-testid="monaco-selected-file-ast-dock"
      >
        <div
          className="monaco-ast-dock-header"
          onClick={() => setAstDockExpanded((v) => !v)}
        >
          <div className="monaco-ast-dock-title">
            <Terminal
              size={12}
              color={selectedFileDiagnostics.length > 0 ? '#f87171' : '#34d399'}
            />
            <span>
              Selected-File AST Parsing ({selectedFileDiagnostics.length})
            </span>
            <span className="monaco-ast-dock-scope-note">
              {parsed100Pct
                ? '100% parsed from bundle MD — AST errors below are isolated strictly to this file'
                : 'File has bundle parse variance — inspect OCR gutter alongside AST errors'}
            </span>
          </div>
          <button
            type="button"
            className="monaco-ast-dock-toggle"
            aria-label={astDockExpanded ? 'Collapse selected-file AST dock' : 'Expand selected-file AST dock'}
          >
            {astDockExpanded ? <ChevronDown size={12} /> : <ChevronUp size={12} />}
          </button>
        </div>

        {astDockExpanded && (
          <div className="monaco-ast-dock-body">
            {selectedFileDiagnostics.length === 0 ? (
              <div className="monaco-ast-dock-clean" data-testid="monaco-selected-file-ast-clean">
                <CheckCircle2 size={13} color="#34d399" />
                <span>
                  Zero AST parsing errors for <code>{filePath.split('/').pop()}</code>
                  {parsed100Pct ? ' (100% bundle-parsed & AST-valid)' : ''}.
                </span>
              </div>
            ) : (
              selectedFileDiagnostics.map((diag, idx) => {
                const codeLabel = formatDiagCode(diag.code);
                const gutterLn =
                  (diag as unknown as { image_gutter_line?: number }).image_gutter_line ||
                  diag.global_md_line;
                return (
                  <div
                    key={`${diag.file}-${diag.line}-${diag.column}-${diag.code}-${idx}`}
                    className="monaco-ast-dock-row"
                    data-testid="monaco-selected-file-ast-row"
                    onClick={() => jumpToDiagnostic(diag)}
                  >
                    <AlertTriangle size={12} color="#f87171" style={{ flexShrink: 0 }} />
                    <span className="monaco-ast-code">{codeLabel}</span>
                    <span className="monaco-ast-loc">
                      Ln {diag.line}:{diag.column}
                    </span>
                    <span className="monaco-ast-msg" title={diag.message}>
                      {diag.message}
                    </span>
                    {onInspectSourceGutter && gutterLn > 0 && (
                      <button
                        type="button"
                        className="monaco-ast-gutter-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          onInspectSourceGutter(
                            diag.frame_id || resolvedFrameId,
                            gutterLn,
                            `${codeLabel} ${filePath}:${diag.line}`
                          );
                        }}
                        title={`Inspect source OCR frame at Gutter L${gutterLn}`}
                      >
                        G{gutterLn}
                      </button>
                    )}
                  </div>
                );
              })
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default MonacoSandboxEditor;
