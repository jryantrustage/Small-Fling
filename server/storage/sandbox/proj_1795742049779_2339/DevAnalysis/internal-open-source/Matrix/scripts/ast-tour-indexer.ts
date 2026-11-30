import fs from 'fs/promises';
import path from 'path';
import { glob } from 'glob';
import jscodeshift, {
  ASTPath,
  JSXAttribute,
  JSXElement,
  JSXIdentifier,
  JSXMemberExpression,
  JSXOpeningElement,
  JSXSpreadAttribute,
} from 'jscodeshift';
import * as recast from 'recast';

export interface DisabledCondition {
  expression: string;
  reason: string;
  dependsOn: string[];
}

export interface InteractiveElement {
  id: string;
  selector: string;
  componentName: string;
  elementType: 'button' | 'input' | 'select' | 'textarea' | 'a' | 'custom';
  label: string;
  interactionType: 'click' | 'input' | 'select' | 'check' | 'submit';
  sourcePath: string;
  filePath: string;
  disabledCondition?: DisabledCondition;
  ariaLabel?: string;
  testId?: string;
}

export interface TourManifest {
  version: string;
  generated: string;
  elements: InteractiveElement[];
}

const INTERACTIVE_TAGS = new Set(['button', 'input', 'select', 'textarea', 'a']);
const INTERACTIVE_HANDLERS = new Set(['onClick', 'onChange', 'onSubmit', 'onMouseDown']);

function getJsxTagName(nameNode: JSXOpeningElement['name']): string {
  if (nameNode.type === 'JSXIdentifier') {
    return nameNode.name;
  }
  if (nameNode.type === 'JSXMemberExpression') {
    const member = nameNode as JSXMemberExpression;
    const obj = member.object.type === 'JSXIdentifier' ? member.object.name : 'Component';
    const prop = member.property.type === 'JSXIdentifier' ? member.property.name : 'Element';
    return `${obj}.${prop}`;
  }
  return 'element';
}

function getEnclosingComponentName(elementPath: ASTPath<JSXOpeningElement>, fallbackFileName: string): string {
  let current: ASTPath<any> | null = elementPath.parentPath;
  while (current) {
    const node = current.node;
    if (node.type === 'FunctionDeclaration' && node.id?.name && /^[A-Z]/.test(node.id.name)) {
      return node.id.name;
    }
    if (
      node.type === 'VariableDeclarator' &&
      node.id?.type === 'Identifier' &&
      /^[A-Z]/.test(node.id.name)
    ) {
      return node.id.name;
    }
    current = current.parentPath;
  }
  return fallbackFileName;
}

function getStringAttrValue(attr: JSXAttribute | JSXSpreadAttribute | undefined): string | null {
  if (!attr || attr.type !== 'JSXAttribute' || !attr.value) return null;
  if (attr.value.type === 'StringLiteral' || (attr.value as any).type === 'Literal') {
    return String((attr.value as any).value || '').trim();
  }
  if (attr.value.type === 'JSXExpressionContainer') {
    const expr = attr.value.expression;
    if (expr.type === 'StringLiteral' || (expr as any).type === 'Literal') {
      return String((expr as any).value || '').trim();
    }
    if (expr.type === 'TemplateLiteral' && expr.quasis.length > 0) {
      const joined = expr.quasis.map((q) => q.value.cooked || q.value.raw).join(' ').trim();
      if (joined) return joined;
    }
    if (expr.type === 'ConditionalExpression') {
      if (expr.consequent.type === 'StringLiteral') return expr.consequent.value.trim();
      if (expr.alternate.type === 'StringLiteral') return expr.alternate.value.trim();
    }
  }
  return null;
}

function extractTextFromJsxChildren(parentElement: JSXElement | undefined): string {
  if (!parentElement || !parentElement.children) return '';
  const parts: string[] = [];
  const visit = (children: any[]) => {
    for (const child of children) {
      if (child.type === 'JSXText') {
        const cleaned = child.value.replace(/\s+/g, ' ').trim();
        if (cleaned) parts.push(cleaned);
      } else if (child.type === 'JSXElement' && child.children) {
        visit(child.children);
      } else if (child.type === 'JSXExpressionContainer') {
        const expr = child.expression;
        if (expr.type === 'ConditionalExpression') {
          if (expr.consequent.type === 'StringLiteral') parts.push(expr.consequent.value);
          else if (expr.alternate.type === 'StringLiteral') parts.push(expr.alternate.value);
        }
      }
    }
  };
  visit(parentElement.children);
  return parts.join(' ').trim();
}

