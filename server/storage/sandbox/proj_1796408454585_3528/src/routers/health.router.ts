import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import HealthService from '#src/services/HealthService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const P = {
    INFO: Paths.Health.Info.PATH,
    HEALTH: Paths.Health.Health.PATH,
    LIVE: Paths.Health.Live.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

// Get service information
router.get(P.INFO, async (_, res) => {
    const info = await HealthService.getInfo();
    res.status(HttpStatusCodes.OK).json(info);
});

// Get health status
router.get(P.HEALTH, async (_, res) => {
    const health = await HealthService.getHealth();
    res.status(HttpStatusCodes.OK).type('text/html').send(health);
});

// Get liveness status
router.get(P.LIVE, async (_, res) => {
    const live = await HealthService.getHealth();
    res.status(HttpStatusCodes.OK).type('text/html').send(live);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
