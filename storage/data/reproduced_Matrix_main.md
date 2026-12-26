
<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/.vscode/launch.json" type=".json" size="340" lines="15" chars="340" startLine="3" endLine="21" -->
size="340" lines="15" chars="340" startline="3" endLine="21" -->
```json
{
  "version": "0.2.0",
  "configurations":[
    {
      "name": "Debug",
      "type": "node",
      "request": "launch",
      "program": "${workspaceFolder}/src/main.ts",
      "cwd":"${workspaceFolder}",
      "runtimeArgs": ["--env-file=config/.env.development"].
      "skipFiles":["<node_internals>/**"]
    }
  ]


```
<!-- CODESCAN_FILE_END -->

---

### 2. ‘MockInsuranceProviderAdapter/pipelines/scripts/npmrcCopy.ps1'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/pipelines/scripts/npmrcCopy.ps1" type=".ps1" size="576" lines="22" chars="576" startLine="27" endLine="52" -->
```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$sourceDir,
    [Parameter(Mandatory = $true)]
    [string]$tempDir

}

Write-Host "Build.SourcesDirectory=$sourceDir"
Write-Host "Agent.TempDirectory=$tempDir"

Write-Host "Listing source directory..."
Get-ChildItem -Force $sourceDir

# Write-Host "Checking npmrc..."
# Get-Item "$sourceDir/.npmrc"

Write-Host "Copying file..."
Copy-Item -Path "$sourceDir/.npmrc" -Destination "stempDir/authenticated.npmrc" -Force -Verbose

# Write-Host "Verifying copy..."
5o # Get-Item "$tempDir/authenticated.npmrc"
```
<!-- CODESCAN_FILE_END -->

---

### 3. ‘MockInsuranceProviderAdapter/pipelines/templates/stages/stageBuild.yml'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/pipelines/templates/stages/stageBuild.yml" type=".yml" size="2464" lines="69" chars="2464" startLine="58" endLine="130" -->
```yaml
parameters:
  name: stageName
  type: string
  default: 'Build'
  name: nodeVersion
  type: string
  default: '22.x'
  name: useLinting
  type: boolean
  default: true

stages:
    stage: ${{ parameters.stageName }}
    pool:
      vmImage: ubuntu-latest
    variables:
        group: Cherwell
        template: ../variables/Release.yaml
    jobs:
        job: QualityAndTest
        displayName: Quality and Test
        steps:
          task: AzurePowerShell@5
          displayName: 'Copy .npmrc to temp directory in agent'
          inputs:
            azureSubscription: '${ variables.AZURE_SUBSCRIPTION }}'
            ScriptPath: $(System.DefaultworkingDirectory)/pipelines/scripts/npmrcCopy.ps1
            ScriptArguments: "$(Build.SourcesDirectory)" "$(Agent.TempDirectory)"-
            azurePowerShellVersion: LatestVersion
          task: npmAuthenticate@0
          displayName: 'npm Authenticate .npmrc'
          inputs:
            workingFile: '$(Agent.TempDirectory)/authenticated.npmrc'
          script:
echo "##vso[task.setvariable Variable=NPM_CONFIG_USERCONFIGJ$(Agent.TempDirectory)/authenticated.npmrc"

            echo "NPM_CONFIG_USERCONFIG=$NPM_CONFIG_USERCONFIG"

            1s -l $NPM_CONFIG_USERCONFIG
          displayName: 'Set NPM_CONFIG_USERCONFIG'
          task: UseNode@1
          displayName: 'Use Node ${ parameters.nodeVersion }'
          inputs:
            version: $r{ parameters.nodeVersion }}
task: Npm@1
          displayName: 'npm install'
          inputs:
            command: custom
            verbose: false
            customCommand: 'install --ignore-scripts'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          task: Npm@1
          displayName: 'npm run lint:vso'
inputs:
            command: custom
            verbose: false
            customCommand: 'run lint:vso'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          condition: and(succeeded(), eq(${{ parameters.useLinting }}, 'true'))
          task: Npm@1
          displayName: 'npm build'
          inputs:
command: custom
            verbose: false
            customCommand: 'run build'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
```
<!-- CODESCAN_FILE_END -->



### 4. ‘MockInsuranceProviderAdapter/pipelines/templates/variables/Release.yaml'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/pipelines/templates/variables/Release.yaml" type=".yaml" size="94" lines="3" chars="94" startLine="136" endLine="142" -->
```yaml
variables:
      name: AZURE_SUBSCRIPTION #service connection
      Value: FICUS-NonProd LAH
```
<!-- CODESCAN_FILE_END -->



### 5. ‘MockInsuranceProviderAdapter/pipelines/buildonPR.yml'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/pipelines/buildOnPR.yml" type=".yml" size="129" lines="8" chars="129" startLine="148" endLine="159" -->
```yaml
trigger:
  branches:
    include:
      - develop
- release/*

S stages:
  - template: templates/stages/stageBuild.yml
```
<!-- CODESCAN_FILE_END -->

---

### 6. ‘MockInsuranceProviderAdapter/scripts/eslint-vso-formatter.js'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/scripts/eslint-vso-formatter.js" type=".js" size="1557" lines="58" chars="1557" startLine="165" endLine="226" -->
```js
/** @param {string} value */
function escapeData(value) {
  return value
    .replaceAll('%','%AZP25')
    .replaceAll('\r', '%oD')
    .replaceAll(\n', '%oA');


/** @param {string | number} value *
function escapeProperty(value) {
  return escapeData(String(value))
    .replaceAll(';', '%3B')
    .replaceAll('j', '%5D');


[>>
   @param {import('eslint').ESLint.LintResult[]} results
* @returns {string}
>[
export default function format(results) {
const lines = [];
let haswarnings = false;
let hasErrors = false;

for (const result of results)
  for (const message of result.messages) {
    haswarnings I|= message.severity === 1;
    hasErrors I|= message.severity === 2;
    const properties = [
      'type=${message.severity === 2 ? 'error' : 'warning'}',
       'sourcepath=${escapeProperty(result.filePath)}',
    ];

    if (message.line > 0) {
      properties.push('linenumber=${escapeProperty(message.line)}');
    }
    if (message.column > 0) {
      properties.push('columnnumber=$escapeProperty(message.column)}');
    }
if (message.ruleId != null) {
      properties.push('code=${escapeProperty(message.ruleId)}');
    }

      lines.push(
         '##vso[task.logissue $(properties.join(';')};]${escapeData(message.message)}',

    }


  if (haswarnings && !hasErrors)
    lines.push(
'##vso[task.complete result=SucceededwithIssues;jLint completed with warnings.

  }

  return lines.join('\n');


```
<!-- CODESCAN_FILE_END -->

---

23o ### 7. ‘MockInsuranceProviderAdapter/src/common/classes/route-errors.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/classes/route-errors.ts" type=".ts" size="933" lines="34" chars="933" startLine="232" endLine="269" -->
```ts
import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';

//  / /
                                    CLASSES
//  / /

[>>
* Error with status code and message. 'errors' (optional) is sent to the
client alongside the message.
>[
export class RouteError extends Error {
  public status: HttpstatusCodes;
  public errors?: unknown[];

  public constructor(
    status: HttpstatusCodes,
    message: string.
    errors?: unknown[],
  } {
    super(message);
this.status = status;
    this.errors = errors;
  }


[>>
* Don't have to manually pass 'HttpStatusCodes.NoT_FoUND' each time.
>[
export class NotFoundError extends RouteError {
  public constructor(message: string) {
    super(HttpStatusCodes.NOT_FOUND, message);
  }
}

```
<!-- CODESCAN_FILE_END -->

---

### 8. ‘MockInsuranceProviderAdapter/src/common/constants/Paths/helpers.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/constants/Paths/helpers.ts" type=".ts" size="959" lines="30" chars="959" startLine="275" endLine="308" -->
```ts
//  / /
                                      TYPES
[[ ========================================================================= [[

type HttpVerb = 'GET' | 'POST'  'PUT' | 'PATCH' | 'DELETE';

//  / /
FUNCTIONS
//  / /

**
    'ep' stands for "Endpoint"
>[
export function ep<v extends HttpVerb>(base: string, path: string, verb: V) {
  const template = '${base}${path}';
  return {
    PATH: path,
    FULL_PATH: template,
    VERB: verb,
DISPLAY:'<${verb}>${template}'
    as const;
}

[>>
       stands for path params
>[
export function pp(param: string I number | boolean): string {
  return encodeURIComponent(param):


```
<!-- CODESCAN_FILE_END -->



### 9. ‘MockInsuranceProviderAdapter/src/common/constants/Paths/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/constants/Paths/index.ts" type=".ts" size="49" lines="2" chars="49" startLine="314" endLine="319" -->
```ts
export { default as default } from './Paths.ts';

```
<!-- CODESCAN_FILE_END -->

---

