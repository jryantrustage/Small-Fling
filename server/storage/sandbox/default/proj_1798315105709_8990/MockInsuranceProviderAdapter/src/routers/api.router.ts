import { Router } from 'express';

import Paths from '#src/common/constants/Paths/index.ts';


import healthRouter from './health.router.ts';
import agentRouter from './agent.router.ts';
import partnerRouter from './partner.router.ts';
import organizationRouter from './organization.router.ts';
import lifeRouter from './life.router.ts';
import voiceSignatureRouter from './voice-signature.router.ts';
import documentsRouter from './documents.router.ts';

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const apiRouter = Router();

// Add more routers as your app grows (e.g. `postsRouter')
apiRouter.use(Paths.Health.PATH, healthRouter);
apiRouter.use(Paths.Agents.PATH, agentRouter);
apiRouter.use(Paths.Partner.PATH, partnerRouter);
apiRouter.use(Paths.Organization.PATH, organizationRouter);
apiRouter.use(Paths.Life.PATH, lifeRouter);
apiRouter.use(Paths.VoiceSignatures.PATH, voiceSignatureRouter);
apiRouter.use(Paths.Documents.PATH, documentsRouter);

// ========================================================================= //
//                                  EXPORT                                   //
// ========================================================================= //

export default apiRouter;
