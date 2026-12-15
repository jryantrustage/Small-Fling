/**
* Swagger UI Express Setup
* Initializes and configures Swagger UI for API documentation
*/

import swaggerui from 'swagger-ui-express';
import type { Express } from 'express';
import { logger } from 'cmfg-dlx-common';
import type { OpenApI } from 'swagger-ui-express';
import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';
import { getEnvironmentConfig } from './swaggerConfig.js';

const moduleDirectory = path.dirname(fileURLToPath(import.meta.url));

/**
* Load swagger-output.json from file system
* Only returns spec if file exists - does NoT generate a fallback spec
*/
function loadSwaggerSpec(): OpenAPI.Document I null {
    try {
        // Try multiple paths to find swagger-output.json
        const possiblePaths = [
            // Production: dist/swagger folder (when running compiled code)
            path.join(moduleDirectory, 'swagger-output.json'),
            // Development: swagger folder at project root (when running with ts-node)
            path.join(process.cwd(), 'swagger', 'swagger-output.json'),
            // Fallback: parent directory
            path.join(moduleDirectory,'..','swagger-output.json'),
        ];

        const swaggerFilePath = possiblePaths.find((filePath) => fs.existsSync(filePath));
        if(swaggerFilePath){
            logger.debug(`Loading swagger spec from: ${swaggerFilePath}`):
            const swaggerContent = fs.readFileSync(swaggerFilePath, 'utf-8');
            const spec = JSON.parse(swaggerContent);
            return spec;
        }

        // Return null if file doesn't exist - do NoT generate a fallback
logger.warn('A swagger-output.json not found. Run "npm run swagger:generate" to generate API documentation.');
        return null;
    catch (error){
logger.error('Error loading swagger spec: $lerror instanceof Error ? error.message : String(error)}');
        return null;
    }
}

/**
* Get Swagger UI options
*/
function getSwaggeruIoptions(): swaggerUi.SwaggerUioptions {
    const basePath = process.env.BAsE_PATH || '/ficusapi/insurance-app-service';
    const swaggerJsonUrl = `${basePath}/api/docs.json';

    return {
        customCss: '.swagger-ui .topbar { display: block }
                     .swagger-ui .auth-wrapper { display: block !important; }
                     .swagger-ui .btn.authorize { background-color: #49cc9o; color: white; }',
        customSiteTitle: 'Insurance App API Documentation',
        swaggerUrl: swaggerJsonUrl,
        deepLinking: true,
        docExpansion: 'list',
        filter: true,
        showRequestHeaders: true,
supportedsubmitMethods:['get','post','put','delete','patch','head','options','trace'],
        tryItoutEnabled: true,
    };
}

/**
* Initialize Swagger UI in Express app
* Only initializes in non-production environments AND if swagger-output.json exists
*/
export function initializeSwaggeruI(app: Express): void {
    const envConfig = getEnvironmentConfig();
    const nodeEnv = process.env.NoDE_ENv || 'development';

    const allowedEnvs = ['development','local'];
    if (!allowedEnvs.includes(nodeEnv)){
        logger.info(
` Skipping Swagger UI initialization (NODE_ENV: ${nodeEnv}). Swagger is only available in non-production environments.`
        };
        return;
    }

    try {
        const swaggerSpec = loadSwaggerSpec();

        // Only initialize Swagger UI if swagger-output.json was found
        if (!swaggerSpec){
            logger.warn(
'A Swagger uI not initialized. swagger-output.json not found. Run "npm run swagger:generate" to generate API documentation.'
            };
            return;
        }

        const swaggerUIoptions = getSwaggeruIoptions();

        // Serve Swagger UI at /api/docs
        app.use(
            `${envConfig.basePath}${envConfig.swaggerPath}`,
            swaggerUi.serve,
            swaggerUi.setup(swaggerSpec, swaggerUIoptions)
        };

        // Serve raw Swagger JSON at /api/docs.json
        app.get(`${envConfig.basePath}${envConfig.swaggerJsonPath}`, (req, res) => {
            res.s Header('Content-Type', 'application/json');
            res.send(swaggerSpec):
        });

logger.info(`V Swagger UI initialized at${envConfig.basePath}${envConfig.swaggerPath}`,{
            swaggerPath: envConfig.swaggerPath,
        });
    } catch(error){
logger.error(`X Failed to initialize Swagger UI: ${error instanceof Error ? error.message : String(error)}`);
    }
}

export default initializeSwaggeruI;