### 1o. 'MockInsuranceProviderAdapter/src/common/constants/Paths/Paths.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/constants/Paths/Paths.ts" type=".ts" size="3851" lines="107" chars="3851" startLine="325" endLine="435" -->
```ts
import { ep, pp } from './helpers.ts';


                                    CONSTANTS/
//  / /

const BASE = '/v1';
const LIFE_BASE = '/life';
const LIFE = BASE + LIFE_BASE;
const PARTNER_BASE = '/partner';
const PARTNER = BASE + PARTNER_BASE;
const ORGANIZATION_BASE = '/organization';
const VOICE_SIGNATURE_BASE = '/voice-signature';
COnst VOICE_SIGNATURE = BASE + VOICE_SIGNATURE_BASE;
const DOCUMENTS_BASE = '/applications';
COnst DOCUMENTS = BASE + DOCUMENTS_BASE;

const Paths = {
  PATH: BASE,
  Health: {
      PATh: I',
      Info: ep(BASE, '/info', 'GET'),
      Health: ep(BASE, '/health','GET'),
      Live: ep(BASE, '/live', 'GET'),
  },
  Organization: {
      PATH: ORGANIZATION_BASE,
Get: {
          ..ep(ORGANIZATION_BASE,‘/:contractNumber', 'GET'),
format: (contractNumber: string) =>'${ORGANIZATION_BASE}/organization/${pp(contractNumber)}
      },
  },
  Life: {
    PATH: LIFE_BASE,
    PostGenerateQuote: ep(LIFE,'/generate-quote', 'PosT'),
    PostCreateApplication: ep(LIFE,'/applications','PosT'),
    GetApplication: {
        .ep(LIFE,‘/applications/:appId', 'GET'),
      format: (appId: string) => '${LIFE}/applications/${pp(appId)}',
    },
    UpdateApplication: {
       ..ep(LIFE,‘/applications/:appId', 'PUT'),
      format: (appId: string) => '${LIFE}/applications/${pp(appId)}',
    },
    PostStartEApp: ep(LIFE, '/start-eapp', 'POST'),
    GetHealthQuestionsRaw: {
       ..ep(LIFE,'/health-questions-raw', 'GET'),
format: (productCode: string, state: string, additionalCoverage?: boolean) =>'${LIFE}/health-questions-raw?productCode=$(pp(productCode)}&state=$(pp(state)}${additionalCoverage ?'&additionalCoverage=${pp(additionalCoverage)}:-'}
  },
  PostSubmitApplication: {
    ...ep(LIFE,'/submit-application/:appId', 'PosT'),
    format: (appId: string) => ‘${LIFE}/submit-application/${pp(appId)}'
  },
},
Documents: {
  PATH: DOCUMENTS_BASE,
  Content: {
     ...ep(DOCUMENTS,'/:appId/documents/:documentId/content','GET'),
    format: (appId: string, documentId: string) =>
       '${DocUMENTS}/${pp(appId)}/documents/${pp(documentId)}/content',
  },
},
Agents: {
    PATH: I',
    LicenseInfoGet: {
         ...ep(BASE,'/agent-license-info/:agentId', 'GET'),
        format: (agentId: string) => '${BAsE}/agent-license-info/${pp(agentId)}',

    LicenseStatesGet: {
         ..ep(BASE, '/public/agent-license-states/:agentId', 'GET'),
        format: (agentId: string) =>
           '${BAsE}/public/agent-license-states/${pp(agentId)}',
    },
},
Partner: {
  PATH: PARTNER_BASE,
  FinancialInstitutions: {
     ...ep(PARTNER, '/financial-institutions/:routingNumber', 'GET'),
    format: (routingNumber: string) =>
       '${PARTNER}/financial-institutions/${pp(routingNumber)}',
  },
  Metadata: {
     ..ep(PARTNER, '/metadata/:partnercode','GET'),
    format: (partnercode: string) =>
       '${PARTNER}/metadata/${pp(partnercode)}',
  },
Carriers: {
    ...ep(PARTNER, '/carriers', 'GET'),


Voicesignatures: {
  PATH: '',
Start: ep(BASE, VOICE_SIGNATURE_BASE, 'POST'),
    Session: {
       .:.ep(BASE,'${VOICE_SIGNATURE_BASE}/:SessionId', 'GET'),
      format: (sessionId: string | number) =>
         '${VOICE_SIGNATURE}/${pp(sessionId)}',
    },
Status: ep(BASE, '/voice-status/', 'GET')
  },
  as const;


                                    EXPORT
//  / /

export default Paths;
```
<!-- CODESCAN_FILE_END -->

---

### 11. 'MockInsuranceProviderAdapter/src/common/constants/env.constants.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/constants/env.constants.ts" type=".ts" size="1308" lines="44" chars="1308" startLine="441" endLine="488" -->
```ts
/* eslint-disable no-process-env */
import logger from 'jet-logger';
import { z } from 'zod';

[[ ========================================================================= [[
                                    CONSTANTS//
//  / /

// NoTE: These need to match the names of your ".env" files
export const NodeEnvs = {
  DEVELOPMENT: 'development',
TEST: 'test'
  PRODUCTION: 'production',
  LOCAL: 'local',
} as const;
export type NodeEnvs = z.infer<typeof NodeEnvsEnum>;

export const Env = {
  NODE_ENV: process.envV.NODE_ENV?.toLowerCase(),
  PORT: Number(process.env.PORT),
  as const;

//  / /
                                     EXEC


const NodeEnvsEnum = Z.enum(NodeEnvs, 'Not a valid node environment');

const EnvSchema = z.object({
  NODE_ENV: NodeEnvsEnum,
  PoRT: z.uint32('Express port must be a positive integer'),


                         Validate Environment Variables ==================== //

{
  try {
    EnvSchema.parse(Env);
   }catch(err){
    logger.err(err);
    throw err;
  }


```
<!-- CODESCAN_FILE_END -->



