import { Router } from 'express';
import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import OrganizationService from '#src/services/organizationService.ts';

//  / /
                                    CONSTANTS
//  / /

// Shorthand for the path strings
const P = {
  GET: Paths.Organization.Get.PATH,
as const;


/ /  / /
                                     EXEC
/ /  / /

const router = Router();

// Get one organization
router.get(P.GET, async (req, res) => {
  const {contractNumber} = req.params;
  const organization = await OrganizationService.getone(contractNumber as string);
  res.status(HttpStatusCodes.Ok).json(organization);
});


/ /  / /
                                    EXPORT
/ /  / /

export default router;
