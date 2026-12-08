、markdown
## About

This project is a direct mirror of the endpoints found within the [InsuranceProviderAdapter restAPI](https://dev.azure.com/cunamutual/FIcus/_git/InsuranceProviderAdapter). The express purpose of this repository is to enable local development of new

This project was created with [express-generator-typescriptj(https://github.com/seanpmaxwell/express-generator-typescript). It requires Node.js 22.18+(22.x), 24.X, or 26+.

The original template follows the [TypeScript best practices](https://github.com/seanpmaxwell/Typescript-Best-Practices).

<p align="center">. · ·</p>

## Available Scripts

### 'npm run dev'

Run the server in development at http://localhost:3ooo. The server restarts when you change server code, and the browser refreshes when you changeserver code or anything in 'src/public' or 'src/views'.

> **Note:** Node runs your '.ts' files directly with Node's built-in [type strippingl(https://nodejs.org/api/typescript.html), which doesn't check forTypescript errors. Run 'npm run typecheck' to check for them, and let your editor catch most of them as you work.

### 'npm run lint'

Check the code with ESLint.

### 'npm run lint:fix'

o3 Check the code with EsLint and make possible fixes. Use for linting locally

### 'npm run lint:vso'

Lint using the custom [formatterl(./scripts/eslint-vso-formatter.js) for setting warnings and errors in the pipeline.

### 'npm run format'

Format 'src/' and 'tests/' with Prettier.

### 'npm start'

Run the server in production mode. There's no build step: like 'npm run dev', this runs the '.ts' files in 'src/' directly, so run 'npm run typecheck'and 'npm run lint' before you deploy.

### 'npm run typecheck'

Check for Typescript errors.

### 'npm run install:clean'

Delete 'node_modules/' and 'package-lock.json', then reinstall all dependencies.

<p align="center">. · ·</p>

## Tech Stack

  **Language**: [TypeScript](https://www.typescriptlang.org/) (strict mode, Es modules)
- **web server framework**: [Express](https://expressjs.com/en/) (v5)
**Security headers**: [helmet](https://helmet.js.org/) (production only)
  **Logging**
  - **Request logging**: Middleware implementation utilizing [jet-logger](https://github.com/seanpmaxwell/jet-logger)
  - **General logging**: [jet-logger](https://github.com/seanpmaxwell/jet-logger)
  **Validation**: [zod](https://github.com/colinhacks/zod)
  - **Middleware Validation**: [express-zod-safe](https://github.com/AngaBlue/express-zod-safe)
**Environment variables**: Node's built-in ['--env-file'j(https://nodejs.org/api/cli.html#--env-fileconfig) loads 'config/.env.**
- **Reloading**: Node's built-in ['--watch'j(https://nodejs.org/api/cli.html#--watch) (restarts the server) and [livereload](https://github.com/napcs/node-livereload) + [connect-livereloadj(https://github.com/intesso/connect-livereload) (refreshes the browser)
- **Testing**: Node's built-in ['node:test'j(https://nodejs.org/api/test.html) + [Supertest](https://github.com/ladjs/supertest)
- **Linting**: [Eslint](https://eslint.org) with [typescript-eslint](https://typescript-eslint.io/packages/typescript-eslint) and [eslint-plugin-n](https://github.com/eslint-community/eslint-plugin-n)
- **Formatting**: [Prettier](https://prettier.io) with [@trivago/prettier-plugin-sort-imports](https://github.com/trivago/prettier-plugin-sort-imports)
- **Type checking**: 'tsc' ('npm run typecheck'). There's no build step.

<p align="center">. · ·</p>

## Additional Notes

- Imports name the '.ts' file ('./server.ts'), because Node runs the source files directly. '#src/*' imports are [subpath imports](https://nodejs.org/api/packages.html#subpath-imports) set up in 'package.json' that point at 'src/*'.
- 'config/.env.production' is in '.gitignore' so production secrets don't get committed. Keep it out of version control and supply its values throughyour deployment tooling.
- The database is a JsoN file meant only for the demo: 'src/repos/common/database.json'. It's created automatically if missing, but it isn't safe forsimultaneous writes. Replace 'src/repos/Mockorm.ts' with a real database before going to production.