### 12. 'MockInsuranceProviderAdapter/src/common/constants/HttpStatusCodes.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/constants/HttpstatusCodes.ts" type=".ts" size="15103" lines="394" chars="15103" startLine="494" endLine="891" -->
```ts
import type { Valueof } from '../utils/validators.ts';


CONSTANTS
//  / /

/**
   Hypertext Transfer Protocol (HTTP) response status codes.

* This file was copied from here:
* https://gist.github.com/scokmen/f813c904ef79022e84ab2409574d1b45
>[
const HttpstatusCodes = {
  [>>
* The server has received the request headers and the client should proceed to send therequest body
   * (in the case of a request for which a body needs to be sent; for example, a PosT request).
* Sending a large request body to a server after a request has been rejected for inappropriate headers would be inefficient.
* To have a server check the request's headers, a client must send Expect: 1oo-continue as aheader in its initial request
* and receive a 1oo Continue status code in response before sending the body. The response417 Expectation Failed indicates the request should not be continued.

CONTINUE: 1O0,

  [>>
* The requester has asked the server to switch protocols and the server has agreed to do so.

  SWITCHING_PROTOCOLS: 101,

  [>>
* A webDAv request may contain many sub-requests involving file operations, requiring a longtime to complete the request.
* This code indicates that the server has received and is processing the request, but noresponse is available yet.
   * This prevents the client from timing out and assuming the request was lost.

  PROCESSING: 102,

  [>>
   * Standard response for successful HTTp requests.
   * The actual response will depend on the request method used.
In a GET request, the response will contain an entity corresponding to the requested resource.
* In a PosT request, the response will contain an entity describing or containing the resultof the action.

  OK: 200,

  [>>
   * The request has been fulfilled, resulting in the creation of a new resource.

  CREATED: 201,

  [>>
* The request has been accepted for processing, but the processing has not been completed.
The request might or might not be eventually acted upon, and may be disallowed when processing occurs.
   */
  ACCEPTED: 202,

  [>>
   * SINCE HTTP/1.1
   * The server is a transforming proxy that received a 2oo Ok from its origin,
   * but is returning a modified version of the origin's response.

NON_AUTHORITATIVE_INFORMATION: 203,

  [>>
   * The server successfully processed the request and is not returning any content.

  NO_CONTENT: 204,

  [>>
   * The server successfully processed the request, but is not returning any content.
   * Unlike a 2o4 response, this response requires that the requester reset the document view.

  RESET_CONTENT: 205,

  [>>
* The server is delivering only part of the resource (byte serving) due to a range headersent by the client.
   * The range header is used by HTTP clients to enable resuming of interrupted downloads,
   * or split a download into multiple simultaneous streams.

PARTIAL_CONTENT: 2O6,

  [>>
* The message body that follows is an XML message and can contain a number of separateresponse codes,
   * depending on how many sub-requests were made.

  MULTI_STATUS: 207,

  [>>
* The members of a DAv binding have already been enumerated in a preceding part of the(multistatus) response,
   * and are not being included again.

ALREADY_REPORTED: 208,

  [>>
   * The server has fulfilled a request for the resource,
* and the response is a representation of the result of one or more instance-manipulationsapplied to the current instance.

  IM_USED: 226,

  [>>
* Indicates multiple options for the resource from which the client may choose (via agent-driven content negotiation).
   * For example, this code could be used to present multiple video format options,
   * to list files with different filename extensions, or to suggest word-sense disambiguation.

  MULTIPLE_CHOICES: 300,

  [>>
   * This and all future requests should be directed to the given URI.

  MOVED_PERMANENTLY: 301,

  [>>
   * This is an example of industry practice contradicting the standard.
   * The HTTP/1.0 specification (RFc 1945) required the client to perform a temporary redirect
* (the original describing phrase was "Moved Temporarily"), but popular browsers implemented302
* with the functionality of a 303 See Other. Therefore, HTTP/1.1 added status codes 303 and307
   * to distinguish between the two behaviours. However, some Web applications and frameworks
* use the 302 status code as if it were the 303.

  FOUND: 302,

  [>>
   * SINCE HTTP/1.1
* The response to the request can be found under another URI using a GET method.
   * when received in response to a POsT (or PUT/DELETE), the client should presume that
* the server has received the data and should issue a redirect with a separate GET message.

  SEE_OTHER: 303,

  [>>
* Indicates that the resource has not been modified since the version specified by therequest headers If-Modified-Since or If-None-Match.
* In such case, there is no need to retransmit the resource since the client still has apreviously-downloaded copy.

  NOT_MODIFIED: 304,

  [>>
   * SINCE HTTP/1.1
* The requested resource is available only through a proxy the address for which is providedin the response.
* Many HTTP clients (such as Mozilla and Internet Explorer) do not correctly handle responseswith this status code, primarily for security reasons.

  USE_PROXY: 305,

  [>>
   * No longer used. Originally meant "Subsequent requests should use the specified proxy."

  SWITCH_PROXY: 306,

  [>>
   * SINCE HTTP/1.1
* In this case, the request should be repeated with another URI; however, future requestsshould still use the original URI.
* In contrast to how 3o2 was historically implemented, the request method is not allowed tobe changed when reissuing the original request.
   * For example, a PosT request should be repeated using another PosT request.

  TEMPORARY_REDIRECT: 307,

  [>>
   * The request and all future requests should be repeated using another URI.
* 307 and 308 parallel the behaviors of 302 and 301, but do not allow the HTTP method tochange.change.
* So, for example, submitting a form to a permanently redirected resource may continuesmoothly.

  PERMANENT_REDIRECT: 308,

  [>>
   * The server cannot or will not process the request due to an apparent client error
* (e.g., malformed request syntax, too large size, invalid request message framing, ordeceptive request routing).
   */
  BAD_REQUEST: 400,

  [>>
* Similar to 4o3 Forbidden, but specifically for use when authentication is required and hasfailed or has not yet
* been provided. The response must include a www-Authenticate header field containing achallenge applicable to the
* requested resource. See Basic access authentication and Digest access authentication. 4o1semantically means
   * "unauthenticated",i.e. the user does not have the necessary credentials.

  UNAUTHORIZED: 401,

  [>>
* Reserved for future use. The original intention was that this code might be used as part ofsome form of digital
   * cash or micro payment scheme, but that has not happened, and this code is not usually used.
* Google Developers ApI uses this status if a particular developer has exceeded the dailylimit on requests.

PAYMENT_REQUIRED: 402,

  [>>
   * The request was valid, but the server is refusing action.
   * The user might not have the necessary permissions for a resource.

  FORBIDDEN: 403,

  [>>
   * The requested resource could not be found but may be available in the future.
* Subsequent requests by the client are permissible.

  NOT_FOUND: 404,

  [>>
   * A request method is not supported for the requested resource;
* for example, a GET request on a form that requires data to be presented via PosT, or a PuTrequest on a read-only resource.

  METHOD_NOT_ALLOWED: 405,

  [>>
* The requested resource is capable of generating only content not acceptable according tothe Accept headers sent in the request.

  NOT_ACCEPTABLE: 406,

  [>>
   * The client must first authenticate itself with the proxy.

  PROXY_AUTHENTICATION_REQUIRED: 407,

  /**
   * The server timed out waiting for the request.
   * According to HTTP specifications:
* "The client did not produce a request within the time that the server was prepared to wait.The client MAY repeat the request without modifications at any later time."

  REQUEST_TIMEOUT: 408,

  [>>
    * Indicates that the request could not be processed because of conflict in the request,
* such as an edit conflict between multiple simultaneous updates.
   ＊/
  CONFLICT: 409,

  [>>
* Indicates that the resource requested is no longer available and will not be availableagain.
* This should be used when a resource has been intentionally removed and the resource shouldbe purged.
   * Upon receiving a 41o status code, the client should not request the resource in the future.
   * Clients such as search engines should remove the resource from their indices.
* Most use cases do not require clients and search engines to purge the resource, and a "4o4Not Found" may be used instead.

GONE: 410,

  [>>
The request did not specify the length of its content, which is required by the requestedresource.

  LENGTH_REQUIRED: 411,

  [>>
   * The server does not meet one of the preconditions that the requester put on the request.

PRECONDITION_FAILED: 412,

  [>>
* The request is larger than the server is willing or able to process. Previously called"Request Entity Too Large".

PAYLOAD_TO0_LARGE: 413,

  [>>
* The URI provided was too long for the server to process. often the result of too much databeing encoded as a query-string of a GET request,
   * in which case it should be converted to a PosT request.
* Called "Request-URI Too Long" previously.

  URI_TOO_LONG: 414,

  [>>
   * The request entity has a media type which the server or resource does not support.
* For example, the client uploads an image as image/svg+xml, but the server requires thatimages use a different format.

  UNSUPPORTED_MEDIA_TYPE: 415,

  /**
The client has asked for a portion of the file (byte serving), but the server cannot supplythat portion.
* For example, if the client asked for a part of the file that lies beyond the end of thefile.
   * Called "Requested Range Not Satisfiable" previously.
   */
  RANGE_NOT_SATISFIABLE: 416,

  [>>
   * The server cannot meet the requirements of the Expect request-header field.

EXPECTATION_FAILED: 417

  [>>
* This code was defined in 1998 as one of the traditional IETF April Fools' jokes, in RFC2324, Hyper Text Coffee Pot Control Protocol,
* and is not expected to be implemented by actual HTTP servers. The RFC specifies this codeshould be returned by
* teapots requested to brew coffee. This HTTP status is used as an Easter egg in some websites, including Google.com.

  I_AM_A_TEAPOT: 418,

  [>>
* The request was directed at a server that is not able to produce a response (for examplebecause a connection reuse).

  MISDIRECTED_REQUEST: 421,

  [>>
* The request was well-formed but was unable to be followed due to semantic errors.

  UNPROCESSABLE_ENTITY: 422,

  [>>
    The resource that is being accessed is locked.

  LOCKED: 423,

  [>>
   * The request failed due to failure of a previous request (e.g., a PRoPPATCH).

  FAILED_DEPENDENCY: 424,

  [>>
* The client should switch to a different protocol such as TLs/1.O, given in the Upgradeheader field.

  UPGRADE_REQUIRED: 426,

  [>>
   * The origin server requires the request to be conditional.
   * Intended to prevent "the 'lost update' problem, where a client
    * GETs a resource's state, modifies it, and PuTs it back to the server,
   * when meanwhile a third party has modified the state on the server, leading to a conflict."

  PRECONDITION_REQUIRED: 428,

  [>>
* The user has sent too many requests in a given amount of time. Intended for use with rate-limiting schemes.

  T00_MANY_REQUESTS: 429,

  [>>
   * The server is unwilling to process the request because either an individual header field,
   * or all the header fields collectively, are too large.

  REQUEST_HEADER_FIELDS_T0O_LARGE: 431,

  [>>
* A server operator has received a legal demand to deny access to a resource or to a set ofresourcesresources
* that includes the requested resource. The code 451 was chosen as a reference to the novelFahrenheit 451.

  UNAVAILABLE_FOR_LEGAL_REASONS: 451,

  [>>
* A generic error message, given when an unexpected condition was encountered and no morespecific message is suitable.

  INTERNAL_SERVER_ERROR: 50O,

  [>>
* The server either does not recognize the request method, or it lacks the ability to fulfillthe request.
   * Usually this implies future availability (e.g., a new feature of a web-service API).

  NOT_IMPLEMENTED: 501,

/**
* The server was acting as a gateway or proxy and received an invalid response from theupstream server.

  BAD_GATEWAY: 502,

  [>>
   * The server is currently unavailable (because it is overloaded or down for maintenance).
   * Generally, this is a temporary state.

  SERVICE_UNAVAILABLE: 503,

  [>>
* The server was acting as a gateway or proxy and did not receive a timely response from theupstream server.

  GATEWAY_TIMEOUT: 504,

  [>>
   * The server does not support the HTTp protocol version used in the request
   ＊/
  HTTP_VERSION_NOT_SUPPORTED: 505,

  [>>
   * Transparent content negotiation for the request results in a circular reference.

  VARIANT_ALSO_NEGOTIATES: 506,

  [>>
   * The server is unable to store the representation needed to complete the request.

  INSUFFICIENT_STORAGE: 507,

  [>>
   * The server detected an infinite loop while processing the request.

  L00P_DETECTED: 508,

  [>>
   * Further extensions to the request are required for the server to fulfill it.

  NOT_EXTENDED: 510,

  [>>
   * The client needs to authenticate to gain network access.
* Intended for use by intercepting proxies used to control access to the network (e.g.,"captive portals" used
* to require agreement to Terms of Service before granting full Internet access via a wi-Fihotspot).

  NETWORK_AUTHENTICATION_REQUIRED: 511,
as const;

//  / /
                                    EXPORT
[[ ========================================================================= [[

type HttpstatusCodes = Valueof<typeof HttpstatusCodes>;
export default HttpstatusCodes;

```
<!-- CODESCAN_FILE_END -->

---

### 13. 'MockInsuranceProviderAdapter/src/common/utils/date.utils.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/utils/date.utils.ts" type=".ts" size="2039" lines="62" chars="2039" startLine="897" endLine="962" -->
```ts
import { z } from 'zod';

//  / /
                                      TYPES/
//  / /

export type Isostring =
   ${number}-${number}-${number}T${number}:${number}:${number}${string};

export interface PaymentDateoption
  date: string:
  billDay: number;


//  / /
/ /EXEC/ /


export const IsostringSchema = z.iso
datetime()
.transform((value) => value as Isostring);

//  / /
FUNCTIONS
//  / /

[>>
* Return the current-date (or a provided date) as an Isostring.
>[
export function getIsostring(date = new Date()): Isostring {
  return date.toIsostring() as Isostring;


[>>
   Generates a series of payment date options starting from today.
   @param count - Number of date options to generate (default: 3)
@returns Array of payment date options with dates and bill days
>[
export const generatePaymentDateoptions = (
  count: number = 3
): PaymentDateOption[] => {
  const options: PaymentDateOption[] = [];
  const today = new Date();

  for (let i = o; i < count; i++){
    const optionDate = new Date(today);
    optionDate.setDate(optionDate.getDate() + i);

    const year = optionDate.getFullYear();
    const month = String(optionDate.getMonth() + 1).padstart(2, 'o');
    const day = String(optionDate.getDate()).padstart(2, 'o');
    const datestring = '${year}-${month}-${day}';

    options.push(
      date: datestring,
      billDay: optionDate.getDate(),
    }];
  }

  return options;
};

```
<!-- CODESCAN_FILE_END -->

---

