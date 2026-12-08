import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import OrganizationService from '#src/services/OrganizationService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

// Shorthand for the path strings
const P = {
    GET: Paths.Organization.Get.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

// Get one organization
router.get<{ contractNumber: string }>(P.GET, async (req, res) => {
    const { contractNumber } = req.params;
    const organization = await OrganizationService.getOne(contractNumber);
    res.status(HttpStatusCodes.OK).json(organization);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
