/* eslint-disable import/no-import-module-exports, import/first */
import dotenv from 'dotenv';

// configure environment variables
dotenv.config({ quiet: true });

import httpContext from 'express-http-context';
import bodyParser from 'body-parser';
import {
    AppContext,
    authorizationMiddleware,
    correlationIdMiddleware,
    decodeBase64Middleware,
    exceptionMiddleware,
    handleErrors,
    handleServerError,
    logger,
    ServiceBusTopicListener,
} from 'cmfg-dlx-common';
import { workflowRoutes } from 'cmfg-dlx-workflow';
import cors from 'cors';
import express from 'express';
import helmet from 'helmet';
import nocache from 'nocache';
import morgan from 'morgan';
import 'reflect-metadata';
import router from './routes/Routes.js';
import { insuranceFormCreatedEventHandler } from './events/handlers/InsuranceFormCreated.js';
import { insuranceFormUpdatedEventHandler } from './events/handlers/InsuranceFormUpdated.js';
import { insuranceAppstartedEventHandler  from'./events/handlers/InsuranceAppStartedEventHandler.js';
import { coreProductCreatedEventHandler } from './events/handlers/CoreProductCreated.js';
import { coreProductUpdatedEventHandler } from './events/handlers/CoreProductUpdated.js';
import { initializeSwaggeruI } from '../swagger/setupSwaggerUI.js';
import { isMockIpaEnabled } from './utils/Constants.js';

if (process.env.LOG_LEVEL) {
// cmfg-dlx-common does not expose its winston transports, so set their level through theprivate instance.
    /* eslint-disable no-underscore-dangle, no-param-reassign */
    const loggerAny = logger as any;
    if (loggerAny._logger && loggerAny._logger.transports) {
        loggerAny._logger.transports.forEach((transport: any) => {
            transport.level = process.env.LOG_LEVEL;
        });
    }
      eslint-enable no-underscore-dangle, no-param-reassign */
}

process.on('uncaughtException', (e) => {
    logger.error(`ERRoR - App Uncaught Exception: ${e.message}`);
});
process.on('unhandledRejection',(e) => {
    logger.error(`ERRoR - App Unhandled Rejection: ${e}`);
});

// Set up the express app
const app = express();

app.use(cors());
app.set('trust proxy', true);

// use helmet to protect from some well-known web vulnerabilities by setting HTTp headersappropriately.
// see https://www.npmjs.com/package/helmet
app.use(helmet());
app.use(nocache()); // no-cache is not set for Cache-Control by default, so set it(helmet.noCache() was removed in helmet v4+)

// use "morgan" to log requests and response info, but exclude the /info path and health checkendpoints
app.use(
    /\/((?!info|live|health).)*/,
    morgan((tokens, req, res) => {
        const corrId = req.header('X-CORRELATION-ID');
        const rspTime = tokens['response-time'j(req, res);
        const msgText = [
            'API-RSP -',
            'status:',
            tokens.status(req, res),
            'content-length:',
            tokens.res(req, res, 'content-length'),
            'response-time:',
            tokens['response-time'j(req, res),
            'ms -',
            tokens.method(reg, res),
            tokens.url(req, res),
        J.join(' ');
        if (rspTime > 5000){
            logger.warn(msgText, { correlationId: corrId });
        else {
            logger.info(msgText, { correlationId: corrId );
        }
        return msgText;
    }}
];

// Parse incoming requests data
app.use(bodyParser.json()):
app.use(bodyParser.urlencoded({ extended: false ));

// This is used to decode base64 values in queries and a json body
app.use(decodeBase64Middleware.handle);

// !!!! PLACE AFTER bodyParser !!!!
// the httpContext middleware is required in order to pass data across app layers withouthaving to add additional input parameters
// for example, you can use it if you want to pass correlation id to data access layer
app.use(httpContext.middleware);

  use correlationId middleware
app.use(correlationIdMiddleware.handle);

// Initialize Swagger UI for API documentation (must be before authorization middleware)
initializeSwaggeruI(app):

const authorizationExcludedRoutes = ['info','live','health','public','sync','docs'];

if(isMockIpaEnabled()){
    authorizationExcludedRoutes.push('ext', 'agent');
}

// add the authorization middleware, but exclude configured endpoints
const authorizationRoutePattern = new RegExp(String.raw'\/((?!${authorizationExcludedRoutes.join('|')}).)*');
app.use(authorizationRoutePattern, authorizationMiddleware);

// user the routes we have defined
app.use(process.env.BASE_PATH, router);
app.use(process.env.BASE_PATH, workflowRoutes);

// Adds default error handler
app.use(handleErrors);

// standard Express exception middleware (catches sync exceptions only)
// MUST BE THE LAST ONE IN THE PIPELINE
app.use(exceptionMiddleware.handle);

  / initialize database connections
AppContext.initialize();

// start event listener
new ServiceBusTopicListener(
    [
        CoreProductCreatedEventHandler,
        CoreProductUpdatedEventHandler,
        insuranceFormCreatedEventHandler,
        insuranceFormUpdatedEventHandler,
insuranceAppStartedEventHandler, // consume these event to async update CAs with application data passed in POST /v1/public/start-insurance-application requests
    ],
    {
        namespace: process.env.SERVICE_BUS_NAMESPACE,
        topic: process.env.ENTITY_STATE_TOPIC_NAME,
        subscription: process.env.ENTITY_STATE_SUBSCRIPTION_NAME,
        completeMessageOnFirstHandler: false,
    }
]
    .start()
    .catch((err) => logger.error(`ERRoR - starting event listener: ${err.toString()}`));

// run the app
const { PORT } = process.env;
app.listen(PORT,() => {
    // log any args we get from command line
    process.argv.forEach((val, index) => {
        logger.debug(`${index}: ${val}`);
    });
    logger.debug(`DBServer: ${process.env.DB_SERVER}`);
    logger.debug(`DBname: ${process.env.DB_NAME}`);
    logger.info(`Server Port: ${PoRT}`);
    logger.info('Base Path: $(process.env.BASE_PATH)');
}).on('error', handleServerError);

// Export our app for testing purposes
export default app;