### 14. ‘MockInsuranceProviderAdapter/src/common/utils/dev-only.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/utils/dev-only.ts" type=".ts" size="1043" lines="26" chars="1043" startLine="968" endLine="997" -->
```ts
import connectLiveReload from 'connect-livereload';
import type { Express } from 'express';
import livereload from 'livereload';

//  / /
FUNCTIONS
//  / /

[>>
   Development only: refresh the browser when front-end files change, and
   after 'node --watch' restarts the server for a TypeScript change.
>
* Must be registered before the routes that serve html so the reload script
   gets injected into those pages.

export function setupLiveReload(app: Express, watchDirs: string[l): void {
  const server = livereload.createServer();
  server.watch(watchDirs);
  // A new process means the backend just restarted; reload once the browser
  // reconnects so it picks up the new server code.
  server.server.once('connection', () => {
    setTimeout(() => server.refresh('/'), 10o);
  }];
  app.use(connectLiveReload());


```
<!-- CODESCAN_FILE_END -->

---

### 15. 'MockInsuranceProviderAdapter/src/common/utils/validators.ts

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/common/utils/validators.ts" type=".ts" size="278" lines="6" chars="278" startLine="1003" endLine="1012" -->
```ts

/ TYPES//
//  / /

10o9 export type Valueof<T> = T[keyof T];

```
<!-- CODESCAN_FILE_END -->



### 16. ‘MockInsuranceProviderAdapter/src/entities/Agent/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Agent/index.ts" type=".ts" size="96" lines="2" chars="96" startLine="1018" endLine="1023" -->
```ts
export type { LicenseInfo, LicenseInfoResponse, LicensestatesResponse } from './types.ts';

```
<!-- CODESCAN_FILE_END -->



### 17. 'MockInsuranceProviderAdapter/src/entities/Agent/types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Agent/types.ts" type=".ts" size="775" lines="28" chars="775" startLine="1029" endLine="1060" -->
```ts
import type { ResultInfo } from "../common/index.ts";


/ TYPES//


export type LicenseInfo = {
    recordId: string;
    licensestatus: string:
    agentId: string;
    agentName: string;
    licensestate: string;
    limitedLicenseAmount: string:
licenseNumber: string;


export type LicenseInfoResponse =
    resultInfo: ResultInfo;
    payload: LicenseInfo[l;


export type LicensestatesResponse =
    result: ResultInfo;
payload: {
        agentId: string:
        licensedstates: string[l;
    };

```
<!-- CODESCAN_FILE_END -->



### 18. 'MockInsuranceProviderAdapter/src/entities/common/entity-base-types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/common/entity-base-types.ts" type=".ts" size="721" lines="29" chars="721" startLine="1066" endLine="1098" -->
```ts
import type { Isostring } from '#src/common/utils/date.utils.ts';


                                      TYPES


export interface Entity {
  id: string; // @PK
  created: Isostring: // @audit
};

export type ResultInfo =
  code: number;
  message: string;
  errors: stringll;
  itemTotal: number;
  page: number;
  pagesize: number;
  pageTotal: number;
  nextPageurl: string;
  prevPageUrl: string;
  apiver: string:
  correlationId: string:
};

export type GeneralResponse<T> =
  resultInfo: ResultInfo;
  payload: T;

```
<!-- CODESCAN_FILE_END -->

---

### 19. ‘MockInsuranceProviderAdapter/src/entities/common/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/common/index.ts" type=".ts" size="74" lines="1" chars="74" startLine="1104" endLine="1108" -->
```ts
export type { ResultInfo, GeneralResponse  from './entity-base-types.ts';
```
<!-- CODESCAN_FILE_END -->



### 20. 'MockInsuranceProviderAdapter/src/entities/Health/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Health/index.ts" type=".ts" size="48" lines="2" chars="48" startLine="1114" endLine="1119" -->
```ts
export type { InfoResponse } from './types.ts';

```
<!-- CODESCAN_FILE_END -->

---

### 21. MockInsuranceProviderAdapter/src/entities/Health/types.ts

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Health/types.ts" type=".ts" size="1185" lines="42" chars="1185" startLine="1125" endLine="1170" -->
   'ts
