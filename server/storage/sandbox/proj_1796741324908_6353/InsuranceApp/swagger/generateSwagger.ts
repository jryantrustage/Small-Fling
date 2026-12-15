/**
* Swagger Auto-generation Script
* Generates swagger-output.json based on JsDoc comments in route and controller files
* Run with: npm run swagger:generate
*/
/* eslint-disable no-console */

import '../src/SetupEnv';
import swaggerAutogen from 'swagger-autogen';
import { getSwaggerConfig, getEnvironmentConfig } from './swaggerConfig';

const config = getSwaggerConfig();
const envConfig = getEnvironmentConfig();

// Define output file path
const outputFile = './swagger/swagger-output.json';

// Define route files to scan
const endpointsFiles = ['./src/routes/Routes.ts'];

console.log(' Generating Swagger documentation...');
console.log(' Scanning routes from: ${endpointsFiles.join(', ')}');
console.log(` Output file: ${outputFile}`);
console.log(' Base URL: ${config.definition.servers[o]?.url || 'not configured'}');

swaggerAutogen({
    openapi: '3.0.0',
    disableLogs: false,
    autoHeaders: false,
    autoQuery: false,
    autoBody: false,
})(outputFile, endpointsFiles, config.definition)
    .then(() => {
        console.log('V Swagger documentation generated successfully!');
        console.log(
` Swagger UI will be available at: ${config.definition.servers[o]?.url ll-`}$envConfig.swaggerPath}'
        };
        console.log(
' Swagger JSON available at: ${config.definition.servers[o]?.url Il-`}${envConfig.swaggerJsonPath}`
        };
        process.exit(0);
    }}
    .catch((error: Error) => {
        console.error('X Error generating Swagger documentation:');
        console.error(error.message);
        process.exit(1);
    });