function extractParentLabelText(elementPath: ASTPath<JSXOpeningElement>): string {
  let current: ASTPath<any> | null = elementPath.parentPath;
  while (current) {
    const node = current.node;
    if (
      node.type === 'JSXElement' &&
      node.openingElement?.name?.type === 'JSXIdentifier' &&
      node.openingElement.name.name === 'label'
    ) {
      return extractTextFromJsxChildren(node);
    }
    current = current.parentPath;
  }
  return '';
}

function extractDisabledCondition(
  j: jscodeshift.JSCodeshift,
  source: string,
  opening: JSXOpeningElement
): DisabledCondition | undefined {
  const attrs = opening.attributes ?? [];
  const disabledAttr = attrs.find(
    (a): a is JSXAttribute => a.type === 'JSXAttribute' && a.name.type === 'JSXIdentifier' && a.name.name === 'disabled'
  );
  if (!disabledAttr || !disabledAttr.value) return undefined;

  if (disabledAttr.value.type === 'JSXExpressionContainer') {
    const expr = disabledAttr.value.expression as any;
    if (expr.type === 'JSXEmptyExpression') return undefined;
    const expressionCode =
      typeof expr.start === 'number' && typeof expr.end === 'number'
        ? source.slice(expr.start, expr.end).replace(/\s+/g, ' ').trim()
        : recast.prettyPrint(expr, { tabWidth: 2 }).code.replace(/\s+/g, ' ').trim();
    const identifiers = new Set<string>();
    j(expr)
      .find(j.Identifier)
      .forEach((idPath) => {
        if (idPath.node.name && !['Boolean', 'String', 'Number', 'Object', 'Array'].includes(idPath.node.name)) {
          identifiers.add(idPath.node.name);
        }
      });
    return {
      expression: expressionCode,
      reason: `Disabled when: ${expressionCode}`,
      dependsOn: [...identifiers].slice(0, 8),
    };
  }
  return undefined;
}

function findAttr(opening: JSXOpeningElement, name: string): JSXAttribute | undefined {
  return (opening.attributes ?? []).find(
    (a): a is JSXAttribute => a.type === 'JSXAttribute' && a.name.type === 'JSXIdentifier' && a.name.name === name
  );
}

function hasInteractiveHandler(opening: JSXOpeningElement): boolean {
  return (opening.attributes ?? []).some(
    (a) => a.type === 'JSXAttribute' && a.name.type === 'JSXIdentifier' && INTERACTIVE_HANDLERS.has(a.name.name)
  );
}

function getHandlerSummary(source: string, opening: JSXOpeningElement): string {
  for (const handlerName of ['onClick', 'onChange', 'onSubmit']) {
    const attr = findAttr(opening, handlerName);
    if (attr?.value?.type === 'JSXExpressionContainer' && attr.value.expression.type !== 'JSXEmptyExpression') {
      const expr = attr.value.expression as any;
      if (typeof expr.start === 'number' && typeof expr.end === 'number') {
        return source.slice(expr.start, expr.end).replace(/\s+/g, ' ').trim();
      }
      return recast.prettyPrint(expr, { tabWidth: 2 }).code.replace(/\s+/g, ' ').trim();
    }
  }
  return '';
}

function sanitizeSegment(raw: string): string {
  const cleaned = raw
    .toLowerCase()
    .replace(/\s+/g, '-')
    .replace(/[^a-z0-9-]/g, '')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    .substring(0, 24);
  return cleaned || 'control';
}

function inferElementType(tagName: string): InteractiveElement['elementType'] {
  const lower = tagName.toLowerCase();
  if (lower === 'button') return 'button';
  if (lower === 'input') return 'input';
  if (lower === 'select') return 'select';
  if (lower === 'textarea') return 'textarea';
  if (lower === 'a') return 'a';
  return 'custom';
}

