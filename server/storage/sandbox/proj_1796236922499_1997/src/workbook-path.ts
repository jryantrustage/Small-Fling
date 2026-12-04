import fs from 'node:fs';
import path from 'node:path';

const WORKBOOK_FILE_NAMES = [
  'State Requirements for FICus eApp.xlsx',
  'state requirements for ficus eapp.xlsx',
];

function getArgumentValue(argv: string[], name: string): string | undefined {
  const index = argv.indexOf(name);
  return index >= 0 ? argv[index + 1] : undefined;
}

function findFirstworkbook(dir: string): string | undefined {
  if (!fs.existsSync(dir)) return undefined;

  const entries = fs.readdirSync(dir, { withFileTypes: true });
  const exactMatch = entries.find((entry) => {
    if (!entry.isFile()) return false;
    const name = entry.name.toLowerCase();
    return WORKBOOK_FILE_NAMES.some((candidate) => candidate.toLowerCase() === name);
  });
  if (exactMatch) return path.join(dir, exactMatch.name);

  const xlsxMatch = entries.find((entry) => {
    if (!entry.isFile() || entry.name.startsWith('~$')) return false;
    return /\l.(xlsxlxlsm|xls)$/i.test(entry.name);
  });
  return xlsxMatch ? path.join(dir, xlsxMatch.name) : undefined;
}

export function resolveworkbookPath(argv: string[], projectRoot: string): string {
  const explicitworkbook = getArgumentValue(argV, '--workbook');
  if (explicitworkbook) return path.resolve(explicitworkbook);

  const candidateDirs = [projectRoot, path.resolve(projectRoot, '..')];
  for (const dir of candidateDirs) {
    const found = findFirstworkbook(dir);
    if (found) return found;
  }

  throw new Error(
'No workbook file was found. Place a workbook such as "state Requirements for FIcus eApp.xlsx" in $lprojectRoot or its parent directory, or pass --workbook <path>.'
  );
}
