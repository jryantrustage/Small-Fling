import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import DocumentService from '#src/services/DocumentService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const P = {
    CONTENT: Paths.Documents.Content.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

router.get<{ appId: string; documentId: string }>(P.CONTENT, async (req, res) => {
    const { appId, documentId } = req.params;
    const content = await DocumentService.getDocumentContent(appId, documentId);
    res
        .status(HttpStatusCodes.OK)
        .type('application/pdf')
        .set('Content-Disposition', 'inline;filename=mockDocument.pdf')
        .send(content);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