function inferInteractionType(
  tagName: string,
  opening: JSXOpeningElement
): InteractiveElement['interactionType'] {
  const lower = tagName.toLowerCase();
  if (lower === 'select') return 'select';
  if (lower === 'textarea') return 'input';
  if (lower === 'input') {
    const inputType = getStringAttrValue(findAttr(opening, 'type'))?.toLowerCase() || 'text';
    if (inputType === 'checkbox' || inputType === 'radio') return 'check';
    return 'input';
  }
  if (findAttr(opening, 'type') && getStringAttrValue(findAttr(opening, 'type')) === 'submit') {
    return 'submit';
  }
  return 'click';
}

export function transformAndIndexFile(
  source: string,
  filePath: string,
  projectRoot: string,
  injectIntoSource: boolean
): { transformedSource: string; elements: InteractiveElement[]; modified: boolean } {
  const j = jscodeshift.withParser('tsx');
  const root = j(source);
  const fileName = path.basename(filePath, '.tsx');
  const relPath = path.relative(projectRoot, filePath).replace(/\\/g, '/');
  const elements: InteractiveElement[] = [];
  const usedIds = new Map<string, number>();
  let modified = false;

  root.find(j.JSXOpeningElement).forEach((elementPath: ASTPath<JSXOpeningElement>) => {
    const opening = elementPath.node;
    const tagName = getJsxTagName(opening.name);
    const lowerTag = tagName.toLowerCase();

    // Only instrument intrinsic HTML/SVG elements (lowercase tag names) so TypeScript custom component Props interfaces are never polluted
    if (!/^[a-z]/.test(tagName)) {
      return;
    }

    const roleVal = getStringAttrValue(findAttr(opening, 'role'));
    const isInteractiveTag = INTERACTIVE_TAGS.has(lowerTag);
    const isInteractiveRole = roleVal === 'button' || roleVal === 'tab';
    const hasHandler = hasInteractiveHandler(opening);

    if (!isInteractiveTag && !isInteractiveRole && !hasHandler) {
      return;
    }

    const componentName = getEnclosingComponentName(elementPath, fileName);
    const parentJsxElement =
      elementPath.parentPath?.node?.type === 'JSXElement'
        ? (elementPath.parentPath.node as JSXElement)
        : undefined;

    const ariaLabel = getStringAttrValue(findAttr(opening, 'aria-label')) || undefined;
    const titleText = getStringAttrValue(findAttr(opening, 'title')) || undefined;
    const placeholderText = getStringAttrValue(findAttr(opening, 'placeholder')) || undefined;
    const labelPropText = getStringAttrValue(findAttr(opening, 'label')) || undefined;
    const idAttrText = getStringAttrValue(findAttr(opening, 'id')) || undefined;
    const typeAttrText = getStringAttrValue(findAttr(opening, 'type')) || undefined;
    const childText = extractTextFromJsxChildren(parentJsxElement);
    const parentLabel = extractParentLabelText(elementPath);
    const handlerText = getHandlerSummary(source, opening);

    const rawLabel =
      ariaLabel ||
      titleText ||
      placeholderText ||
      labelPropText ||
      childText ||
      parentLabel ||
      idAttrText ||
      typeAttrText ||
      handlerText ||
      tagName;

    const cleanSlug = sanitizeSegment(rawLabel);
    const baseId = `${fileName}:${componentName}:${tagName}:${cleanSlug}`;
    const count = usedIds.get(baseId) ?? 0;
    usedIds.set(baseId, count + 1);
    const tourId = count === 0 ? baseId : `${baseId}-${count + 1}`;

    if (injectIntoSource) {
      const attrs = opening.attributes ?? [];
      const existingTourAttr = attrs.find(
        (a): a is JSXAttribute =>
          a.type === 'JSXAttribute' && a.name.type === 'JSXIdentifier' && a.name.name === 'data-tour-id'
      );
      if (existingTourAttr) {
        const currentVal = getStringAttrValue(existingTourAttr);
        if (currentVal !== tourId) {
          existingTourAttr.value = j.stringLiteral(tourId);
          modified = true;
        }
      } else {
        attrs.push(j.jsxAttribute(j.jsxIdentifier('data-tour-id'), j.stringLiteral(tourId)));
        opening.attributes = attrs;
        modified = true;
      }
    }

    const disabledCondition = extractDisabledCondition(j, source, opening);
    const displayLabel = (
      ariaLabel ||
      titleText ||
      placeholderText ||
      labelPropText ||
      childText ||
      parentLabel ||
      `${componentName} ${tagName}`
    )
      .replace(/\s+/g, ' ')
      .trim()
      .substring(0, 64);

    elements.push({
      id: tourId,
      selector: `[data-tour-id="${tourId}"]`,
      componentName,
      elementType: inferElementType(tagName),
      label: displayLabel || tourId,
      interactionType: inferInteractionType(tagName, opening),
      sourcePath: relPath,
      filePath,
      disabledCondition,
      ariaLabel,
      testId: tourId,
    });
  });

  // If this is src/web/App.tsx and injectIntoSource is enabled, also ensure InteractiveGuideMount is wired via AST
  if (injectIntoSource && relPath === 'src/web/App.tsx') {
    const appModified = injectInteractiveGuideMountIntoAppAst(j, root);
    if (appModified) modified = true;
  }

  const hasCRLF = source.includes('\r\n');
  let transformedSource = modified
    ? root.toSource({ quote: 'single', tabWidth: 2, wrapColumn: 10000, lineTerminator: hasCRLF ? '\r\n' : '\n' })
    : source;
  return { transformedSource, elements, modified };
}

