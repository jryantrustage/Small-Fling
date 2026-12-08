import js from '@eslint/js';
import eslintConfigPrettier from 'eslint-config-prettier/flat';
import n from 'eslint-plugin-n';
import { defineConfig, globalIgnores } from 'eslint/config';
import tseslint from 'typescript-eslint';

// ========================================================================= //
//                                   EXPORT                                  //
// ========================================================================= //

export default defineConfig([
    // global ignores
    globalIgnores(['**/public/**/lib/**', 'dist/**']),
    // linting rules (code quality only)
    {
        files: ['**/*.{ts,tsx}'],
        extends: [
            js.configs.recommended,
            ...tseslint.configs.recommendedTypeChecked,
        ],
        languageOptions: {
            parser: tseslint.parser,
            parserOptions: {
                project: './tsconfig.json',
            },
        },
        plugins: {
            n,
        },
        rules: {
            '@typescript-eslint/no-explicit-any': 0,
            // code quality / correctness
            '@typescript-eslint/no-unused-vars': [
                'warn',
                {
                    argsIgnorePattern: '^_',
                    caughtErrorsIgnorePattern: '^_',
                    destructuredArrayIgnorePattern: '^_',
                    ignoreRestSiblings: true,
                },
            ],
            '@typescript-eslint/no-use-before-define': 'warn',
            // node:test's 'describe'/'it' return promises the runner already tracks
            '@typescript-eslint/no-floating-promises': [
                'error',
                {
                    allowForKnownSafeCalls: [
                        { from: 'package', name: ['describe', 'it'], package: 'node:test' },
                    ],
                },
            ],
            'no-console': 'error',
            'no-extra-boolean-cast': 'off',
            'no-process-env': 'warn',
            // node correctness
            'n/no-extraneous-import': 'error',
            'arrow-parens': 0,
            'comma-dangle': ['error', 'only-multiline'],
            'dot-notation': 0,
            'function-paren-newline': 0,
            'implicit-arrow-linebreak': 0,
            'import/no-extraneous-dependencies': 0,
            'indent': 0,
            'no-plusplus': 0,
            'no-shadow': 0,
            'no-undef': 0,
            'no-unused-expressions': 0,
            'no-unused-vars': 0,
            'no-use-before-define': 0,
            'object-curly-newline': 0,
            'operator-linebreak': 0,
            'quotes': [
                'error',
                'single',
                {
                    avoidEscape: true,
                },
            ],
            'jsx-quotes': ['error', 'prefer-single'],
            'quote-props': ['error', 'consistent'],
        },
    },
    // MUST be last - disables ALL formatting rules
    eslintConfigPrettier,
]);
