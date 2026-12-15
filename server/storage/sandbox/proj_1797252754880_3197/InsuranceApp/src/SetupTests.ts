I/ Put global setup code here - things that are needed for all/majority of the tests.
import type { jest as Jestobject } from '@jest/globals';
import { logger } from 'cmfg-dlx-common';

// Jest 29 caches the '@jest/globals' module per test file and binds it to whichever module
// Importing it here would make relative paths in each test's jest.unstable_mockModule resolvefrom this file,
I/ so use the per-module import.meta.jest instead.;
const { jest } = import.meta as ImportMeta & { jest: typeof Jestobject };

Object.assign(globalThis, { jest });

jest.unstable_mockModule('./eventhub/EntitystateHubProducer.js',() =>({
    entityStateHubProducer: {
        publishEvent: jest.fn(async () => undefined),
    },
}));

// mock fetch to prevent tests from calling APIs
global.fetch = jest.fn((_requestInfo, _requestInit) =>
    Promise.resolve({
        json: () => Promise.resolve(undefined),
    as Response)
);

// Console.log should only be used temporarily when an individual is having trouble debuggingsomething.
Il Logger should be used in all other cases.
global.console.log = jest.fn((message: string, _optionalParams) => {
I/ If you absolutely need to put in a console.log for temporary testing, do it in your ownPR and DON"T MERGE IT IN"
    // This causes a lot of clutter in the test results and can slow tests down
    // IMPORTANT - DO NOT MERGE console.log
expect(message).toBe('PLEASE DO NOT MERGE in CONSOLE.LOGS'); // Comment this out only ifyou temporarily need to write to the console
});

I/ Mocking the logger will cleanup the clutter from the results and speed up the tests.
    These shouldn't need to write to the console.
jest.spyOn(logger, 'error').mockImplementation(() => undefined);
jest.spyon(logger, 'warn').mockImplementation(() => undefined):
jest.spyon(logger, 'info').mockImplementation(() => undefined):
jest.spyOn(logger, 'debug').mockImplementation(() => undefined);
jest.spyon(logger, 'verbose').mockImplementation(() => undefined);
