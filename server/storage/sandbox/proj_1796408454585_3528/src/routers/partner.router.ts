import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import PartnerService from '#src/services/PartnerService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

const P = {
    FINANCIAL_INSTITUTIONS: Paths.Partner.FinancialInstitutions.PATH,
    METADATA: Paths.Partner.Metadata.PATH,
    CARRIERS: Paths.Partner.Carriers.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

router.get<{ routingNumber: string }>(P.FINANCIAL_INSTITUTIONS, async (req, res) => {
    const response = await PartnerService.getFinancialInstitution(
        req.params.routingNumber,
    );
    res.status(HttpStatusCodes.OK).json(response);
});

router.get<{ partnercode: string }>(P.METADATA, async (req, res) => {
    const response = await PartnerService.getMetadata(req.params.partnercode);
    res.status(HttpStatusCodes.OK).json(response);
});

// Get all carriers
router.get(P.CARRIERS, async (_req, res) => {
    const carriers = await PartnerService.getCarriers();
    res.status(HttpStatusCodes.OK).json(carriers);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
