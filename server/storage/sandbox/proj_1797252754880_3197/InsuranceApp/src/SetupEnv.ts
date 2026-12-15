import dotenv from 'dotenv';

dotenv.config({ quiet: true ); // This will set the environmental variables so that the codeexpecting these values will behave as expected

process.env.SNOWFLAKE_DISABLE_PLATFORM_DETECTION = 'true';