function injectInteractiveGuideMountIntoAppAst(j: jscodeshift.JSCodeshift, root: jscodeshift.Collection<any>): boolean {
  let changed = false;

  // 1. Check if InteractiveGuideMount import already exists
  const hasImport =
    root
      .find(j.ImportDeclaration)
      .filter((imp) => String(imp.node.source.value).includes('InteractiveGuideMount'))
      .size() > 0;

  if (!hasImport) {
    const imports = root.find(j.ImportDeclaration);
    const importDecl = j.importDeclaration(
      [
        j.importSpecifier(j.identifier('InteractiveGuideButton')),
        j.importSpecifier(j.identifier('InteractiveGuideMount')),
      ],
      j.stringLiteral('../features/copilot-guide/InteractiveGuideMount')
    );
    if (imports.size() > 0) {
      imports.at(imports.size() - 1).insertAfter(importDecl);
      changed = true;
    }
  }

  // 2. Inject <InteractiveGuideButton /> inside <header className="app-header"> before <AuthBar />
  root.find(j.JSXElement).forEach((elPath) => {
    const opening = elPath.node.openingElement;
    if (opening.name.type === 'JSXIdentifier' && opening.name.name === 'header') {
      const classAttr = findAttr(opening, 'className');
      if (getStringAttrValue(classAttr)?.includes('app-header')) {
        const alreadyHasBtn = (elPath.node.children ?? []).some(
          (child: any) =>
            child.type === 'JSXElement' &&
            child.openingElement?.name?.type === 'JSXIdentifier' &&
            child.openingElement.name.name === 'InteractiveGuideButton'
        );
        if (!alreadyHasBtn) {
          const btnElement = j.jsxElement(
            j.jsxOpeningElement(j.jsxIdentifier('InteractiveGuideButton'), [], true),
            null,
            []
          );
          const children = elPath.node.children ?? [];
          const authBarIdx = children.findIndex(
            (c: any) =>
              c.type === 'JSXElement' &&
              c.openingElement?.name?.type === 'JSXIdentifier' &&
              c.openingElement.name.name === 'AuthBar'
          );
          if (authBarIdx >= 0) {
            children.splice(authBarIdx, 0, j.jsxText('\n        '), btnElement);
          } else {
            children.push(btnElement);
          }
          elPath.node.children = children;
          changed = true;
        }
      }
    }
  });

  // 3. Inject <InteractiveGuideMount /> at the end of <div className="app app-workbench">
  root.find(j.JSXElement).forEach((elPath) => {
    const opening = elPath.node.openingElement;
    if (opening.name.type === 'JSXIdentifier' && opening.name.name === 'div') {
      const classAttr = findAttr(opening, 'className');
      if (getStringAttrValue(classAttr)?.includes('app-workbench')) {
        const alreadyHasMount = (elPath.node.children ?? []).some(
          (child: any) =>
            child.type === 'JSXElement' &&
            child.openingElement?.name?.type === 'JSXIdentifier' &&
            child.openingElement.name.name === 'InteractiveGuideMount'
        );
        if (!alreadyHasMount) {
          const mountElement = j.jsxElement(
            j.jsxOpeningElement(j.jsxIdentifier('InteractiveGuideMount'), [], true),
            null,
            []
          );
          elPath.node.children = [...(elPath.node.children ?? []), j.jsxText('\n '), mountElement, j.jsxText('\n ')];
          changed = true;
        }
      }
    }
  });

  return changed;
}