6 export type InfoResponse = {
    result: {
        code: number;
        message: string:
        apiver: string:
        correlationId: string;
        errors: unknown[];
    };
    payload: {
        Name: string;
        Version: string:
        APIVersion: string;
        StartTimestamp: string;
        IPAHostService: string:
        Vault: string:
        LifeSA: string:
        LifeAuthPwd: string;
        LifeTokenUrl: string;
        LifeTokenclient: string;
        LifeQuoteService: string:
        LifeApplicationService: string:
        PartnerAPI: string;
        OrganizationAPI: string;
        LifeSubscriptionKey: string;
        SigApiService: string;
        SigApiSubscriptionKey: string:
        EnableMockHealthQuestions: string;
Database: string;
        EventHubEntityStateEndpoint: string:
        EventHubEntityStateName: string;
        FICacheDays: string;
        OrgCacheDays: string:
        FIRecords: number;
        OrgRecords: number;
        MockHealthQuestionSets: number;
        HealthQuestionRecordsCached: number;
        BlobstorageAccount: string:
BlobstorageContainer: string;
        BlobstorageFile: string:
    };


```
<!-- CODESCAN_FILE_END -->



### 22. 'MockInsuranceProviderAdapter/src/entities/Life/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Life/index.ts" type=".ts" size="274" lines="2" chars="274" startLine="1176" endline="1181" -->
   'ts
export type { LifeQuoteRequest, LifeQuotePayload, LifeAppCreateRequest, LifeAppCreatePayload,LifeStartEAppRequest, LifeStartEAppResponse, LifeHealthQuestionsRawPayload, LifeHealthQuestionRaw, LifeAppGetResponse, LifeAppUpdateResponse, LifeAppResponse  from'./types.ts';

```
<!-- CODESCAN_FILE_END -->

---

### 23. 'MockInsuranceProviderAdapter/src/entities/Life/types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Life/types.ts" type=".ts" size="9642" lines="333" chars="9642" startLine="1187" endline="1523" -->
   'ts
import type { ResultInfo } from '#src/entities/common/entity-base-types.ts';

//  / /
QUOTES


export type LifeQuoteRequest = {
serviceProvider?: string; // Service Provider to use (optional). Defaults to 'Trustage', theonly option at the moment.
channel: string; // Channel applied thru (use 'Online' not 'wEB'） (required, defaults to'Online').
  primaryContractNumber: string; // Partner 8-digit contract number (field required).
secondaryContractNumber?: string: // Credit Union 8-digit contract number to attributeapplication to if applicable. Example: 04502863 (Chartway)
residencestateAbbr?: string; // two letter state abbreviation (required if no zip codeprovided).provided).
  residencezipCode?: string; // 5 digit zip code (required if no state abbreviation provided).
  dateOfBirth: string; // date of birth [YYY-MM-DD] (required).
sexAssignedAtBirth: string; // sex at birth ['M' for male, 'F' for female] (required).
tobaccoUse?: boolean; // does the applicant use tobacco products [Yes/No] (optional).
  billingFrequency?: string; // Examples: Monthly, Quarterly, Semiannual, Annual, None
billingMethod?: string; // Examples: ACH, AutomaticWithdraw, CheckFree, CouponBilling,CreditCard, DirectBill, FamilyGroup, GovernmentAllotment, ListBill, NotBilled, PAC, StatementByMail
  minPremium?: number; // Optional
  maxPremium?: number; // Optional
  requestingSystemName?: string; // Example: 'Digital Storefront'
productCode: string; //optional for mocking responses, but not needed for Consumer EligibleQuote request.


export type LifeQuoteCoverageoption =
  billingMethod: string,
billingFrequency: string.
underwritingClassCode: string,
  underwritingDescription: string.
  coveragePremiums: {
coverage: number;
    premium: number;
  }[];


export type LifeQuoteRider = {
  productCode: string,
  typoe: string;
  description: string;
  minimumIssueAge?: number;
  maximumIssueAge?: number;
  minimumCoverageAmount?: number;
  maximumCoverageAmount?: number;
  isEligible: boolean;
  coverageOptions: LifeQuoteCoverageOption[l;


export type LifeQuoteBillingoptions =
  billingMethod: string:
  billingFrequency: string[l;


export type LifeQuoteCoverageoptionsRidersMap = {
  riderName: string;
  rideroptions: {
baseCoverage: number;
    minimumCoverageAllowed: number;
    maximumCoverageAllowed: number;
  }[];


export type LifeQuotePayload = {
  productCode: string;
  calculatedIssueAge: number;
  isEligible: boolean;
ineligibleReason?: string;
  coverageOptions: LifeQuoteCoverageoption[l;
  riders: LifeQuoteRider[l;
  billingOptions: LifeQuoteBillingOptions[l;
  coverageOptionsRidersMap: LifeQuoteCoverageOptionsRidersMap[l:
  isDollarDeviated: boolean;
  dollarDeviatedAmount: number;
  lineofBusiness: string;
  systemProductCode: string;
  perLifeMaxCoverage?: number;
  minimumIssueAge?: number;
  maximumIssueAge?: number;
  minimumCoverageAmount?: number;
  maximumCoverageAmount?: number;
  incrementAmount?: number;


//  / /
CREATE


export type PersonName = {
  firstName?: string;
  middleName?: string:
  lastName?: string:
  suffix?: string;


export type Address =
  address1?: string;
  address2?: string;
  address3?: string;
  city: string:
  stateAbbr?: string;
  zipCode?: string;


export type PersonInsured = {
  name?: PersonName;
  address: Address;
phoneNumber?: string;
  emailAddress?: string:
  tokenizedssN?: string:
  dateofBirth: string;
  sexAtBirth: string;
  tobaccoUse?: boolean;
  usCitizenship?: boolean;
  applicationCertification?: boolean;


export type SecondaryAddressee =
  name?: PersonName;
  address: Address;
  phoneNumber?: string;


export type Beneficiary = {
  name?: PersonName;
  orgName?: string;
address?: Address;
phoneNumber?: string;
  emailAddress?: string:
relationship: string;
  type: string:
  designation: string;
  allocationPercentage?: number;


export type PolicyInfo = {
  carrierName?: string;
  policyNumber?: string:
  surrenderChargeKnown?: boolean;
  surrenderChargePercentage?: string:
  surrenderChargeDollarAmount?: string;
  reasonForReplacement?: string;
  replacementType?: string;
  insuredorAnnuitant?: string;
  typeofCoverage?: string:
  amountofCoverage?: string;
  replacedorFinancing?: string;


export type ReplacementQuestion =
  code: string:
  answer: string:


export type Replacement = {
  existingInsurance?: boolean;
  writtenComparativeInformationRequested?: boolean;
replacementReview?: boolean;
  policies?: PolicyInfo[l:
  additionalQuestions?: ReplacementQuestion[]
  naicNoticeDelivery?: string;
  naicDiscontinuingQuestion?: boolean;
  naicFundsQuestion?: boolean;


export type LifeAppCreateRequest = {
  serviceProvider?: string;

productCode: string; // Product Code of application (required). Examples: 2016 SITERM80, 2021SIWLALB, 2021 SIWLANB, 2017 SITERM80 B2, 2016 GA Whole Life, 2024 MSIWLALB, 2017 SIWLALB, 2018ADD Basic, 2018 ADD Single Contrib, 2018 ADD Family Contrib, 2018 ADD Basic
  coverageAmount: number;
  channel?: string; // Channel applied thru (optional, defaults to 'Web').

  contractNumber?: string:
  externalTrackingId?: string;
  ipAddress?: string;
  createDocuments?: boolean;

agent?: {
    agentId?: string;
    niprNumber?: string:
  };

  insured: PersonInsured;
  secondaryAddressee?: SecondaryAddressee;
  beneficiaries?: Beneficiary[l;
  replacement?: Replacement;

partner?: {
    partnerCode?: string;
    contractNumber?: string;
  };

  creditUnion?: {
    contractNumber?: string;
  };


export type LifeAppCreatePayload = {
  applicationId?: string;
  application?: {
    status?: string;
    substatus?: string;
  };
  premium?: number;
  policyNumber?: string:
  maxCoverage?: number;
underwriting?: {
  status?: string;
  class?: string;
};
insured?: {
  status?: string;
  failedFraudCheckAttempts?: number;
};
billing?: {
  status?: string;
  failedVerificationAttempts?: number;
  billingMethodoptions?:[
    {
      method: string;
      frequencies: [string];
    }
  ];
  firstPaymentDateOptions?: [
    {
date: string;
billDay: number;


    firstPaymentDateOptionsCreditCard?: [
      {
date: string;
billDay: number;
      }
    ];
  };
  documents?: any;


export type LifeAppCreateResponse :
  result: ResultInfo;
  payload: LifeAppCreatePayload;


//  / /
/ /STATUS//


export type LifeApplicationstatusPayload = {
  applicationId: string:
  application: {
    status: string;
    substatus: string;
  };
  underwriting: {
    status: string;
  };
insured: {
    status: string;
  };


export type LifeAppResponse =
  result: ResultInfo;
  payload: LifeApplicationstatusPayload;


export type LifeAppGetResponse = LifeAppResponse;
export type LifeAppUpdateResponse = LifeAppResponse;
//  / /
                                  CREATEE-APP//



export type LifestartEAppRequest = LifeAppCreateRequest & {
  appSource?: string;
  partnerCode?: string;

  agentId?: string;
  urls?: {
    successRedirectUrl?: string;
    declineRedirectUrl?: string;
    sourceurl?: string;
    startoverUrl?: string:
    prescriptionDeclineRedirectUrl?: string:
  };
  phoneNumbers?: {
headerPhoneNumber?: string;
    confirmationPhoneNumber?: string:
    contactPhoneNumber?: string;
    declinePhoneNumber?: string;
  };


export type ValidationError = {
  type: string:
  title: string;
detail?: string;
  propertyName: string;


export type LifestartEAppResponse = {
  status: number,
  applicationId: string:
  url: string;
  errors?: ValidationError[l;



/ /HEALTH QUESTIONS RAW//
//  / /

export type LifeHealthQuestionRaw = {
  questionId: string;
  description: string;
  answerType: string;
  isRequired: boolean;
  condition?: string;


export type LifeHealthQuestionsRawPayload = {
  productCode: string;
  stateAbbr: string;
  questions: LifeHealthQuestionRaw[];



SUBMIT APPLICATION


export type LifeSubmitApplicationPayload = {
  status: string:
  substatus?: string;


```
<!-- CODESCAN_FILE_END -->



### 24. ‘MockInsuranceProviderAdapter/src/entities/organization/index.ts

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Organization/index.ts" type=".ts" size="78" lines="2" chars="78" startLine="1529" endLine="1534" -->
   'ts
export type { OrganizationInfo, OrganizationInfoResponse } from './types.ts';

```
<!-- CODESCAN_FILE_END -->

---

### 25. 'MockInsuranceProviderAdapter/src/entities/organization/types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Organization/types.ts" type=".ts" size="1493" lines="52" chars="1493" startLine="1540" endline="1595" -->
   'ts
import type { ResultInfo } from "../common/index.ts";


/ TYPES//


export type OrganizationInfo =
  contractNumber: string;
  marketingName: string:
  operationalName: string:
  legalName: string;
  mailPrimaryLine: string:
  mailcity: string;
  mailstateAbbreviation: string;
  mailzip: string;
  webAddress: string;
  phoneNumber: string;
  faxNumber: string;
  organizationType: string;
};

export type OrganizationInfoResponse =
    resultInfo: ResultInfo;
    payload: OrganizationInfo;


/**
* Example response from the API for a user entity.

  "result": {
    "code":"o,",
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors":[]
  },
  "payload": {
    "contractNumber":"04502863",
    "marketingName": "Chartway Credit Union",
    "operationalName": "Chartway Credit Union",
    "legalName": "Chartway Federal Credit Union",
    "mailPrimaryLine": "5700 Cleveland St",
"mailCity": "Virginia Beach",
    "mailstateAbbreviation": "VA",
    "mai1Zip":"23462-1752",
    "webAddress": "http://www.chartway.com",
    "phoneNumber":"7575521000",
    "faxNumber":"7576718705",
    "organizationType": "CreditUnion"
  }


```
<!-- CODESCAN_FILE_END -->

---

### 26. ‘MockInsuranceProviderAdapter/src/entities/Partner/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Partner/index.ts" type=".ts" size="135" lines="6" chars="135" startline="1601" endline="1610" -->
  'ts
export type {
  FinancialInstitution,
  FinancialInstitutionResponse,
  MetadataResponse,
  CarriersResponse,
} from './types.ts';
```
<!-- CODESCAN_FILE_END -->



### 27. 'MockInsuranceProviderAdapter/src/entities/Partner/types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/Partner/types.ts" type=".ts" size="848" lines="33" chars="848" startline="1616" endline="1652" -->
   ts
import type { ResultInfo } from "../common/index.ts";

/ /TYPES/
//  / /

export type FinancialInstitution =
  routingNumber: string:
  name: string:
  addressLine1: string;
  city: string:
  state: string;
  postalCode: string;
  phoneNumber: string;
};

export type FinancialInstitutionResponse =
  result: ResultInfo;
  payload: FinancialInstitution;


export type MetadataResponse =
  result: ResultInfo;
  payload:{
    contractNumber: string;
    partnerCode: string:
    displayName: string:
  };


export type CarriersResponse = {
  result: ResultInfo;
  payload: string[l;

```
<!-- CODESCAN_FILE_END -->



### 28. 'MockInsuranceProviderAdapter/src/entities/VoiceSignature/index.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/VoiceSignature/index.ts" type=".ts" size="122" lines="6" chars="122" startLine="1658" endLine="1667" -->
   'ts
export type {
  SessionResponse,
  StartResponse,
  VoiceStatusComponent,
VoicestatusResponse,
from './types.ts';
```
<!-- CODESCAN_FILE_END -->

---

### 29. 'MockInsuranceProviderAdapter/src/entities/Voicesignature/types.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/entities/VoiceSignature/types.ts" type=".ts" size="637" lines="32" chars="637" startLine="1673" endLine="1708" -->
  'ts
export type StartResponse = .
  id: number;
  status: string:
  phoneNumber: string;
  accessCode: string;


export type SessionResponse =
  id: number;
  status: string:
  substatus: string;
  phoneNumber: string;
  accessCode: string;
  expirationUTCTimestamp: string:
  metadata: Record<string, string>[];
  callback: { url: string };
  requestingsystem: string;


export type VoicestatusComponent =
  name: string:
  description: string;
  status: string:


export type VoicestatusResponse =
  name: string:
  description: string;
  status: string:
  components: VoiceStatusComponent[];


```
<!-- CODESCAN_FILE_END -->



### 30. ‘MockInsuranceProviderAdapter/src/repos/MockRepo.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/repos/MockRepo.ts" type=".ts" size="1202" lines="34" chars="1202" startLine="1714" endLine="1751" -->
1715^'ts
import fs from 'node:fs/promises';
import path from 'node:path';
import logger from 'jet-logger';

export const readResponse = async <T>(directory: string, fileName: string): Promise<T> =>
  logger.info('Reading response from $(path.join(directory, fileName)}');
  const response = await fs.readFile(
    path.join(directory, fileName),
    'utf8',
  };
  return JsoN.parse(response) as T:


export const replaceTokens = <T>(
  response: T,
  tokens: readonly string[l,
  values: readonly string[],
=>
  if (tokens.length !== values.length) {
    throw new Error('Must provide the same number of tokens and values.');
  }
  if (tokens.some(token => token.length === 0)) {
    throw new Error('Must provide replacement tokens.');
  }

  let jsonstring = JsoN.stringify(response):
  tokens.forEach((token, index) => {
    // escape the token as it appears in serialized JsoN; slicing off the surrounding quotes
const escapedToken = JsoN.stringify(token).slice(1, -1);
    const escapedValue = JsoN.stringify(values[index]).slice(1, -1);
    jsonstring = jsonstring.replaceAll(escapedToken, () => escapedValue);
  }];
  return JsoN.parse(jsonstring) as T;

```
<!-- CODESCAN_FILE_END -->



### 31. ‘MockInsuranceProviderAdapter/src/responses/agent/getLicenseInfo.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/agent/getLicenseInfo.json" type=".json" size="672" lines="29" chars="672" startLine="1757" endLine="1789" -->
  'json

  "result": {
    "code":"o,",
    "message": "success",
    "apiVer": "1.0.0",
    "correlationId": "efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload":[
    {
      "recordId": 2943,
      "licensestatus": "Active",
      "agentId":"53699",
      "agentName": "BOB R SMITH",
      "licensestate": "NH",
"limitedLicenseAmount": "$o.0o"
      "licenseNumber": "6377992"
    },
    {
      "recordId": 2944,
      "licensestatus": "Active",
      "agentId":"53699",
      "agentName": "BOB R SMITH",
      "licensestate": "vt",
      "limitedLicenseAmount": "so.0o",
'1icenseNumber":"892469"
    }
  ]

```
<!-- CODESCAN_FILE_END -->

---

### 32. ‘MockInsuranceProviderAdapter/src/responses/agent/getLicenseStates.json

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/agent/getLicensestates.json" type=".json"size="293" 1lines="18" chars="293" startLine="1795" endLine="1816" -->
"json

  "result": {
    "code":"o,",
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors":[]
  },
  "payload": {
    "agentId":"12345",
    "licensedstates":[
      "WI",
      "Il",
      "MN"
    ]
  }


```
<!-- CODESCAN_FILE_END -->

--.

### 33.‘MockInsuranceProviderAdapter/src/responses/health/health.json'

<!-- CoDESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/health/health.json"type=".json" size="11" lines="2" chars="11" startLine="1822" endline="1827" -->
   'json
"Healthy"

```
<!-- CODESCAN_FILE_END -->



### 34. ‘MockInsuranceProviderAdapter/src/responses/health/info.json

<!-- CoDESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/health/info.json"type=".json" size="1661" lines="42" chars="1661" startLine="1833" endline="1878" -->
   'json

"result": {
  "code": O,
  "message": "Success",
  "apiVer":"1.0.0",
  "correlationId": "mock-correlation-id",
  "errors": []
},
"payload": {
  "Name": "mock-insurance-provider-adapter",
  "Version": "1.0.0",
  "APIVersion": "1.0.0",
  "StartTimestamp":"2026-01-01T00:00:00.000Z",
  "IPAHostService": "http://mock-ipa-service/dlxapi/mock-insurance-provider-adapter-service",
  "Vault": "mock-vault",
  "LifeSA": "MOCK-LIFE-SA",
  "LifeAuthPwd": "Synthetic mock credential",
   "LifeTokenUrl":"https://mock-auth.example.invalid/token",
   "LifeTokenclient": "mock-life-token-client",
  "LifeQuoteService": "https://mock-quote.example.invalid",
  "LifeApplicationService": "https://mock-application.example.invalid",
  "PartnerAPI": "https://mock-partner.example.invalid",
  "OrganizationAPI": "https://mock-organization.example.invalid",
    "LifeSubscriptionKey": "mock-life-subscription-key",
    "SigApiService": "https://mock-signature.example.invalid",
    "SigApiSubscriptionKey": "mock-signature-subscription-key",
    "EnableMockHealthQuestions": "true",
    "Database": "mock-database.example.invalid - mock_insurance_adapter",
    "EventHubEntityStateEndpoint": "mock-eventhub.example.invalid",
"EventHubEntityStateName": "mock-entity-state-eventhub",
    "FICacheDays":"7",
    "OrgCacheDays":"7",
    "FIRecords": 16,
    "orgRecords": 7.
    "MockHealthQuestionSets": 6,
    "HealthQuestionRecordsCached": 4,
    "BlobstorageAccount": "mock-storage-account",
    "BlobstorageContainer": "mock-insurance-app",
    "BlobstorageFile": "mock-test-file"
  }


```
<!-- CODESCAN_FILE_END -->

---

### 35.'MockInsuranceProviderAdapter/src/responses/life/lifeAppCreate.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifeAppCreate.json" type=".json" size="948" 1lines="42" chars="948" startLine="1884" endLine="1929" -->
  'json

  "result": {
    "code": O,
    "message": "Success",
    "apiVer":"1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
   "payload": {
    "applicationId":"{{externalAppId}}",
    "application": {
      "status": "InProgress",
      "substatus": "InProgress"
    },
"premium": 6.5,
"maxCoverage": 100000,
"underwriting": {
  "status": "Incomplete"

"insured": {
  "status": "Incomplete",
  "failedFraudCheckAttempts": 0
},
"billing": {
  "status": "Incomplete",
  "failedVerificationAttempts": O,
"billingMethodoptions":

"method": "ACH",
"frequencies":
"Annual"
        "Monthly",
        "Quarterly",
        "SemiAnnual"
      ]
        }
      ],
      "firstPaymentDateoptions":[],
"firstPaymentDateoptionsCreditCard": []
    }
  }

```
<!-- CODESCAN_FILE_END -->

---

### 36. ‘MockInsuranceProviderAdapter/src/responses/life/lifeApplication.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifeApplication.json" type=".json" size="438" 1lines="23" chars="438" startLine="1935" endLine="1961" -->
   json
{
  "result": {
    "code": O.
    "message": "Success",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "apiVer":"1.0.0",
    "errors":[]

  "payload": {
    "applicationId":"{{appId}}",
    "application": {
      "status": "InProgress",
      "substatus": "InProgress"
    },
    "underwriting": {
      "status": "Incomplete"
    },
     "insured": {
      "status": "Approved"
    }
  }


```
<!-- CODESCAN_FILE_END -->

---

### 37. ‘MockInsuranceProviderAdapter/src/responses/life/lifeHealthQuestionsRaw.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifeHealthQuestionsRaw.json" type=".json" size="15527" lines="415" chars="15525" startLine="1967" endLine="2385" -->
   'json

  "result": {
    "code": O,
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors":[]
  },
   "payload": {
    "productCode": "2024 MSIWLALB",
    "stateAbbr": "WI",
    "questions":[
        {
            "questionId": "Q_Med_Tobacco",
"description": "Have you used tobacco or nicotine products within the past 12 months?",
            "isRequired": true,
            "condition": "",
"answerType": "RADIO_OPTION"
        },
        {
            "questionId": "Q_Med_Reckless_Driving",
"description": "within the past 5 years have you had 2 or more convictions of reckless driving or driving under the influence?",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"

        {
"questionId": "Q_Med_NormalActivities"
"description": " Do you require assistance or supervision with activities of daily living such as dressing, bathing, cooking, cleaning, or shopping?",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
            "questionId": "Q_Med_Requiredoxygen",
"description": "Have you been advised by a medical professional to use, or do you require the use of, oxygen?",
            "isRequired": true,
"condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
            "questionId": "Q_Med_Wheelchair",
"description": "Have you been advised by a medical professional to use, or do you require permanent use of, a wheelchair or mobility scooter?",
            "isRequired": true,
"condition": ""
"answerType":"RADIO_OPTION"

        {
            "questionId": "Q_Med_Hospitalized",
"description": "Are you currently, or within the past 3 months have you been advised by a medical professional to be confined in a hospital, nursing facility, or receive hospicecare?",care?",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
"questionId": "Q_Med_ReceivingDialysis"
            "description": "Are you currently receiving dialysis?",
            "isRequired": true,
            "condition": "",
            "answerType":"RADIO_OPTION"
        },
        {
            "questionId": "Q_Med_Incomplete_Test",
"description": "within the past 6 months, have you been advised by a medical professional to have surgery, diagnostic testing (other than for HIv), or any procedure whichyou have not completed, or the results are unknown?",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
            "questionId":"Q_Med_Past5Years_A",
"description": "within the past 5 years, has a medical professional diagnosed you with, treated you for, recommended treatment or medication, or have you been hospitalized forany of the following:",
            "isRequired": true,
            "condition": "",
            "answerType":"RADIO_OPTION"
        },

            "questionId": "Q_SubMed_ALs",
            "description": "Als (Lou Gehrig's)",
            "isRequired": false,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Dementia",
            "description": "Alzheimer's Disease, Dementia or Memory Loss",
"isRequired": false,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Cancer",
            "description": "Cancer (excluding Basal or Squamous Cell Skin Cancer)",
            "isRequired": false,
            "condition": "",
            "answerType": "CHECKBOX_LIST"

        {
            "questionId":"Q_SubMed_CirrhosisLiver",
            "description": "Cirrhosis of the Liver",
            "isRequired": false,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Alcohol_Drug",
"description": "Drug or Alcohol Abuse, including having been advised by a medical professional to seek treatment or counseling which may or may not have been completed",
            "isRequired": false,
            "condition": "",
            "ansWerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Muscular_Dystrophy",
            "description": "Muscular Dystrophy",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Schizophrenia",
            "description": "Schizophrenia",
            "isRequired": false,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
             "questionId":"Q_SubMed_Suicide_Attempt",
            "description": "Suicide Attempt",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Label_Med_Past5Years_B",
"description": "within the past 5 years, has a medical professional diagnosed you with, treated you for, recommended treatment or medication, or have you been hospitalized forany of the following:",
            "isRequired": false,
"condition": ""
            "answerType": "FREE_TEXT"
        },
        {
            "questionId": "Q_SubMed_Heart",
"description": "Cardiovascular or Heart Disease (excluding High Blood Pressure) (if yes, check all that apply)",
            "isRequired": false,
            "condition": "",
"answerType":"RADIO_OPTION"
        },
        {
            "questionId":"Q_SubMed_Heart_Attack",
"description": "Heart Attack, Heart Blockage, Bypass Graft, or Stent Placement'
            "isRequired": true,
            "condition": "",
"answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Heart_Valve_Replacement",
            "description": "Heart Valve Replacement",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Heart_Cardiomyopathy",
            "description": "Cardiomyopathy or Congestive Heart Failure (CHF)",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Heart_Pulmonary_Hypertension",
            "description": "Pulmonary Hypertension",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Heart_Rhythm_Disorder",
"description": "Heart Rhythm Disorder (Atrial Fibrillation (AFib), Tachycardia, Bradycardia)",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_Heart_Other",
            "description": "other (please specify)",
            "isRequired": true,
            "condition": "",
"answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Heart_Other_Free_Text",
            "description": "other free text",
            "isRequired": true,
            "condition": "",
            "answerType": "FREE_TEXT"
        },
        {
"questionId":"Q_SubMed_Diabetes"
            "description": "Diabetes (if yes, check all that apply)",
            "isRequired": false,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
             "questionId":"Q_SubMed_Diabetes_Diet",
            "description": "Diet or Exercise Control only (no medication)",
            "isRequired": true,
"condition": ""
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Diabetes_Oral_Medication",
            "description": "oral Medication (non-insulin)",
            "isRequired": true,
            "condition": "",
"answerType": "CHECKBOX_LIST"
        },

            "questionId":"Q_SubMed_Diabetes_Insulin",
"description":"Insulin (oral and/or injectable)"
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicBrain_Spinal",
"description": "Disorder of the Brain or Spinal Nerves (if yes, check all that apply)",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
             "questionId":"Q_SubMed_ChronicBrain_Spinal_Epilepsy",
            "description": "Epilepsy or other Seizure Disorder",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"

        {
            "questionId": "Q_SubMed_ChronicBrain_Spinal_TIA",
            "description": "Transient Ischemic Attack (TIA or Ministroke)",
"isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_ChronicBrain_Spinal_Stroke",
"description":"stroke"
"isRequired": true,
"condition": ""
"answerType": "CHECKBOX_LIST"

        {
            "questionId": "Q_SubMed_ChronicBrain_Spinal_Multiple_Sclerosis",
            "description": "Multiple Sclerosis",
            "isRequired": true,
            "condition": "",
"answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicBrain_Spinal_Parkinson",
            "description": "Parkinson's Disease",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
"questionId":"Q_SubMed_ChronicBrain_Spinal_Aneurysm"
            "description": "Aneurysm or Tumor",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_ChronicBrain_Spinal_Other",
            "description": "other (please specify)",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicBrain_Spinal_Other_Free_Text",
            "description": "other free text",
            "isRequired": true,
            "condition": "",
            "answerType": "FREE_TEXT"
        },
        {
            "questionId":"Q_SubMed_ChronicLung",
            "description": "Lung or Breathing Disorder (if yes, check all that apply)",
            "isRequired": false,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
            "questionId": "Q_SubMed_ChronicLung_Asthma",
            "description": "Asthma requiring daily treatment",
"isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicLung_CoPD",
            "description": "coPD or Emphysema",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"

        {
             "questionId": "Q_SubMed_ChronicLung_Fibrosis",
            "description": "Sarcoidosis or Fibrosis",
            "isRequired": true,
            "condition": "",
            "answerType":"CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicLung_Other",
"description": "other (please specify)"
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_ChronicLung_Other_Free_Text",
            "description": "other free text",
            "isRequired": true,
            "condition": "",
"answerType": "FREE_TEXT"
        },

            "questionId":"Q_SubMed_Mental",
            "description": "Mental Health Condition (if yes, check all that apply)",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
"questionId": "Q_SubMed_Mental_Depression"
            "description": "Depression or Anxiety",
"isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId":"Q_SubMed_Mental_Bipolar",
            "description": "Bipolar Disorder",
            "isRequired": true,
"condition": ""
"answerType": "CHECKBOX_LIST"


"questionId": "Q_SubMed_Mental_other"
            "description": "other (please specify)",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },

            "questionId": "Q_SubMed_Mental_other_Free_Text",
            "description": "other free form text",
            "isRequired": true,
            "condition": "",
            "answerType": "FREE_TEXT"
        },
        {
            "questionId": "Q_SubMed_ChronicLiver",
            "description": "Liver Disease (if yes, check all that apply)",
"isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
            "questionId": "Q_SubMed_ChronicLiver_Hepatitis",
            "description": "Hepatitis",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"

        {
            "questionId": "Q_SubMed_ChronicLiver_Hemochromotosis",
            "description": "Hemochromotosis",
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_ChronicLiver_Other",
"description": "other (please specify)"
            "isRequired": true,
            "condition": "",
            "answerType": "CHECKBOX_LIST"
        },
        {
            "questionId": "Q_SubMed_ChronicLiver_other_Free_Text",
            "description": "other free form text",
            "isRequired": true,
            "condition": "",
"answerType": "FREE_TEXT"
        },
        {
            "questionId": "Q_SubMed_ChronicKidney",
            "description": "Chronic kidney disease",
            "isRequired": false,
            "condition": "",
            "answerType": "RADIO_OPTION"
        },
        {
"questionId": "Q_SubMed_HIVAIDS"
            "description": "HIV or AIDs",
            "helpText": "NA_FL",
            "isRequired": true,
            "condition": "",
            "answerType": "RADIO_OPTION"
        }
    ]
  }

```
<!-- CODESCAN_FILE_END -->

---

### 38.'MockInsuranceProviderAdapter/src/responses/life/lifeQuote.json'

<!-- CoDESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifeQuote.json"type=".json" size="6072" lines="205" chars="6072" startLine="2391" endline="2599" -->
  json

  "result": {
    "code": O,
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId": "efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
  "errors": []
},
"payload": {
  "quotes":[
    {
      "productCode": "2024 MSIWLALB",
      "calculatedIssueAge": 34,
      "isEligible": true,
      "ineligibleReason": null,
      "lineofBusiness": "Life",
      "systemProductCode": "ISWLM2o",
      "coverageoptions":[
        {
          "billingMethod":"ACH",
"billingFrequency":"Monthly"
"underwritingClassCode": "sT"
"underwritingDescription": "Preferred Non-Tobacco"
          "coveragePremiums":[

"coverage": 5000,
              "premium": 4.5
            },

                "coverage": 10000,
                 "premium": 6.5
              }
            ]
          },
          {
            "billingMethod":"ACH",
            "billingFrequency": "Quarterly",
            "underwritingClassCode": "sT",
            "underwritingDescription": "Preferred Non-Tobacco",
            "coveragePremiums":[
              {
"coverage": 5000,
                "premium": 13.5
              },
              {
                "coverage": 10000,
                 "premium": 19.5
              }
            ]
          },
          {
"billingMethod": "ACH"
            "billingFrequency": "Semiannual",
            "underwritingClassCode": "sT",
            "underwritingDescription": "Preferred Non-Tobacco",
"coveragePremiums":[
              {
                "coverage": 5000,
                "premium": 27.0
              },
              {
"coverage": 10000,
                "premium": 39.0
              }
            ]
          },
          {
            "billingMethod": "ACH",
            "billingFrequency":"Annual",
            "underwritingClassCode": "sT",
            "underwritingDescription": "Preferred Non-Tobacco",
"coveragePremiums":[
              {
                "coverage": 5000,
                "premium": 54.0
              },
              {
"coverage": 10000,
                "premium": 78.0
              }
            ]
          }
        ],
        "riders":[
          {
            "productCode":"ISRDADB24",
            "type":"ADB",
            "description": "Accidental Death Benefit",
            "minimumIssueAge": 18,
            "maximumIssueAge": 63,
            "minimumCoverageAmount": 5000,
            "maximumCoverageAmount": 100000,
            "isEligible": true,
            "coverageoptions":[
              {
                "billingMethod":"ACH",
                "billingFrequency":"Monthly",
                "underwritingClassCode": "sT",
                "underwritingDescription": "Preferred Non-Tobacco",
                "coveragePremiums":[
                  {
                     "coverage": 5000,
                     "premium": 1.0
                  },
                  {
                     "coverage": 10000,
                     "premium": 2.0
                  }
                ]
              },
              {
"billingMethod":"ACH"
                "billingFrequency":"Quarterly",
                "underwritingClassCode": "sT",
                "underwritingDescription": "Preferred Non-Tobacco",
                "coveragePremiums":[
                  {
                     "coverage": 5000,
                     "premium": 3.0
                  },

"coverage": 10000,
                     "premium": 6.0

                ]
              },
              {
                "billingMethod": "ACH",
                "billingFrequency": "Semiannual",
                "underwritingClassCode": "sT",
                "underwritingDescription": "Preferred Non-Tobacco",
"coveragePremiums":[
                  {
                     "coverage": 5000,
                     "premium": 6.0
                  },
                  {
"coverage": 10000,
                     "premium": 12.0
                  }
                ]

              {
                "billingMethod": "ACH",
                "billingFrequency":"Annual",
                "underwritingClassCode": "sT",
                "underwritingDescription": "Preferred Non-Tobacco",
                "coveragePremiums":[
                  {
                     "coverage": 5000,
                     "premium": 12.0

                  {
                     "coverage": 10000,
                     "premium": 24.0
                  }
                ]
              }
            ]
          }
        ],
"billingoptions":
          {
            "billingMethod":"ACH",
            "billingFrequencies":[
              "Monthly",
              "Quarterly",
              "Semiannual",
              "Annual"
            ]
          },
          {
             "billingMethod": "CreditCard",
            "billingFrequencies":[
              "Monthly",
              "Quarterly",
              "Semiannual",
              "Annual"
            ]
          }
        ],
        "coverageOptionsRidersMap": [
          {
            "riderName":"ADB",
            "rideroptions":[
              {
                "baseCoverage": 5000,
                "minimumCoverageAllowed": 5000,
                "maximumCoverageAllowed": 100000
              }
            ]
          }
        ],
        "isDollarDeviated": false,
        "dollarDeviatedAmount": O,
        "perLifeMaxCoverage": 1000000,
        "minimumIssueAge": 18,
        "maximumIssueAge": 63,
        "minimumCoverageAmount": 5000,
        "maximumCoverageAmount": 100000,
         "incrementAmount": 1000
      }
    ]
  }

```
<!-- CODESCAN_FILE_END -->

---

### 39. ‘MockInsuranceProviderAdapter/src/responses/life/lifestartEApp.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifestartEApp.json" type=".json" size="392" 1lines="15" chars="392" startLine="2605" endLine="2623" -->
  'json
{
  "result": {
    "code": O.
    "message": "Success",
    "apiVer":"1.0.0",
    "correlationId": "efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload": {
    "status": 200,
    "applicationId":"CUNA17127598",
"url": "https://apply.trustagedemo.com/eapp/trustageRequest? cunaid=To0FGVYiehDbVUP6dxK3ND9P%2B2xGpvZ1z4mZ7cD4ohM%3D",
    "errors": []
  }

```
<!-- CODESCAN_FILE_END -->



### 40. 'MockInsuranceProviderAdapter/src/responses/life/lifeSubmitApplication.json

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/life/lifeSubmitApplication.json" type=".json" size="282" 1lines="15" chars="282" startLine="2629" endLine="2647" -->
json
{
  "result": {
    "code": O.
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors":[]
  },
   "payload": {
    "body": {
      "appstatus": "Approved",
      "appSubstatus": "Submitted"
    }
  }

```
<!-- CODESCAN_FILE_END -->

---

### 41. ‘MockInsuranceProviderAdapter/src/responses/organization/getorganizationInfo.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/organization/getorganizationInfo.json" type=".json" size="636" lines="23" chars="636" startLine="2653" endLine="2679" -->
   json

  "result": {
    "code": "o,",
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload": {
    "contractNumber":"01508271",
    "marketingName": "SelectQuote",
    "operationalName":"SelectQuote",
    "legalName": "SelectQuote",
    "mailPrimaryLine": "5700 Cleveland St",
    "mailCity": "Virginia Beach",
    "mailstateAbbreviation": "VA",
    "mai1Zip":"23462-1752",
    "webAddress": "http://www.selectquote.com",
    "phoneNumber":"7575521000",
"faxNumber":"7576718705"
    "organizationType": "Partner"
  }

```
<!-- CODESCAN_FILE_END -->

---

### 42. 'MockInsuranceProviderAdapter/src/responses/partner/getCarriers.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/partner/getCarriers.json" type=".json" size="242" lines="14" chars="242" startLine="2685" endline="2702" -->
  json
{
  "result": {
    "code": O,
    "message": "success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload":[
        "carrier1",
        "carrier2"



```
<!-- CODESCAN_FILE_END -->



### 43. 'MockInsuranceProviderAdapter/src/responses/partner/getFinancialInstitution.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/partner/getFinancialInstitution.json" type=".json" size="415" lines="18" chars="415" startLine="2708" endline="2729" -->
   'json

  "result": {
    "code": O.
    "message": "Success",
"apiVer": "1.0.0"
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
   "payload": {
    "routingNumber": "123456789",
    "name": "MOCK FEDERAL CREDIT UNION",
    "addressLine1": "123 TEST STREET",
    "city": "MADISON",
    "state": "WI",
    "postalCode": "53703",
    "phoneNumber":"6085550100"
  }

```
<!-- CODESCAN_FILE_END -->

---

### 44. ‘MockInsuranceProviderAdapter/src/responses/partner/getMetadata.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/partner/getMetadata.json" type=".json" size="291" 1lines="14" chars="291" startLine="2735" endLine="2752" -->
  'json

  "result": {
    "code": O.
    "message": "Success",
    "apiVer":"1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
   "payload": {
    "contractNumber":"12345678",
    "partnerCode": "TRUSTAGE",
    "displayName": "Trustage"
  }

```
<!-- CODESCAN_FILE_END -->



### 45. 'MockInsuranceProviderAdapter/src/responses/voice-signature/session_successful.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/voice-signature/session_successful.json" type=".json" size="714" lines="29" chars="714" startLine="2758" endLine="2790" -->
  'json

  "result": {
    "code": O,
    "message": "Success",
    "apiVer":"1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload": {
    "id": 57642,
    "status": "Completed",
    "substatus": "AllPartiesRecorded",
    "phoneNumber":"5551234567",
    "accessCode":"123456",
"expirationUTCTimestamp": "2027-05-22T09:14:17-05:00"
    "metadata":[
      {
        "policyNumber": "12345678",
        "applicationId":"54275464352",
        "productCode": "2024 MSIWLALB",
        "issuestate":"IL"
      }
    ],
    "callback":{
      "url": "https://api.example.com/voice/callback"
    },
    "requestingSystem": "FICUS eApp"
  }

```
<!-- CODESCAN_FILE_END -->



### 46. 'MockInsuranceProviderAdapter/src/responses/voice-signature/status_successful.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/voice-signature/status_successful.json" type=".json" size="719" lines="33" chars="719" startline="2796" endLine="2832" -->
   'json

  "result": {
    "code": O,
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors":[]
  },
   "payload":[
    {
      "name": "PROGRAMMABLE VOICE US1",
      "description": "",
      "status": "operational",
      "components":[

"name": "Recording US1"
"description":"Recording"
"status": "operational"


          "name": "TwiML US1",
          "description": "",
          "status": "operational"
        },
        {
          "name": "Voice REST API US1",
"description": ""
          "status": "operational"
        }
      ]
    }
  ]

```
<!-- CODESCAN_FILE_END -->

---

### 47. 'MockInsuranceProviderAdapter/src/responses/voice-signature/successful.json'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/responses/voice-signature/successful.json" type=".json" size="299" lines="15" chars="299" startline="2838"endLine="2856" -->
   'json
{
  "result": {
    "code": O.
    "message": "Success",
    "apiVer": "1.0.0",
    "correlationId":"efc0bf7b-05f5-43d3-99b6-df207d7d46dd",
    "errors": []
  },
  "payload": {
    "id": 57642,
    "status":"Pending",
    "phoneNumber":"5551234567",
    "accessCode": "123456"
  }

```
<!-- CODESCAN_FILE_END -->



### 48. 'MockInsuranceProviderAdapter/src/routers/agent.router.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/routers/agent.router.ts" type=".ts" size="1699" lines="41" chars="1699" startline="2862" endline="2906" -->
   'ts
import  Router  from 'express';

import HttpstatusCodes from '#src/common/constants/HttpstatusCodes.ts';
import Paths from '#src/common/constants/Paths/index.ts';
import AgentService from '#src/services/AgentService.ts';


CONSTANTS


// Shorthand for the path strings
const P = {
  LICENSE_GET: Paths.Agents.LicenseInfoGet.PATH,
  LICENSE_STATES_GET: Paths.Agents.LicenseStatesGet.PATH,
} as const;


                                     EXEC
[[ ========================================================================= [[

const router = Router();

// Get license info by agent id
router.get<{ agentId: string }>(P.LICENSE_GET, async (req, res) => {
  const { agentId } = req.params;
  const licenseInfo = await AgentService.getLicenseInfo(agentId);
  res.status(HttpstatusCodes.Ok).json(licenseInfo);
}];

router.get< agentId: string }>(P.LICENSE_STATES_GET, async (req, res) =>
  const { agentId } = req.params;
  const licensestates = await AgentService.getLicensestates(agentId);
  res.status(HttpstatusCodes.Ok).json(licensestates):



                                    EXPORT
//  / /

export default router;

```
<!-- CODESCAN_FILE_END -->

---

### 49. 'MockInsuranceProviderAdapter/src/routers/api.router.ts'

<!-- CODESCAN_FILE_START path="MockInsuranceProviderAdapter/src/routers/api.router.ts" type=".ts" size="1421" lines="34" chars="1421" startLine="2912" endline="2949" -->
   ts
import { Router } from 'express';

import Paths from '#src/common/constants/Paths/index.ts';


import healthRouter from './health.router.ts';
import agentRouter from './agent.router.ts';
import partnerRouter from './partner.router.ts';
import organizationRouter from './organization.router.ts';
import lifeRouter from './life.router.ts';
import voicesignatureRouter from './voice-signature.router.ts';
import documentsRouter from './documents.router.ts';


EXEC


const apiRouter = Router();

// Add more routers as your app grows (e.g. 'postsRouter')
apiRouter.use(Paths.Health.PATH, healthRouter);
apiRouter.use(Paths.Agents.PATH, agentRouter);
apiRouter.use(Paths.Partner.PATH, partnerRouter);
apiRouter.use(Paths.Organization.PATH, organizationRouter)
apiRouter.use(Paths.Life.PATH, lifeRouter);
apiRouter.use(Paths.VoiceSignatures.PATH, voiceSignatureRouter);
apiRouter.use(Paths.Documents.PATH, documentsRouter);


EXPORT
//  / /

export default apiRouter;

```
<!-- CODESCAN_FILE_END -->

---

### 5o. 'MockInsuranceProviderAdapter/src/routers/documents.router.ts'

<!-- CoDESCAN_FILE_START path="MockInsuranceProviderAdapter/src/routers/documents.router.ts"type=".ts" size="1467" lines="35" chars="1467" startLine="2955" endLine="2993" -->
"ts