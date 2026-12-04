import { Router } from 'express';

import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import AgentService from '#src/services/AgentService.ts';

//  / /
                                   CONSTANTS
//  / /

// Shorthand for the path strings
const P = {
  LICENSE_GET: Paths.Agents.LicenseInfoGet.PATH,
  LICENSE_STATES_GET: Paths.Agents.LicenseStatesGet.PATH,
} as const;

//  / /
                                     EXEC
/ /  / /

const router = Router();

// Get license info by agent id
router.get<{ agentId: string }>(P.LICENSE_GET, async (req, res) => {
  const { agentId } = req.params;
  const licenseInfo = await AgentService.getLicenseInfo(agentId);
  res.status(HttpStatusCodes.Ok).json(licenseInfo);
});

router.get<{ agentId: string }>(P.LICENSE_STATES_GET, async (req, res) => {
  const { agentId } = req.params;
  const licensestates = await AgentService.getLicensestates(agentId);
  res.status(HttpStatusCodes.Ok).json(licensestates);
});

/ /  / /
                                    EXPORT
/ /  / /

export default router;