async function generateManifest(
  elements: InteractiveElement[],
  outputPath: string
): Promise<void> {
  const manifest: TourManifest = {
    version: '2.0.0',
    generated: new Date().toISOString(),
    elements,
  };

  const typeUnion = elements.map((e) => `'${e.id}'`).join('\n  | ') || 'string';

  const entriesCode = elements
    .map((e) => {
      const disabledStr = e.disabledCondition
        ? `\n    disabledCondition: ${JSON.stringify(e.disabledCondition)},`
        : '';
      const ariaStr = e.ariaLabel ? `\n    ariaLabel: ${JSON.stringify(e.ariaLabel)},` : '';
      return `  '${e.id}': {
    id: '${e.id}',
    selector: '${e.selector}',
    sourcePath: '${e.sourcePath}',
    componentName: '${e.componentName}',
    elementType: '${e.elementType}',
    label: ${JSON.stringify(e.label)},
    interactionType: '${e.interactionType}',${disabledStr}${ariaStr}
    testId: '${e.id}',
  },`;
    })
    .join('\n');

  const code = `// AUTO-GENERATED by jscodeshift + recast AST indexer. Do not edit manually.
// Run \`npm run tour:ast-sync\` or \`npm run help:inject\` to regenerate.
/* eslint-disable */

import type { ElementMetadata } from '../types.js';

export type TourElementId =
  | ${typeUnion};

export const TOUR_ELEMENT_MANIFEST: Record<TourElementId, ElementMetadata> = {
${entriesCode}
};

export const MANIFEST_METADATA = ${JSON.stringify(manifest, null, 2)};
`;

  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, code, 'utf-8');
  console.log(`✓ Generated ${outputPath}`);
}

async function main() {
  const projectRoot = process.cwd();
  const shouldInject = !process.argv.includes('--manifest-only');
  const outputPath = path.join(
    projectRoot,
    'src',
    'features',
    'copilot-guide',
    'generated',
    'tourManifest.ts'
  );

  try {
    const files = (await glob('src/web/**/*.tsx', { cwd: projectRoot })).sort();
    console.log(`🔍 [jscodeshift + recast] Scanning ${files.length} .tsx files in src/web/...`);

    const allElements: InteractiveElement[] = [];
    let modifiedFiles = 0;

    for (const file of files) {
      const fullPath = path.join(projectRoot, file);
      const source = await fs.readFile(fullPath, 'utf-8');
      const { transformedSource, elements, modified } = transformAndIndexFile(
        source,
        fullPath,
        projectRoot,
        shouldInject
      );
      if (shouldInject && modified) {
        await fs.writeFile(fullPath, transformedSource, 'utf-8');
        modifiedFiles++;
      }
      allElements.push(...elements);
    }

    await generateManifest(allElements, outputPath);

    console.log(`\n✓ AST Tour Indexing & Injection complete!`);
    console.log(`  - Scanned: ${files.length} TSX files`);
    console.log(`  - Updated via Recast AST: ${modifiedFiles} files`);
    console.log(`  - Discovered & typed: ${allElements.length} interactive elements`);
    console.log(`  - Manifest saved to: ${outputPath}`);
  } catch (error) {
    console.error('Fatal error during AST tour indexing:', error);
    process.exit(1);
  }
}

main();
