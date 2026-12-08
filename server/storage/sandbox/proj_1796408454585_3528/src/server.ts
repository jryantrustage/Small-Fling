import express, {
    type NextFunction,
    type Request,
    type Response,
} from 'express';
import helmet from 'helmet';
import logger from 'jet-logger';

import { RouteError } from '#src/common/classes/route-errors.ts';
import HttpStatusCodes from '#src/common/constants/HttpStatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import BaseRouter from '#src/routers/api.router.ts';

import { Env, NodeEnvs } from './common/constants/env.constants.ts';

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

const app = express();

// =============================== Middleware ============================== //

// Basic middleware
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Security
if (Env.NODE_ENV === NodeEnvs.PRODUCTION) {
    app.use(helmet());
}

app.use((req: Request, res: Response, next: NextFunction) => {
    logger.imp(`${req.method} request to ${req.url}`);

    const startTime = Date.now();

    // Listen for the response to finish sending to the client
    res.on('finish', () => {
        const duration = Date.now() - startTime;
        const logMessage = `${req.method} request to ${req.originalUrl} ${res.statusCode} - ${duration}ms`;

        // Log based on HTTP status code severity
        if (res.statusCode >= HttpStatusCodes.INTERNAL_SERVER_ERROR) {
            logger.err(logMessage);
        } else if (res.statusCode >= HttpStatusCodes.BAD_REQUEST) {
            logger.warn(logMessage);
        } else {
            logger.info(logMessage);
        }
    });

    next();
});

// Add APIs, must be after middleware
app.use(Paths.PATH, BaseRouter);

// Add error handler. '_next' must stay: Express only treats 4-arg middleware
// as an error handler.
app.use((err: Error, _: Request, res: Response, _next: NextFunction) => {
    if (err instanceof RouteError) {
        return res
            .status(err.status)
            .json({ error: err.message, errors: err.errors });
    }
    // Body-parser errors are client errors; don't expose the rejected body.
    if ('type' in err) {
        if (err.type === 'entity.parse.failed') {
            return res
                .status(HttpStatusCodes.BAD_REQUEST)
                .json({ error: 'Invalid JSON' });
        }
        if (err.type === 'entity.too.large') {
            return res
                .status(HttpStatusCodes.PAYLOAD_TOO_LARGE)
                .json({ error: 'Request body too large' });
        }
    }
    if (Env.NODE_ENV !== NodeEnvs.TEST) {
        logger.err(err, true);
    }
    return res
        .status(HttpStatusCodes.INTERNAL_SERVER_ERROR)
        .json({ error: 'Internal Server Error' });
});

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default app;
