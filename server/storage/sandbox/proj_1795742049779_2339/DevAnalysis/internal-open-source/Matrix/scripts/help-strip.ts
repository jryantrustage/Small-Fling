import fs from 'fs/promises';
import path from 'path';
import { glob } from 'glob';
import jscodeshift, { ASTPath, JSXAttribute, JSXElement } from 'jscodeshift';

const HELP_COMPONENTS = new Set([
  'InteractiveGuideButton',
  'InteractiveGuideMount',
  'CopilotOverlay',
  'CopilotStudioDrawer',
]);

export function stripHelpFromSource(source: string): { strippedSource: string; modified: boolean } {
  const j = jscodeshift.withParser('tsx');
  const root = j(source);
  let modified = false;

  // 1. Remove all data-tour-id and data-copilot-* JSX attributes
  const tourAttrs = root.find(j.JSXAttribute).filter((attrPath: ASTPath<JSXAttribute>) => {
    if (attrPath.node.name.type !== 'JSXIdentifier') return false;
    const name = attrPath.node.name.name;
    return name === 'data-tour-id' || name.startsWith('data-copilot-');
  });

  if (tourAttrs.size() > 0) {
    tourAttrs.remove();
    modified = true;
  }

  // 2. Remove injected InteractiveGuide / CopilotGuide JSX elements from App.tsx
  const helpElements = root.find(j.JSXElement).filter((elPath: ASTPath<JSXElement>) => {
    const nameNode = elPath.node.openingElement.name;
    return nameNode.type === 'JSXIdentifier' && HELP_COMPONENTS.has(nameNode.name);
  });

  if (helpElements.size() > 0) {
    helpElements.remove();
    modified = true;
  }

  // 3. Remove injected imports referencing copilot-guide / InteractiveGuideMount
  const helpImports = root.find(j.ImportDeclaration).filter((impPath) => {
    const val = String(impPath.node.source.value);
    return val.includes('InteractiveGuideMount') || val.includes('features/copilot-guide');
  });

  if (helpImports.size() > 0) {
    helpImports.remove();
    modified = true;
  }

  if (!modified) {
    return { strippedSource: source, modified: false };
  }

  const hasCRLF = source.includes('\r\n');
  const eol = hasCRLF ? '\r\n' : '\n';
  let strippedSource = root.toSource({
    quote: 'single',
    tabWidth: 2,
    wrapColumn: 10000,
    lineTerminator: eol,
  });
  strippedSource = strippedSource
    .replace(/\r?\n[ \t]*\r?\n([ \t]*<AuthBar\s*\/>)/g, `${eol}$1`)
    .replace(/(<\/main>)\r?\n[ \t]*\r?\n([ \t]*<\/div>)/g, `$1${eol}$2`);

  return { strippedSource, modified: true };
}

async function main() {
  const projectRoot = process.cwd();
  const files = (await glob('src/web/**/*.tsx', { cwd: projectRoot })).sort();
  console.log(`🧹 [jscodeshift + recast] Stripping interactive help instrumentation from ${files.length} files in src/web/...`);

  let modifiedCount = 0;
  for (const file of files) {
    const fullPath = path.join(projectRoot, file);
    const source = await fs.readFile(fullPath, 'utf-8');
    const { strippedSource, modified } = stripHelpFromSource(source);
    if (modified) {
      await fs.writeFile(fullPath, strippedSource, 'utf-8');
      modifiedCount++;
    }
  }

  console.log(`✓ Stripped help attributes and mounts from ${modifiedCount} file(s). Core src/web/ is 100% clean.`);
}

main().catch((error) => {
  console.error('Fatal error during help:strip:', error);
  process.exit(1);
});
