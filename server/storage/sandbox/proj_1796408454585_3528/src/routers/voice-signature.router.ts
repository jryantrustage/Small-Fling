import { Router } from 'express';

import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import VoicesignatureService from '#src/services/VoicesignatureService.ts';
import type { SessionResponse, StartResponse, VoicestatusResponse } from '#src/entities/Voicesignature/types.ts';
import type { GeneralResponse } from '#src/entities/common/index.ts';

/ /  / /
                                   CONSTANTS/
/ /  / /

const P = {
  START: Paths.VoiceSignatures.Start.PATH,
  SESSION: Paths.VoiceSignatures.Session.PATH,
  STATUS: Paths.VoiceSignatures.Status.PATH,
} as const;

/ /  / /
                                     EXEC
/ /  / /

const router = Router();

router.post(P.START, async (_, res) => {
  const session: GeneralResponse<StartResponse> = await VoicesignatureService.startSession();
  res.status(HttpStatusCodes.Ok).json(session);
});

router.get(P.SEssIoN, async (_, res) => {
  const session: GeneralResponse<SessionResponse> = await VoicesignatureService.getSession();
  res.status(HttpStatusCodes.Ok).json(session);
});

router.get(P.STATUS, async (_, res) => {
  const status: GeneralResponse<VoiceStatusResponse> = await VoiceSignatureService.getstatus();
  res.status(HttpStatusCodes.Ok).json(status);
});

/ /  / /
                                    EXPORT
/ /  / /

export default router;
