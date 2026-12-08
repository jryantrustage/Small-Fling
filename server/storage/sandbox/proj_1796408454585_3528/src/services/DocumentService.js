import fs from 'node:fs/promises';
import path from 'node:path';
// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //
const RESPONSE_DIR = path.join(import.meta.dirname, '../responses/documents');
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
async function getDocumentContent(_appId, _documentId) {
    return fs.readFile(path.join(RESPONSE_DIR, 'mockDocument.pdf'));
}
// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //
export default {
    getDocumentContent,
};
