import fs from 'node:fs/promises';
import path from 'node:path';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/documents');

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

async function getDocumentContent(
    _appId: string,
    _documentId: string,
): Promise<Buffer> {
    return fs.readFile(path.join(RESPONSE_DIR, 'mockDocument.pdf'));
}

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default {
    getDocumentContent,
} as const;
