import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import type {
    SessionResponse,
    StartResponse,
    VoiceStatusResponse,
} from '#src/entities/VoiceSignature/index.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';
import VoiceSignatureService from '#src/services/VoiceSignatureService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const P = {
    START: Paths.VoiceSignatures.Start.PATH,
    SESSION: Paths.VoiceSignatures.Session.PATH,
    STATUS: Paths.VoiceSignatures.Status.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

router.post(P.START, async (_, res) => {
    const session: GeneralResponse<StartResponse> =
        await VoiceSignatureService.startSession();
    res.status(HttpStatusCodes.OK).json(session);
});

router.get(P.SESSION, async (_, res) => {
    const session: GeneralResponse<SessionResponse> =
        await VoiceSignatureService.getSession();
    res.status(HttpStatusCodes.OK).json(session);
});

router.get(P.STATUS, async (_, res) => {
    const status: GeneralResponse<VoiceStatusResponse> =
        await VoiceSignatureService.getStatus();
    res.status(HttpStatusCodes.OK).json(status);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
