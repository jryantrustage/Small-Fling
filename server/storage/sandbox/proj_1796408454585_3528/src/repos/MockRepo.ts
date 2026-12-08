import fs from 'node:fs/promises';
import path from 'node:path';
import logger from 'jet-logger';

export const readResponse = async <T>(directory: string, fileName: string): Promise<T> => {
    logger.info(`Reading response from ${path.join(directory, fileName)}`);
    const response = await fs.readFile(path.join(directory, fileName), 'utf8');
    return JSON.parse(response) as T;
};

export const replaceTokens = <T>(
    response: T,
    tokens: readonly string[],
    values: readonly string[],
): T => {
    if (tokens.length !== values.length) {
        throw new Error('Must provide the same number of tokens and values.');
    }
    if (tokens.some((token) => token.length === 0)) {
        throw new Error('Must provide replacement tokens.');
    }

    let jsonString = JSON.stringify(response);
    tokens.forEach((token, index) => {
        // escape the token as it appears in serialized JSON; slicing off the surrounding quotes
        const escapedToken = JSON.stringify(token).slice(1, -1);
        const escapedValue = JSON.stringify(values[index]).slice(1, -1);
        jsonString = jsonString.replaceAll(escapedToken, () => escapedValue);
    });
    return JSON.parse(jsonString) as T;
};
