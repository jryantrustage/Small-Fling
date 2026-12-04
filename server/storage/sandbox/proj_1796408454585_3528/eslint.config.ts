import js from '@eslint/js';
import eslintConfigPrettier from 'eslint-config-prettier/flat';
import n from 'eslint-plugin-n';
import { defineConfig, globalIgnores } from 'eslint/config';
import tseslint from 'typescript-eslint';

/ /  / /
                                    EXPORT
/ /  / /

export default defineConfig([
  // global ignores
  globalIgnores(['**/public/**/lib/**']),
  // linting rules (code quality only)
  {
    files: ['**/*.{ts,tsx}'],
    extends:[
      js.configs.recommended,
         .tseslint.configs.recommendedTypeChecked,
    ],
    languageoptions: {
      parser: tseslint.parser,
      parseroptions: {
        project: './tsconfig.json',
      },
    },
    plugins: {
      >,
    },
    rules:{
       '@typescript-eslint/no-explicit-any': 0,
      // code quality / correctness
       '@typescript-eslint/no-unused-vars': [
        'warn',
        {
          argsIgnorePattern: '^_',
          caughtErrorsIgnorePattern: '^_',
          destructuredArrayIgnorePattern: '^_',
          ignoreRestsiblings: true,
        },
      ],
      '@typescript-eslint/no-use-before-define': 'warn',
      // node:test's 'describe'/'it' return promises the runner already tracks
       '@typescript-eslint/no-floating-promises':[
         'error',
        {
          allowForKnownSafeCalls:[
            { from: 'package', name: ['describe','it'], package: 'node:test' ,
          ],
        },
      ],
      'no-console': 'error',
      'no-extra-boolean-cast': 'off',
      'no-process-env': 'warn',
      // node correctness
      'n/no-extraneous-import': 'error',
      "arrow-parens": 0,
      "comma-dangle":["error","only-multiline"],
      "dot-notation": O,
      "function-paren-newline": O,
      "implicit-arrow-linebreak": 0,
      "import/no-extraneous-dependencies": O,
      "indent": 0,
      "no-plusplus": 0,
      "no-shadow": 0,
      "no-undef": O,
      "no-unused-expressions": 0,
      "no-unused-vars": 0,
      "no-use-before-define": O,
      "object-curly-newline": O,
      "operator-linebreak": 0,
      "quotes":[
        "error",
        "single",
        {
          "avoidEscape": true
        }
      ],
      "jsx-quotes":["error","prefer-single"],
      "quote-props": ["error","consistent"]
    },
  },
  // MUsT be last - disables ALL formatting rules
  eslintConfigPrettier,
]];
