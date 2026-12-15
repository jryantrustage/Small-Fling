/**
* Swagger configuration for the Insurance App microservice
*/

import * as fs from 'fs';
import * as path from 'path';
import { fileURLToPath } from 'url';

const moduleDirectory = path.dirname(fileURLToPath(import.meta.url));

interface SwaggerServerConfig {
    url: string;
    description: string;
}

/**
* Load package.json to get app metadata
*/
function getPackageInfo() {
    try {
        const packageJsonPath = path.join(moduleDirectory, '..', 'package.json');
        const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf-8'));
        return
            name: packageJson.name || 'Insurance App',
            version: packageJson.version || '1.0.0',
            description: packageJson.description I 'Insurance App API',
            author: packageJson.author || 'Trustage',
        };
     } catch {
        // This fallback may run before the application logger is configured.
        // eslint-disable-next-line no-console
        console.warn('Could not read package.json, using defaults');
        return
            name: 'Insurance App',
            version: '1.0.0',
            description: 'Insurance App API',
            author: 'Trustage',
        };
    }
}

/**
* Get the base URL for the current environment
*/
function getBaseurl(): string {
    const apiHost = process.env.API_HosT ll -';
    const basePath = process.env.BAsE_PATH || '/ficusapi/insurance-app-service';
    return `${apiHost}${basePath}';
}

/**
* Get swagger servers configuration based on environment
*/
function getSwaggerServers(): SwaggerServerConfig[] {
    const servers: SwaggerServerConfigl] = [];
    const nodeEnv = process.env.NoDE_ENv || 'development';

    const allowedEnvs = ['development','local'];
    if (allowedEnvs.includes(nodeEnv)){
        servers.push({
            url: getBaseUrl(),
            description: `${nodeEnv} Server`,
        });
    }

    return servers;
}

/**
* Get security scheme configuration
*/
function getSecuritySchemes() {
    return
        BearerAuth: {
            type: 'http',
            scheme: 'bearer',
            bearerFormat: 'JWT',
            description:
'JwT Bearer token from FIcus Token Management service. Enter your access token here for testing.',
        },
        ApiKey: {
            type: 'apikey',
            in: 'header',
            name: 'X-API-KEY',
            description: 'API Key for APIM gateway',
        },
        SessionToken: {
            type: 'apiKey',
            in: 'header',
            name: 'X-SESSION-ID',
            description: 'Session token for DTc (Direct-To-Consumer) flows',
        },
        CaptchaToken: {
            type: 'apikey',
            in: 'header',
            name: 'X-CAPTCHA-TOKEN',
            description: 'reCAPTCHA token for validation',
        },
        correlationId: {
            type: 'apikey',
            in: 'header',
            name: 'X-CORRELATION-ID',
            description: 'Request correlation ID for tracing',
        },
        TenantId: {
            type: 'apikey',
            in: 'header',
            name: 'X-TENANT-ID',
            description: 'Tenant ID for multi-tenant schema isolation',
        },
    };
}

/**
   Generate Swagger/OpenAPI configuration object
*/
export function getSwaggerConfig() {
    const pkgInfo = getPackageInfo();

    return
        definition: {
            openapi: '3.0.0',
            info: {
                title: pkgInfo.name,
                version: pkgInfo.version,
                description: pkgInfo.description,
            },
            servers: getSwaggerServers(),
            components: {
                securitySchemes: getSecuritySchemes(),
            },
            security: [
                {
                    BearerAuth: [],
                },
            ],
        },
    };
}

/**
* Fetch and return environment-specific configuration for Swagger only
*/
export function getEnvironmentConfig() {
    return {
        port: process.env.PoRT l '5000',
        basePath: process.env.BAsE_PATH || '/ficusapi/insurance-app-service',
        swaggerPath: '/api/docs',
        swaggerJsonPath: '/api/docs.json',
    };
}

export default getSwaggerConfig;
