import { Router } from 'express';

import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import type {
    LifeAppCreateRequest,
    LifeQuoteRequest,
    LifeStartEAppRequest,
} from '#src/entities/Life/index.ts';
import LifeService from '#src/services/LifeService.ts';

// ========================================================================= //
//                                 CONSTANTS                                 //
// ========================================================================= //

// Shorthand for the path strings
const P = {
    PostGenerateQuote: Paths.Life.PostGenerateQuote.PATH,
    PostCreateApplication: Paths.Life.PostCreateApplication.PATH,
    GetApplication: Paths.Life.GetApplication.PATH,
    UpdateApplication: Paths.Life.UpdateApplication.PATH,
    PostStartEApp: Paths.Life.PostStartEApp.PATH,
    GetHealthQuestionsRaw: Paths.Life.GetHealthQuestionsRaw.PATH,
    PostSubmitApplication: Paths.Life.PostSubmitApplication.PATH,
} as const;

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const router = Router();

// Generate life insurance quote
router.post(P.PostGenerateQuote, async (req, res) => {
    const body: LifeQuoteRequest = req.body as LifeQuoteRequest;
    const quote = await LifeService.generateQuote(body);
    res.status(HttpStatusCodes.OK).json(quote);
});

router.post(P.PostCreateApplication, async (req, res) => {
    const body: LifeAppCreateRequest = req.body as LifeAppCreateRequest;
    const application = await LifeService.createApp(body);
    res.status(HttpStatusCodes.OK).json(application);
});

router.post(P.PostStartEApp, async (req, res) => {
    const body: LifeStartEAppRequest = req.body as LifeStartEAppRequest;
    const startEAppResponse = await LifeService.startEApp(body);
    res.status(HttpStatusCodes.OK).json(startEAppResponse);
});

router.get(P.GetHealthQuestionsRaw, async (req, res) => {
    const { productCode, state, additionalCoverage } = req.query;
    const healthQuestionsRaw = await LifeService.getHealthQuestionsRaw(
        productCode as string,
        state as string,
        additionalCoverage === 'true',
    );
    res.status(HttpStatusCodes.OK).json(healthQuestionsRaw);
});

router.post<{ appId: string }>(P.PostSubmitApplication, async (req, res) => {
    const { appId } = req.params;
    const submitResponse = await LifeService.submitApplication(appId);
    res.status(HttpStatusCodes.OK).json(submitResponse);
});

router.get<{ appId: string }>(P.GetApplication, async (req, res) => {
    const application = await LifeService.getApp(req.params.appId);
    res.status(HttpStatusCodes.OK).json(application);
});

router.put<{ appId: string }>(P.UpdateApplication, async (req, res) => {
    const application = await LifeService.updateApp(req.params.appId);
    res.status(HttpStatusCodes.OK).json(application);
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default router;
