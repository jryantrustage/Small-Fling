/** @type {import('jest').Config} */
export default
    preset: 'ts-jest/presets/default-esm',
    roots:['<rootDir>/src'],
testEnvironment: 'node',
extensionsToTreatAsEsm: ['.ts'].
transform: {
    +^.+\l.tsx?$':['
        'ts-jest',
        {
            tsconfig: '<rootDir>/tsconfig.jest.json',
            useESM: true,
            isolatedModules: true,
        },
    ],
},
testRegex: '(/_test__/.*I(\ll.l/)(test|spec))ll.ts?$',
moduleFileExtensions:['ts','tsx','js','jsx','json','node'],
moduleNameMapper: {
    +^(1\.{1,2}/.*)1\.js$':'$1'
},
setupFiles: ['<rootDir>/src/SetupEnv.ts'],
setupFilesAfterEnv: ['<rootDir>/src/SetupTests.ts'],
coverageDirectory: 'coverage',
coverageReporters: ['cobertura','lcov','text','clover'],
coveragePathIgnorePatterns: ['/node_modules/','/src/App.ts','/src/routes/',
collectCoverageFrom: ['**/*.{ts,tsx}', '!**/node_modules/**', '!**/vendor/**', '!src/App.ts'].
    coverageThreshold: {
global: {
            branches: 60,
            functions: 80,
            lines: 80,
statements: 80,
        },
    },
    workerIdleMemoryLimit: '1GB',
