### 1. 'DIxUI/.storybook/fonts.d.ts'

<!-- CODESCAN_FILE_START path="DIXUI/.storybook/fonts.d.ts" type=".ts" size="122" lines="6" -->
chars="122" startLine="3" endLine="12" -->
declare module '*.woff'
declare module '*.woff2'
declare module '*.eot'
declare module '*.ttf'
declare module '*.md'

```
<!-- CODESCAN_FILE_END -->

---

### 2. 'DIxUI/.storybook/main.js'

<!-- CODESCAN_FILE_START path="DIXUI/.storybook/main.js" type=".js" size="485" lines="21" chars="485" startLine="18" endLine="42" -->
js
const path = require('path');

module.exports = {
    stories: ['../src/**/*.stories.@(ts|tsx)'],
    staticDirs: ['../public', '../src/mocks/mock-public'],
    addons: ['@storybook/addon-docs'],

    framework: {
        name: '@storybook/react-vite',
        options: {},
    },

    viteFinal: async (config) => ({
        ...config,
        define: {
            ...config.define,
            'process.env.PUBLIC_URL': JSON.stringify(''),
        },
    }},
};

```
<!-- CODESCAN_FILE_END -->

---

### 3. `DIXUI/.storybook/preview.jsx`

<!-- CODESCAN_FILE_START path="DIXUI/.storybook/preview.jsx" type=".jsx" size="4168" lines="120" chars="4168" startLine="48" endLine="171" -->
   'jsx
import React from 'react';
import styled, { createGlobalStyle, StyleSheetManager } from 'styled-components';
import isPropValid from '@emotion/is-prop-valid';
import { RouterProvider, createMemoryRouter } from 'react-router-dom';
import { InjectModalContainer, ModalProvider, Theme, ThemeWrapper } from 'commonui';
import { GlobalHeader } from '../src/components/organisms/GlobalHeader';
import { GlobalStyles } from '../src/styles/globals';

// commonui's SCInfoIcon ships malformed CSS whose `path:first-child { fill: none }` rule
// is dropped by Storybook's stylis build, filling the info "i" outline into a solid black
// disc. Restore the outlined "i" icon so it matches the app.
const InfoIconFix = createGlobalStyle`
    button[id^='modal-trigger__'] svg path:first-child {
        fill: none;
    }
`;

// commonui's SCRadioButton leaves its `:after` block unterminated, so Storybook's stylis
// build drops the rule that paints the selected dot. Without it a checked radio only shows
// a border and looks unselected. Restore the dot for the checked option.
// slightly reduced the size of the pseudo-element for the checked radio button for bettervisual alignment.
// Fix to legacy RadioGroupoptions so it does not override RadioField labels used by beneficiaries.
const RadioButtonFix = createGlobalStyle`
    .CUNARadioOption > input[type='radio']:checked + label:after {
        content: '';
        display: block;
        width: 99%;
        height: 99%;
        border-radius: 50%;
        background: ${Theme.getColor('contrastBlack')};
    }

    .CUNARadioOption > input[type='radio']:checked:disabled + label:after {
        background: ${Theme.getColor('contrastGreyscale06')};
    }
`;


// Stub so storybook does not break on mock files that reference jest
window.jest = { fn: () => { } };

// Mock reCAPTCHA to prevent captcha errors in Storybook
window.grecaptcha = {
    enterprise: {
        ready: (callback) => {
            callback();
        },
        execute: async (siteKey, options) => {
            // Return a mock token for testing
            return 'mock-captcha-token';
        },
    },
};

window.CONFIG_DIXUI = {
    REACT_APP_API_KEY:,
    REACT_APP_AUTHORIZATION_API_BASE_URL: ',
    REACT_APP_BUILD_NUMBER:',
    REACT_APP_CHASE_SCRIPT_HOST: ^',
    REACT_APP_GOOGLE_TAG_MANAGER_ID:^',
    REACT_APP_INSURANCE_APP_API_BASE_URL:',
    REACT_APP_LOAN_MGMT_API_BASE_URL:^',
    REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL:',
    REACT_APP_RECAPTCHA_SITE_KEY: 'mock-site-key',
    REACT_APP_RESOURCE_API_BASE_URL:′',
    REACT_APP_TENANT_API_BASE_URL:,
    REACT_APP_TOKEN_API_BASE_URL:',
    REACT_APP_USER_API_BASE_URL: ^',
    REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT: '',
    REACT_APP_FOOTER_SECURITY_LOGO_URL: '',
};

const Root = ({ args, StoryFn }) => (
    <StyleSheetManager shouldForwardProp={(propName, target) => {
        if (typeof target === 'string') {
            return isPropValid(propName);
        }
        return true;
    }}>
        <ModalProvider>
            <ThemeWrapper themeOverrides={{ G1: '#b00' }} themeLoading={false}>
                <GlobalStyles />
                <InfoIconFix />
                <RadioButtonFix />
                <InjectModalContainer />
                <StoryFn />
            </ThemeWrapper>
        </ModalProvider>
    </StyleSheetManager>
);

export const decorators = [
    (StoryFn, { args }) => {
const router = createMemoryRouter([{ path: '*', element: <Root args={args} StoryFn={StoryFn} /> }]);
        return <RouterProvider router={router} />;
    },
];

const SCStorybookContainer = styled.div`
    padding: 1rem;
    min-height: calc(100vh - 2rem);
    background: #e7eaec;
`;

export const tags = ['autodocs'];

export const parameters = {
    docs: {
        source: {
            type: 'code',
        },
    },
    options: {
        storySort: (a, b) => {
return a.title === b.title ? o : a.id.localeCompare(b.id, undefined, { numeric: true );
        },
    },
    layout: 'fullscreen',
};

```
<!-- CODESCAN_FILE_END -->

---

### 4. `DIXUI/.storybook/tsconfig.json`

<!-- CODESCAN_FILE_START path="DIXUI/.storybook/tsconfig.json" type=".json" size="158" lines="9" chars="158" startLine="177" endLine="189" -->
   'json
{
  "extends": "../tsconfig.json",
  "compilerOptions": {
    "baseUrl": "../src",
    "noEmit": false
  },
  "include": ["../src", "../declarations.d.ts"]
}

```
<!-- CODESCAN_FILE_END -->

---

### 5. `DIXUI/.vscode/launch.json`

<!-- CODESCAN_FILE_START path="DIXUI/.Vscode/launch.json" type=".json" size="603" lines="19" chars="603" startLine="195" endLine="217" -->
```json
{
    // Use IntelliSense to learn about possible attributes.
    // Hover to view descriptions of existing attributes.
    // For more information, visit: https://go.microsoft.com/fwlink/?linkid=830387
    "version": "0.2.0",
    "configurations": [

        {
            "type": "msedge",
            "request": "launch",
            "name": "Launch Edge against localhost",
            "url": "http://localhost:3030",
            "webRoot": "${workspaceFolder}",
            "timeout": 15000,
            "trace": true,
            "runtimeArgs": ["--no-sandbox"]
        }
    ]
}
```
<!-- CODESCAN_FILE_END -->

---

### 6. `DIXUI/pipelines/scripts/sendTeamsNotification.ps1`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/scripts/sendTeamsNotification.ps1" type=".ps1" size="3480" lines="95" chars="3480" startLine="223" endLine="321" -->
```powershell
param (
    [Parameter(Mandatory=$true)]
    [string]$WebHookURL,
    [Parameter(Mandatory=$true)]
    [string]$Title,
    [Parameter(Mandatory=$true)]
    [string]$Author,
    [Parameter(Mandatory=$true)]
    [string]$Picture,
    [Parameter(Mandatory=$true)]
    [string]$Description,
    [Parameter(Mandatory=$true)]
    [string]$RunURL
)

$Time = Get-Date -UFormat "%A, %B %d, %Y %T %Z"

$body = @{
    "type" = "message"
    "attachments" = @(
        @{
            "contentType" = "application/vnd.microsoft.card.adaptive"
            "content" = @{
                "type" = "AdaptiveCard"
                body = @(
                    @{
                        "type" = "TextBlock"
                        "size" = "medium"
                        "weight" = "bolder"
                        "text" = $Title
                        "style" = "heading"
                        "wrap" = $True
                    }
                    @{
                        "type" = "ColumnSet"
                        "columns" = @(
                            @{
                                "type" = "Column"
                                "items" = @(
                                    @{
                                        "type" = "Image"
                                        "style" = "Person"
                                        "url" = $Picture
                                        "altText" = $Author
                                        "size" = "small"
                                    }
                                 }
                                "width" = "auto"
                            }
                            @{
                                "type" = "Column"
                                "items" = @(
                                    @{
                                        "type" = "TextBlock"
                                        "weight" = "bolder"
                                        "text" = $Author
                                        "wrap" = $True
                                    }
                                    @{
                                        "type" = "TextBlock"
                                        "spacing" = "None"
                                        "text" = "Created $Time"
                                        "isSubtle" = $True
                                        "wrap" = $True
                                    }
                                 }
                                "width" = "stretch"
                            }
                         ]
                    }
                    @{
                        "type" = "TextBlock"
                        "text" = $Description
                        "wrap" = $True
                    }
                }
                "`$schema" = "http://adaptivecards.io/schemas/adaptive-card.json"
                "version" = "1.5"
                "actions" = @(
                    @{
                        "type" = "Action.OpenUrl"
                        "title" = "View Pipeline Run"
                        "url" = "$RunURL"
                    }
                }
            }
        }
    ]
} | ConvertTo-Json -Depth 20

$headers = @{
    "Content-Type" = "application/json"
}

Invoke-RestMethod -Method Post -Uri $WebHookURL -Body $body -Headers $headers -ContentType "application/json"
```
<!-- CODESCAN_FILE_END -->

---

### 7. `DIXUI/pipelines/scripts/showConfig.ps1`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/scripts/showConfig.ps1" type=".ps1" size="449" lines="14" chars="449" startLine="327" endLine="344" -->
```powershell
param (
    [Parameter(Mandatory=$true)]
    [string]$Path,
    [Parameter(Mandatory=$true)]
    [string]$Include
)

$files = Get-ChildItem -Path $Path -File -Recurse -Include $Include
foreach($file in $files) {
   $fileName = $file.name
    Write-Host "=== $fileName
    Get-Content $file.FullName
    Write-Host "n'n"
}
```
<!-- CODESCAN_FILE_END -->

---

### 8. `DIXUI/pipelines/scripts/validateTokens.ps1`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/scripts/validateTokens.ps1" type=".ps1" size="542" lines="28" chars="542" startLine="350" endLine="381" -->
```powershell
param(
    [Parameter(Mandatory=$true)]
    [string]$FilePath,
    [Parameter(Mandatory=$true)]
    [string[]]$Tokens
)

if (-not (Test-Path $FilePath)) {
    Write-Error "File not found: $FilePath"
    exit 1
}

$content = Get-Content $FilePath -Raw

$failed = $false
foreach ($token in $Tokens) {
    if ($content -match [regex]::Escape($token)) {
        Write-Host "Found token: $token :)"
    } else {
        Write-Error "Missing token: $token :("
        $failed = $true
    }
}

if ($failed) {
    exit 1
}

```
<!-- CODESCAN_FILE_END -->

---

### 9. `DIXUI/pipelines/templates/stages/stageBuild.yml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/stages/stageBuild.yml" type=".yml" size="7585" lines="145" chars="7585" startLine="387" endLine="535" -->
   'yaml
parameters:
    - name: nodeVersion
      type: string
      default: '22.x'
    - name: useLinting
      type: boolean
      default: true
    - name: isSonarCloudScan
      type: boolean
      default: false
    - name: stageName
      type: string
      default: 'Build'

stages:
    - stage: ${{ parameters.stageName }}
      pool:
          vmImage: windows-latest
      variables:
          system.debug: false
      jobs:
          - job: QualityAndTest
            displayName: Quality and Test
            steps:
                - task: npmAuthenticate@0
                  displayName: 'npm Authenticate .npmrc'
                  inputs:
                      workingFile: .npmrc
                - task: UseNode@1
                  displayName: 'Use Node ${{ parameters.nodeVersion }}'
                  inputs:
                      version: ${{ parameters.nodeVersion }}
                - task: Npm@1
                  displayName: 'npm install'
                  inputs:
                      command: custom
                      verbose: true
                      customCommand: 'install --no-audit'
                      customRegistry: useFeed
                      customFeed: 'dd0130b9-a08b-4f91-9382-c8e9b81cbf75'
                - ${{ if eq(parameters.isSonarCloudScan, true) }}:
                      - task: SonarCloudPrepare@3
                        inputs:
                            SonarQube: 'SonarCloud-CXU'
                            organization: 'cunamutual'
                            scannerMode: 'cli'
                            configMode: 'manual'
                            cliProjectKey: 'cunamutual_$(Build.Repository.Name)'
                            cliProjectName: '$(Build.Repository.Name)'
                            extraProperties: |
                                sonar.verbose=false
                                sonar.log.level=INFO
                                sonar.sources=src
sonar.exclusions=.storybook/**, build/**, public/**, src/**/*.test.tsx, src/**/*.test.ts, src/**/*.stories.tsx, src/mocks/**
sonar.coverage.exclusions=.storybook/**, build/**, public/**, src/**/*.test.tsx, src/**/*.test.ts, src/**/*.stories.tsx, src/**/types.ts, src/mocks/**,src/setupTests.ts
                                sonar.javascript.lcov.reportPaths=coverage/lcov.info
                - task: Npm@1
                  displayName: 'npm test'
                  inputs:
                      command: custom
                      verbose: false
customCommand: 'run test:only -- --coverage --reporter=default --reporter=junit --outputFile.junit=junit.xml'
                      customRegistry: useFeed
                      customFeed: 'dd0130b9-a08b-4f91-9382-c8e9b81cbf75'
                - task: Npm@1
                  displayName: 'npm run lint'
                  inputs:
                      command: custom
                      verbose: false
                      customCommand: 'run lint'
                      customRegistry: useFeed
                      customFeed: 'dd0130b9-a08b-4f91-9382-c8e9b81cbf75'
                  condition: and(succeeded(), eq(${{ parameters.useLinting }}, 'true'))
                - task: PublishTestResults@2
                  displayName: 'Publish Test Results **/junit.xml'
                  inputs:
                      testResultsFiles: '**/junit.xml'
                      failTaskOnFailedTests: true
                - task: PublishCodeCoverageResults@2
                  displayName: 'Publish code coverage'
                  inputs:
                      codeCoverageTool: 'lcov'
summaryFileLocation:'$(System.DefaultworkingDirectory)/coverage/lcov.info'
                      pathToSources: '$(System.DefaultWorkingDirectory)'
                - ${{ if eq(parameters.isSonarCloudScan, true) }}:
                      - task: SonarCloudAnalyze@3
                        inputs:
                            jdkversion: 'JAVA_HOME_17_X64'
                      - task: SonarCloudPublish@3
                        inputs:
                            pollingTimeoutSec: '300'
          - job: Build
            displayName: Build
            steps: #TODO: Figure out how to not duplicate the node and NPM install tasks
                - task: npmAuthenticate@0
                  displayName: 'npm Authenticate .npmrc'
                  inputs:
                      workingFile: .npmrc
                - task: UseNode@1
                  displayName: 'Use Node ${{ parameters.nodeVersion }}'
                  inputs:
                      version: ${{ parameters.nodeVersion }}
                - task: Npm@1
                  displayName: 'npm install'
                  inputs:
                      command: custom
                      verbose: false
                      customCommand: 'install --no-audit'
                      customRegistry: useFeed
                      customFeed: 'dd0130b9-a08b-4f91-9382-c8e9b81cbf75'
                - task: Npm@1
                  displayName: 'npm build'
                  inputs:
                      command: custom
                      verbose: false
                      customCommand: 'run build'
                      customRegistry: useFeed
                      customFeed: 'dd0130b9-a08b-4f91-9382-c8e9b81cbf75'
env: # setting these values as environment variables so that RCA replaces the% based tokens (that are used for local development) with these underscore tokens (forenvironment specific replacement during the release step).
REACT_APP_ROBOTS TAG CONTENT: REACT APP ROBOTS_TAG_CONTENT
                      REACT_APP_RECAPTCHA_SITE_KEY: '__REACT_APP_RECAPTCHA_SITE_KEY__'
                      REACT_APP_ONETRUST_DOMAIN_URL: '__REACT_APP_ONETRUST_DOMAIN_URL__'
REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT:'—_REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT__'
                - task: PowerShell@2
                  displayName: 'Validate index.html tokens'
                  inputs:
filePath:$(System.DefaultworkingDirectory)/pipelines/scripts/validateTokens.ps1
arguments: '-FilePath"$(System.DefaultworkingDirectory)/build/index.html" -Tokens@("—_REACT_APP_ROBOTS_TAG_CONTENT__","__REACT_APP_RECAPTCHA_SITE_KEY_","—_REACT_APP_ONETRUST_DOMAIN_URL—_","—_REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT__")'
                - ${{ if eq(parameters.isSonarCloudScan, false) }}:
- powershell: 'Copy-Item "$(Build.SourcesDirectory)/web.config" -Destination "$s(Build.SourcesDirectory)/build"-
                        displayName: 'Copy web.config'
                      - task: ArchiveFiles@2
                        displayName: 'Archive build'
                        inputs:
                            rootFolderOrFile: build
                            includeRootFolder: false
                            archiveFile: '$(Build.ArtifactStagingDirectory)/drop.zip'
                      - task: ArchiveFiles@2
                        displayName: 'Archive public'
                        inputs:
                            rootFolderOrFile: public
                            archiveFile: '$(Build.ArtifactStagingDirectory)/public.zip'
                      - task: PublishBuildArtifacts@1
                        displayName: 'Publish Artifact: drop'

```
<!-- CODESCAN_FILE_END -->

---

### 10. `DIXUI/pipelines/templates/stages/stageRelease.yml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/stages/stageRelease.yml" type=".yml" size="9045" lines="181" chars="9045" startLine="541" endLine="725" -->
、*'yaml
parameters:
- name: stageCondition
  type: string
  default: always()
- name: environment
  type: string
- name: azureEnvironment
  type: string
- name: agentPool
  type: object
- name: variableTemplate
  type: string
- name: submitRFC
  type: boolean
  default: false
- name: swapSeparate
  type: boolean
  default: false

stages:
  - stage: Deploy${{ parameters.environment }}
    displayName: Deploy ${{ parameters.environment }}
    dependsOn: Build
    condition: and(succeeded(), ${{ parameters.stageCondition }})
    variables:
      - group: Cherwell
      - template: ../variables/Release.yaml
      - template: ${{ parameters.variableTemplate }}
    jobs:
      - deployment: Deploy${{ parameters.environment }}
        displayName: Deploy ${{ parameters.environment }}
        environment: ${{ parameters.azureEnvironment }}
        pool: ${{ parameters.agentPool }}
        strategy:
          runOnce:
            deploy:
              steps:
              - checkout: self
                displayName: 'Get Deployment scripts'
              - task: ExtractFiles@1
                displayName: 'Extract files'
                inputs:
                  archiveFilePatterns: '$(Pipeline.Workspace)/drop/drop.zip'
                  destinationFolder: '$(System.DefaultWorkingDirectory)/_DIXUI/drop/package'
              - task: PowerShell@2
                displayName: 'Rename .env.template to .env'
                inputs:
                  targetType: 'inline'
script: 'Rename-Item -Path "$(System.DefaultWorkingDirectory)/.env.template" -NewName "$(System.DefaultWorkingDirectory)/.env"-
              - task: PowerShell@2
                displayName: 'Show contents of default working directory'
                inputs:
                  targetType: 'inline'
                  script: 'Get-ChildItem -Path $(System.DefaultWorkingDirectory)'
- task: colinsalmcorner.colinsalmcorner-buildtasks.replace-tokens-task.ReplaceTokens@1
                displayName: 'Replace tokens in package folder'
                inputs:
                  sourcePath: '$(System.DefaultWorkingDirectory)/_DIXUI/drop/package'
                  filePattern: '**/*.+(html|js|json|css|config)'
                  tokenRegex: '__(\w+)__'
- task: colinsalmcorner.colinsalmcorner-buildtasks.replace-tokens-task.ReplaceTokens@1
                displayName: 'Replace tokens in .env'
                inputs:
                  sourcePath: '$(System.DefaultWorkingDirectory)'
                  filePattern: '.env'
                  tokenRegex: '__(\w+)__'
              - task: AzurePowerShell@5
                displayName: 'Show env config'
                inputs:
                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                  ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/showConfig.ps1
                  ScriptArguments: '$(System.DefaultWorkingDirectory) "*.env"'
                  azurePowerShellVersion: LatestVersion
              - task: ArchiveFiles@2
                displayName: 'Archive package folder'
                inputs:
                  rootFolderOrFile: '$(System.DefaultWorkingDirectory)/_DIXUI/drop/package'
                  includeRootFolder: false
                  archiveFile: '$(System.DefaultWorkingDirectory)/_DIXUI/drop/package.zip'
              - task: AzureRmWebAppDeployment@4
                displayName: 'Azure App Service ${{ variables.APP_NAME_DIX }} deploy to slot'
                inputs:
                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                  WebAppName: '${{ variables.APP_NAME_DIX }}'
                  deployToSlotOrASE: true
                  ResourceGroupName: '${{ variables.APP_RG_NAME }}'
                  SlotName: staging
                  packageForLinux: '$(System.DefaultWorkingDirectory)/_DIXUI/drop/package.zip'
                  enableCustomDeployment: true
                  RemoveAdditionalFilesFlag: true
              - ${{ if eq(parameters.swapSeparate, false) }}:
                - task: AzureAppServiceManage@0
                  displayName: 'Azure App Service ${{ variables.APP_NAME_DIX }} swap slot'
                  inputs:
                    azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                    WebAppName: '${{ variables.APP_NAME_DIX }}'
                    ResourceGroupName: '${{ variables.APP_RG_NAME }}'
                    SourceSlot: staging
              - task: ExtractFiles@1
                displayName: 'Extract public files'
                inputs:
                  archiveFilePatterns: '$(Pipeline.Workspace)/drop/public.zip'
                  destinationFolder: '$(System.DefaultWorkingDirectory)/_DIXUI/drop'
                  cleanDestinationFolder: false
              - task: AzureCLI@2
                displayName: 'Upload files to blob storage'
                enabled: false
                inputs:
                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                  scriptType: ps
                  scriptLocation: inlineScript
                  inlineScript: |
                    az storage blob upload-batch '
                             --account-name ${{ variables.StaticContentstorageAccountName }} '
                             -d "'$web" '
                             -s./'
                             --destination-path dix/public
                             --pattern * '
                             --overwrite true '
                             --auth-mode login
                  workingDirectory: '$(System.DefaultWorkingDirectory)/_DIXuI/drop/public'
                task: AzurePowerShell@5
                displayName: 'Send Teams Notification'
                enabled: false
                inputs:
                  azureSubscription: '${ variables.AZURE_SUBSCRIPTION }}'
ScriptPath:$(System.DefaultworkingDirectory)/pipelines/scripts/sendTeamsNotification.ps1
ScriptArguments: "${{ variables.TeamsWebhookUrl }}" "FICUS DIxUI Deploying to ${ parameters.environment}}" "$(Build.QueuedBy)" "https://www.dndbeyond.com/avatars/thumbnails/30762/236/1000/1000/638061114170787382.png" "A$(Build.Reason) run of DIxuI was triggered from the $(Build.SourceBranchName) branch and is nowrunning for the $ parameters.environment}} environment. The build is completed and therelease is approved by a team member. The release is not quite finished yet, but will be soon.Please use the button below to visit the pipeline run and check the run status." "https://dev.azure.com/cunamutual/Cxu/_build/results?buildId=$(Build.BuildId)"-
                  azurePowerShellVersion: LatestVersion
      - ${{ if and(eq(parameters.submitRFC, true), eq(parameters.swapSeparate, false)) }}:
        - job: Cherwell
          condition: always()
          displayName: Create Cherwell RFC
          pool: ${{ parameters.agentPool }}
          dependsOn: Deploy${{ parameters.environment }}
          steps:
            - task: CreateCherwellChangeRecord@2
              inputs:
                Password: '$(CherwellPassword)'
                Description: 'Individual New Business - Ficus eApp'
                changeTemplateID: '1339'
                rememberToSetControlOptionsOrAddCondition: 'yes'
                condition: always()
  - ${{ if eq(parameters.swapSeparate, true) }}:
    - stage: Swap${{ parameters.environment }}
      displayName: Swap ${{ parameters.environment }}
      dependsOn: Deploy${{ parameters.environment }}
      variables:
        - group: Cherwell
        - template: ../variables/Release.yaml
        - template: ${{ parameters.variableTemplate }}
      jobs:
        - deployment: Swap${{ parameters.environment }}
          displayName: Swap ${{ parameters.environment }}
          environment: ${{ parameters.azureEnvironment }}
          pool: ${{ parameters.agentPool }}
          strategy:
            runOnce:
              deploy:
                steps:
                  - task: AzureAppServiceManage@0
                    displayName: 'Azure App Service ${{ variables.APP_NAME_DIX }} swap slot'
                    inputs:
                      azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                      WebAppName: '${{ variables.APP_NAME_DIX }}'
                      ResourceGroupName: '${{ variables.APP_RG_NAME }}'
                      SourceSlot: staging
        - ${{ if eq(parameters.submitRFC, true) }}:
          - job: Cherwell
            condition: always()
            displayName: Create Cherwell RFC
            pool: ${{ parameters.agentPool }}
            dependsOn: Swap${{ parameters.environment }}
            steps:
              - task: CreateCherwellChangeRecord@2
                inputs:
                  Password: '$(CherwellPassword)'
                  Description: 'Individual New Business - Ficus eApp'
                  changeTemplateID: '1339'
                  rememberToSetControlOptionsOrAddCondition: 'yes'
                  condition: always()
```
<!-- CODESCAN_FILE_END -->

---

### 11. `DIXUI/pipelines/templates/variables/demo.yaml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/variables/demo.yaml" type=".yaml" size="2860" lines="71" chars="2860" startLine="731" endLine="805" -->size="2860" lines="71" chars="2860" startLine="731" endline="805" -->
'yaml
variables:
    - name: ApimAppName
      value: DIXUI
    - name: ApimProductId
      value: DIX
    - name: BaseUrlDixApp
      value: https://$(HOST_NAME_DIX)
    - name: REACT_APP_API_KEY
      value: 05c6617ff5094617a62cf397c0eb422d
    - name: REACT_APP_AUTHORIZATION_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesAuthorizationMgmtV1Url)
    - name: REACT_APP_BUILD_NUMBER
      value: $(Build.BuildNumber)
    - name: REACT_APP_CHASE_SCRIPT_HOST
      value: https://chase-var.hostedpaymentservice.net
    - name: REACT_APP_GOOGLE_TAG_MANAGER_ID
      value: GTM-T6Q6NG4S
    - name: REACT_APP_INSURANCE_APP_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesInsuranceAppUrl)
    - name: REACT_APP_LOAN_MGMT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesLoanMgmtV1Url)
    - name: REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT
      value: ae07eb90-8e3b-4f47-b0e2-4bfeb5d06da7-test
    - name: REACT_APP_ONETRUST_DOMAIN_URL
      value: https://static.trustage.com/brand/assets/scripts/onetrust.js
    - name: REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesProductMgmtV1Url)
    - name: REACT_APP_PUBLIC_URL
      value: $(BaseUrlDixApp)
    - name: REACT_APP_RECAPTCHA_SITE_KEY
      value: 6LfPjyUuAAAAAJ149BTN9W6VUGS15zQ3gVY7IjK7
    - name: REACT_APP_RECAPTCHA_BYPASS
      value: false
    - name: REACT_APP_RESOURCE_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesResourceMgmtV1Url)
    - name: REACT_APP_ROBOTS_TAG_CONTENT
      value: noindex, nofollow
    - name: REACT_APP_SAFETY_NET_LOADING_TIMER
      value: 20
    - name: REACT_APP_TENANT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTenantV1Url)
    - name: REACT_APP_TOKEN_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTokenMgmtV1Url)
    - name: REACT_APP_USER_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesUserMgmtV1Url)
    ## ATLAS
    - name: AZENV
      value: M01
    - name: AZURE_SUBSCRIPTION
      value: FICUS-NonProd LAH
    - name: HOST_NAME_DIX
      value: 'apply-now.trustagedev.com'
      ## COMMON
    - name: BaseAppMgmtDomain
      value: $(EnvName)api.ficus.trustagedemo.com
    - name: BaseAppMgmtUrl
      value: https://$(BaseAppMgmtDomain)
    - name: EnvName
      value: demo1
    - name: StaticContentStorageAccountName
      value: sacmfgmo1ficusstatic
    - name: BASIC_AUTHENTICATION_HEADER
      value: 'Basic dHJ1c3RhZ2U6VGVzdCE=|Basic RFNGOkVhcHB0ZXN0IQ=='
    ## Digicert
    - name: REACT_APP_DIGICERT_CID
      value: J6l5D03o
    - name: REACT_APP_FOOTER_SECURITY_LOGO_URL
      value: https://seal.digicert.com/seals/popup/images/smart-seal.png
    - name: REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL
      value: https://ficusdemo1aks.cunamutual.com/ficusapi/token-management-service

```
<!-- CODESCAN_FILE_END -->

---

### 12. `DIXUI/pipelines/templates/variables/dev.yaml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/variables/dev.yaml" type=".yaml" size="2912" lines="73" chars="2912" startLine="811" endLine="887" -->
   'yaml
variables:
    - name: ApimAppName
      value: DIXUI
    - name: ApimProductId
      value: DIX
    - name: BaseUrlDixApp
      value: https://$(HOST_NAME_DIX)
    - name: REACT_APP_API_KEY
      value: 8dcd63a256bd4fbd9b6d0f379554d288
    - name: REACT_APP_AUTHORIZATION_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesAuthorizationMgmtV1Url)
    - name: REACT_APP_BUILD_NUMBER
      value: $(Build.BuildNumber)
    - name: REACT_APP_CHASE_SCRIPT_HOST
      value: https://chase-var.hostedpaymentservice.net
    - name: REACT_APP_GOOGLE_TAG_MANAGER_ID
      value: GTM-T6Q6NG4S
    - name: REACT_APP_INSURANCE_APP_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesInsuranceAppUrl)
    - name: REACT_APP_LOAN_MGMT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesLoanMgmtV1Url)
    - name: REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT
      value: ae07eb90-8e3b-4f47-b0e2-4bfeb5d06da7-test
    - name: REACT_APP_ONETRUST_DOMAIN_URL
      value: https://static.trustage.com/brand/assets/scripts/onetrust.js
    - name: REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesProductMgmtV1Url)
    - name: REACT_APP_PUBLIC_URL
      value: $(BaseUrlDixApp)
    - name: REACT_APP_RECAPTCHA_SITE_KEY
      value: 6LfPjyUuAAAAAJ149BTN9W6VUGS15zQ3gVY7IjK7
    - name: REACT_APP_RECAPTCHA_BYPASS
      value: false
    - name: REACT_APP_RESOURCE_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesResourceMgmtV1Url)
    - name: REACT_APP_ROBOTS_TAG_CONTENT
      value: noindex, nofollow
    - name: REACT_APP_SAFETY_NET_LOADING_TIMER
      value: 20
    - name: REACT_APP_TENANT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTenantV1Url)
    - name: REACT_APP_TOKEN_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTokenMgmtV1Url)
    - name: REACT_APP_USER_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesUserMgmtV1Url)
    ## ATLAS
    - name: AZENV
      value: D01
    - name: AZURE_SUBSCRIPTION
      value: FICUS-NonProd LAH
    - name: HOST_NAME_DIX
      value: as-cmfg-d01-ficus-dix.azurewebsites.net
    ## COMMON
    - name: BaseAppMgmtDomain
      value: $(EnvName)api.ficus.trustagedev.com
    - name: BaseAppMgmtUrl
      value: https://$(BaseAppMgmtDomain)
    - name: EnvName
      value: dev1
    - name: StaticContentStorageAccountName
      value: sacmfgdo1ficusstatic
    - name: BASIC_AUTHENTICATION_HEADER
      value: 'Basic dHJ1c3RhZ2U6VGVzdCE=|Basic RFNGOkVhcHB0ZXN0IQ=='
    - name: system.debug
      value: true
    ## Digicert
    - name: REACT_APP_DIGICERT_CID
      value: qVteoC6S
    - name: REACT_APP_FOOTER_SECURITY_LOGO_URL
      value: https://seal.digicert.com/seals/popup/images/smart-seal.png
    - name: REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL
      value: https://ficusdev1aks.cunamutual.com/ficusapi/token-management-service

```
<!-- CODESCAN_FILE_END -->

---

### 13. `DIXUI/pipelines/templates/variables/prod.yaml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/variables/prod.yaml" type=".yaml" size="2647" lines="69" chars="2647" startLine="893" endLine="965" -->
  'yaml
variables:
    - name: ApimAppName
      value: DIXUI
    - name: ApimProductId
      value: DIX
    - name: BaseUrlDixApp
      value: https://$(HOST_NAME_DIX)
    - name: REACT_APP_API_KEY
      value: d957fc79e6194d6a964d78a4baf9005f
    - name: REACT_APP_AUTHORIZATION_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesAuthorizationMgmtV1Url)
    - name: REACT_APP_BUILD_NUMBER
      value: $(Build.BuildNumber)
    - name: REACT_APP_CHASE_SCRIPT_HOST
      value: https://chase.hostedpaymentservice.net
    - name: REACT_APP_GOOGLE_TAG_MANAGER_ID
      value: GTM-TN66Z4GM
    - name: REACT_APP_INSURANCE_APP_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesInsuranceAppUrl)
    - name: REACT_APP_LOAN_MGMT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesLoanMgmtV1Url)
    - name: REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT
      value: ae07eb90-8e3b-4f47-b0e2-4bfeb5d06da7
    - name: REACT_APP_ONETRUST_DOMAIN_URL
      value: https://static.trustage.com/brand/assets/scripts/onetrust.js
    - name: REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesProductMgmtV1Url)
    - name: REACT_APP_PUBLIC_URL
      value: $(BaseUrlDixApp)
    - name: REACT_APP_RECAPTCHA_SITE_KEY
      value: 6LfOjyUuAAAAADjo7XGbPVupFxwi_flyNCQ-cpDA
    - name: REACT_APP_RECAPTCHA_BYPASS
      value: false
    - name: REACT_APP_RESOURCE_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesResourceMgmtV1Url)
    - name: REACT_APP_ROBOTS_TAG_CONTENT
      value: noindex, nofollow
    - name: REACT_APP_SAFETY_NET_LOADING_TIMER
      value: 20
    - name: REACT_APP_TENANT_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTenantV1Url)
    - name: REACT_APP_TOKEN_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesTokenMgmtV1Url)
    - name: REACT_APP_USER_API_BASE_URL
      value: $(BaseAppMgmtUrl)$(ApiServicesUserMgmtV1Url)
    ## ATLAS
    - name: AZENV
      value: 'P01'
    - name: AZURE_SUBSCRIPTION
      value: FICUS-Prod LAH
    - name: HOST_NAME_DIX
      value: 'apply-now.trustage.com'
    ## COMMON
    - name: BaseAppMgmtDomain
      value: 'apimanager.trustage.com'
    - name: BaseAppMgmtUrl
      value: 'https://$(BaseAppMgmtDomain)'
    - name: EnvName
      value: 'prod1'
    - name: StaticContentStorageAccountName
      value: 'sacmfgpo1ficusstatic'
    - name: BASIC_AUTHENTICATION_HEADER
      value: '.*'
    ## Digicert
    - name: REACT_APP_DIGICERT_CID
      value: P81CuIUD
    - name: REACT_APP_FOOTER_SECURITY_LOGO_URL
      value: https://seal.digicert.com/seals/popup/images/smart-seal.png

```
<!-- CODESCAN_FILE_END -->

---

### 14. `DIXUI/pipelines/templates/variables/Release.yaml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/templates/variables/Release.yaml" type=".yaml" size="1951" lines="47" chars="1951" startLine="971" endLine="1021" -->
、*'yaml
variables:
## New variables added for Chimera
- name: TeamsWebhookUrl
value:"https://defaulta00452fd8469409e91a8bb7a008e2d.a0.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/7242e311c66b40659865e200cb1260c3/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=cFR6CSVzsxft4vD8lSHVeeJW_Dzxx7GHmmvof9j613w"
## COMMON
- name: ApiServicesAuthorizationMgmtUrl
  value: $(ApiServicesBaseUrl)/authorization-management-service
- name: ApiServicesAuthorizationMgmtV1Url
  value: $(ApiServicesAuthorizationMgmtUrl)/v1
- name: ApiServicesBaseUrl
  value: /ficusapi
- name: ApiServicesInsuranceAppUrl
  value: $(ApiServicesBaseUrl)/insurance-app-service
- name: ApiServicesLoanMgmtUrl
  value: $(ApiServicesBaseUrl)/loan-management-service
- name: ApiServicesLoanMgmtV1Url
  value: $(ApiServicesLoanMgmtUrl)/v1
- name: ApiServicesProductMgmtUrl
  value: $(ApiServicesBaseUrl)/product-management-service
- name: ApiServicesProductMgmtV1Url
  value: $(ApiServicesProductMgmtUrl)/v1
- name: ApiServicesResourceMgmtUrl
  value: $(ApiServicesBaseUrl)/resource-management-service
- name: ApiServicesResourceMgmtV1Url
  value: $(ApiServicesResourceMgmtUrl)/v1
- name: ApiServicesTenantUrl
  value: $(ApiServicesBaseUrl)/tenant-service
- name: ApiServicesTenantV1Url
  value: $(ApiServicesTenantUrl)/v1
- name: ApiServicesTokenMgmtUrl
  value: $(ApiServicesBaseUrl)/token-management-service
- name: ApiServicesTokenMgmtV1Url
  value: $(ApiServicesTokenMgmtUrl)/v1
- name: ApiServicesUserMgmtUrl
  value: $(ApiServicesBaseUrl)/user-management-service
- name: ApiServicesUserMgmtV1Url
  value: $(ApiServicesUserMgmtUrl)/v1
- name: veracodeAppProfile
  value: $(Build.Repository.Name)
## ATLAS
- name: APP_NAME_DIX
  value: AS-CMFG-$(AZENV)-FICUS-DIX
- name: APP_RG_NAME
  value: RG-CMFG-$(AZENV)-FICUS-APP
- name: TF_RG_NAME
  value: RG-CMFG-$(AZENV)-FICUS-TF

```
<!-- CODESCAN_FILE_END -->

---

### 15. `DIXUI/pipelines/buildAndRelease.yml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/buildAndRelease.yml" type=".yml" size="1094" lines="33" chars="1094" startLine="1027" endLine="1063" -->
  ‘yaml
trigger:
  branches:
    include:
    - develop
    - release/*

#name: $(Year:yy).$(Month).$(DayOfMonth)$(rev:.r)

stages:
  - template: templates/stages/stageBuild.yml
  - template: templates/stages/stageRelease.yml
    parameters:
      environment: dev
      azureEnvironment: 'Ficus eApp Dev'
      agentPool:
        vmImage: windows-latest
      variableTemplate: ../variables/dev.yaml
  - template: templates/stages/stageRelease.yml
    parameters:
      environment: demo
      azureEnvironment: 'Ficus eApp Demo'
      agentPool:
        vmImage: windows-latest
      variableTemplate: ../variables/demo.yaml
  - template: templates/stages/stageRelease.yml
    parameters:
      environment: prod
      azureEnvironment: 'Ficus eApp Prod'
      agentPool: Release-FICUS-AZ-P
      variableTemplate: ../variables/prod.yaml
      submitRFC: true
      swapSeparate: true
stageCondition: or(startswith(variables['Build.SourceBranch'], 'refs/heads/release/'),startswith(variables['Build.SourceBranch'],'refs/heads/hotfix/'),eq(variables['Build.SourceBranch'],'refs/heads/main'))
```
<!-- CODESCAN_FILE_END -->

---

### 16. `DIXUI/pipelines/securityAndQuality.yml`

<!-- CODESCAN_FILE_START path="DIXUI/pipelines/securityAndQuality.yml" type=".yml" size="8242" lines="145" chars="8242" startLine="1069" endLine="1217" -->
```yaml
trigger: none
pr:
    branches:
        include:
            - develop
            - release/*
            - impact
schedules:
    - cron: '0 1 * * 0'
      displayName: Weekly Security And Quality Gate
      branches:
          include:
              - main
      always: true
    - cron: '0 2 * * 2-5'
      displayName: Daily Development Security And Quality Gate
      branches:
          include:
              - develop
      always: true

# These parameters will run when we do an Ad Hoc run
# Just make sure your branch starts with 'feature/' and this will ensure
# the sandbox veracode scan will be triggered
parameters:
    - name: isSonarCloudScan
      displayName: Execute Sonar Cloud Scan
      type: boolean
      default: true
    - name: isVeracodeScan
      displayName: Execute Veracode Scan
      type: boolean
      default: true
    - name: isDebugMode
      displayName: Enable Debug Mode
      type: boolean
      default: false

stages:
    - template: templates/stages/stageBuild.yml
      parameters:
          isSonarCloudScan: ${{ parameters.isSonarCloudScan }}
          stageName: 'Build'
    - ${{ if eq(parameters.isVeracodeScan, true) }}:
          - stage: VeracodeScan
            lockBehavior: sequential
            pool:
                vmImage: windows-latest
            variables:
                system.debug: ${{ parameters.isDebugMode }}
            jobs:
                - deployment: Veracode
                  displayName: Veracode Upload and Scan
                  environment: 'DIXUI Veracode Sandbox Scan'
                  strategy:
                      runOnce:
                          deploy:
                              steps:
                                  - checkout: self
                                  - task: CopyFiles@2
displayName: 'Copy Files to: $(Build.ArtifactStagingDirectory)/drop'
                                    inputs:
                                        SourceFolder: '$(Build.SourcesDirectory)/src'
                                        Contents: |
                                             >>[>.>
                                             !**/_test__/*.*
                                             !**/_tests_/*.*
                                             !**/mock__/*.*
                                            !**/*.test.*
                                            !**/*tests.*
                                        TargetFolder: '$(Build.ArtifactStagingDirectory)/drop'
                                  - task: CopyFiles@2
displayName: 'Copy package.json to: $(Build.ArtifactStagingDirectory)/drop'
                                    inputs:
                                        SourceFolder: '$(Build.SourcesDirectory)'
                                        Contents: |
                                            package-lock.json
                                            package.json
                                            yarn.lock
                                        TargetFolder: '$(Build.ArtifactStagingDirectory)/drop'
                                    condition: succeeded()
                                  - task: ArchiveFiles@2
displayName: 'Archive$(Build.ArtifactStagingDirectory)/drop'
                                    inputs:
rootFolderOrFile:'$(Build.ArtifactStagingDirectory)/drop'
                                        includeRootFolder: false
archiveFile:'$(Build.ArtifactstagingDirectory)/drop.zip'
                                    condition: succeeded()
- task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
displayName: 'Upload and scan: PR check Develop/impact/feature branch'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        filepath: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                        sandboxName: '_automation'
                                        optargs: '-teams DLX'
                                        failBuildIfUploadAndScanBuildStepFails: true
                                        importResults: true
                                        failBuildOnPolicyFail: true
                                        maximumWaitTime: 360
condition: and(succeeded(), or(eq(variables['System.PullRequest.TargetBranch'], 'refs/heads/develop'), eg(variables['System.PullRequest.TargetBranch'], 'refs/heads/impact'), startswith(variables['Build.SourceBranch'],'refs/heads/feature/')))
                                    timeoutInMinutes: 360
- task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
                                    displayName: 'Upload and scan: PR check Release'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        filepath: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                        optargs: '-teams DLX'
                                        failBuildIfUploadAndScanBuildStepFails: true
                                        importResults: true
                                        failBuildOnPolicyFail: true
                                        maximumWaitTime: 360
condition: and(succeeded(), eq(variables['System.PullRequest.TargetBranch'], 'refs/heads/main'))
                                    timeoutInMinutes: 360
                                    retryCountOnTaskFailure: 3
- task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
                                    displayName: 'Upload and scan: main branches check'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        filepath: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                        optargs: '-teams DLX'
                                        failBuildIfUploadAndScanBuildStepFails: true
                                        importResults: true
                                        failBuildOnPolicyFail: true
                                        maximumWaitTime: 360
condition: and(succeeded(), eq(variables['Build.SourceBranch'],'refs/heads/main'))
                                    timeoutInMinutes: 360
                                    retryCountOnTaskFailure: 3
                                  - task: Veracode Flaw Importer@3
                                    displayName: 'Import flaws into backlog'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        scanType: 'Dynamic and Static Analysis'
                                        importType: 'All Unmitigated Flaws Violating Policy'
                                        workItemType: 'Bug'
                                        area: 'CXU\Product\Product - Chimera'
                                        overwriteAreaPathInWorkItemsOnImport: true
                                        iterationPath: '@CurrentIteration'
                                        overwriteIterationPath: true
                                        flawImportLimit: '1000'
condition: and(succeeded(), eq(variables['Build.SourceBranch'],'refs/heads/main'))

```
<!-- CODESCAN_FILE_END -->

---

### 17. `DIXUI/src/api/__TEST__/InsuranceAppService.test.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/_TEST__/InsuranceAppService.test.ts" type=".ts" size="12798" lines="286" chars="12798" startLine="1223" endLine="1512" -->
   'ts
import { beforeEach, describe, expect, test, vi } from 'vitest';
import { SS_CONSTANTS } from '../../services/sessionStorage';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { InsuranceAppService } from '../InsuranceAppService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const baseUrl = appConfig.REACT_APP_INSURANCE_APP_API_BASE_URL;

/** The URL passed to restfulApi on the most recent call. */
const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledMethod = () => mockRestfulApi.mock.calls[0][1] as string;
const calledoptions = () => mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string>; body?: unknown };

describe('InsuranceAppService', () => {
    beforeEach(() => {
        sessionStorage.clear();
        mockRestfulApi.mockReset();
        mockRestfulApi.mockResolvedValue({ payload: { id: 'app-1' } });
    }};

    describe('user type path', () => {
        test('uses the public path when no access token is stored', async () => {
            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-applications/app-1`);
        }];

        test('uses the agent path when an access token is stored', async () => {
            sessionStorage.setItem(SS_CONSTANTS.ACCESS_TOKEN, 'a-token');

            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/agent/insurance-applications/app-1`);
        }];
    }};

    describe('startInsuranceApp', () => {
        test('posts the start request using the configured base url and api key', async () => {
            mockRestfulApi.mockResolvedValue({ insuranceAppId: 'app-1' });

            const result = await InsuranceAppService.startInsuranceApp({ productCode: 'TERM' } as never);

            expect(calledUrl()).toBe(`${baseUrl}/v1/ext/start-insurance-application`);
            expect(calledMethod()).toBe('POST');
            expect(calledOptions().body).toStrictEqual({ productCode: 'TERM' });
            expect(calledOptions().headers['x-api-key']).toBe(appConfig.REACT_APP_API_KEY);
            expect(result).toStrictEqual({ insuranceAppId: 'app-1' });
        }];

        test('prefers the overridden base url and api key when supplied', async () => {
            mockRestfulApi.mockResolvedValue({});

            await InsuranceAppService.startInsuranceApp(
                { productCode: 'TERM' } as never,
                'https://override.example.com',
                'override-key'
            };

expect(calledUrl()).toBe('https://override.example.com/v1/ext/start-insurance-application');
            expect(calledOptions().headers['x-api-key']).toBe('override-key');
        }];
    }};

    test('resumeStartedApp returns the payload for the redirect id', async () => {
        const result = await InsuranceAppService.resumeStartedApp('redirect-1');

expect(calledurl()).toBe('${baseUrl}/v1/public/started-insurance-applications/redirect-1);
        expect(result).toStrictEqual({ id: 'app-1' });
        expect(calledOptions().headers).not.toHaveProperty('X-CAPTCHA-TOKEN');
    }};

    describe('captcha token handling', () => {
        test('sends the captcha token on a redirect read', async () => {
            await InsuranceAppService.resumeStartedApp('redirect-1', 'captcha-1');
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];

        test('omits the captcha header when no token is provided', async () => {
            await InsuranceAppService.getInsuranceApp('app-1');

            expect(calledOptions().headers).not.toHaveProperty('X-CAPTCHA-TOKEN');
        }];

        test('sends the captcha header when a token is provided', async () => {
            await InsuranceAppService.getInsuranceApp('app-1', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];
    }};

    describe('getInsuranceAppSummary', () => {
        test('sends the tenant id and returns the payload', async () => {
const result = await InsuranceAppService.getInsuranceAppSummary('tenant-1', 'app-1);

expect(calledurl()).toBe('${baseUrl}/v1/public/insurance-application-summaries/app-1);
            expect(calledOptions().headers['x-tenant-id']).toBe('tenant-1');
            expect(result).toStrictEqual({ id: 'app-1' });
        }];

        test('sends the captcha header when a token is provided', async () => {
            await InsuranceAppService.getInsuranceAppSummary('tenant-1', 'app-1', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];
    }};

    test('getCobrandingPartner requests the public partner info endpoint', async () => {
        const result = await InsuranceAppService.getCobrandingPartner('partner-1');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/partner-info/partner-1`);
        expect(result).toStrictEqual({ id: 'app-1' });
    }};

    test('getInsuranceCarriers passes the search term as a query parameter', async () => {
        mockRestfulApi.mockResolvedValue({ payload: ['Carrier A'] });

        const result = await InsuranceAppService.getInsuranceCarriers('Carr');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/carriers?contains=Carr`);
        expect(result).toStrictEqual(['Carrier A']);
    }};

    test('getRoutingNumberFiInfo requests the financial institution endpoint', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { name: 'Test Bank' } });

        const result = await InsuranceAppService.getRoutingNumberFiInfo('123456789');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/financial-institutions/123456789`);
        expect(result).toStrictEqual({ name: 'Test Bank' });
    }};

    describe('updateInsuranceAppSegment', () => {
        test('puts the navigation payload together with the mode', async () => {
            const result = await InsuranceAppService.updateInsuranceAppSegment(
                'app-1',
                { segmentCode: 'SEGMENT-1' } as never,
                'save'
            };

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-data/app-1`);
            expect(calledMethod()).toBe('PUT');
expect(calledOptions().body).toStrictEqual({ segmentCode: 'SEGMENT-1', mode: 'save'
            expect(result).toStrictEqual({ id: 'app-1' });
        }];

        test('sends the captcha header when a token is provided', async () => {
await InsuranceAppService.updateInsuranceAppSegment('app-1', {} as never, 'none', 'captcha-1');

            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];
    }};

    describe('submitInsuranceApp', () => {
        test('posts the submission data and returns the whole response', async () => {
            mockRestfulApi.mockResolvedValue({ payload: { id: 'app-1' }, status: 'SUBMITTED' });

const result = await InsuranceAppService.submitInsuranceApp('app-1', { signature: 'yes' } as never);

expect(calledUrl()).toBe('${baseUrl}/v1/public/insurance-application-submissions/app-1');
            expect(calledMethod()).toBe('POST');
            expect(calledOptions().body).toStrictEqual({ signature: 'yes' });
            expect(result).toStrictEqual({ payload: { id: 'app-1' }, status: 'SUBMITTED' });
        });

        test('sends an empty body and captcha header when only a token is provided', async () => {
            mockRestfulApi.mockResolvedValue({});

            await InsuranceAppService.submitInsuranceApp('app-1', undefined, 'captcha-1');

            expect(calledOptions().body).toStrictEqual({});
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];
    }};

    describe('getCreditCardImageUrl', () => {
        test('returns a valid url unchanged', async () => {
            mockRestfulApi.mockResolvedValue({ payload: 'https://pay.example.com/iframe' });

            const result = await InsuranceAppService.getCreditCardImageUrl('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/card-payment-url/app-1`);
            expect(result).toBe('https://pay.example.com/iframe');
        }];

        test('prefixes https when the returned url has no scheme', async () => {
            mockRestfulApi.mockResolvedValue({ payload: 'pay.example.com/iframe' });

const result = await InsuranceAppService.getCreditCardImageUrl('app-1', 'captcha-1);

            expect(result).toBe('https://pay.example.com/iframe');
            expect(calledOptions().headers['X-CAPTCHA-TOKEN']).toBe('captcha-1');
        }];
    }};

    test('getCreditCardProcessedPayment returns the payment metadata payload', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { status: 'APPROVED' } });

const result = await InsuranceAppService.getCreditCardProcessedPayment('app-1', 'uid-1);

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/card-payment-metadata/app-1/uid-1`);
        expect(result).toStrictEqual({ status: 'APPROVED' });
    });

    test('getAppQuote returns the quote payload', async () => {
        mockRestfulApi.mockResolvedValue({ payload: { quote: { coverageOptions: [] } } });

        const result = await InsuranceAppService.getAppQuote('app-1');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-quote/app-1`);
        expect(result).toStrictEqual({ quote: { coverageOptions: [] } });
    });

    test('getDocumentContent requests the document as a blob', async () => {
        const blob = new Blob(['doc']);
        mockRestfulApi.mockResolvedValue(blob);

        const result = await InsuranceAppService.getDocumentContent('doc-1', 'app-1');

expect(calledUrl()).toBe('${baseUrl}/v1/public/applications/app-1/documents/doc-1/content');
        expect(mockRestfulApi.mock.calls[0][3]).toBe(true);
        expect(result).toBe(blob);
    }};

    describe('cancelInsuranceApp', () => {
        test('omits the reason query parameter when no reason is given', async () => {
            await InsuranceAppService.cancelInsuranceApp('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/public/insurance-application-cancel/app-1`);
            expect(calledMethod()).toBe('POST');
        }];

        test('appends the reason query parameter when a reason is given', async () => {
            await InsuranceAppService.cancelInsuranceApp('app-1', 'customer-request');

expect(calledUrl()).toBe('${baseUrl}/v1/public/insurance-application-cancel/app-1?reason=customer-request');
        }];
    }};

    test('getRefreshedAccessToken maps the ficus token fields', async () => {
        mockRestfulApi.mockResolvedValue({
            ficusAccessToken: 'new-access',
            ficusRefreshToken: 'new-refresh',
            expiresAt: 1234,
        }];

        const result = await InsuranceAppService.getRefreshedAccessToken('old-refresh');

        expect(calledUrl()).toBe(`${baseUrl}/v1/public/token/refresh`);
        expect(calledOptions().body).toStrictEqual({ refreshToken: 'old-refresh' });
expect(result).tostrictEqual({ accessToken: 'new-access', refreshToken: 'new-refresh',expiresAt: 1234 {);
    }};

    describe('getCurrentVoiceEvent', () => {
        test('returns the voice event payload on success', async () => {
            mockRestfulApi.mockResolvedValue({ payload: { eventStatus: 'ACTIVE', id: 7 } });

            const result = await InsuranceAppService.getCurrentVoiceEvent('app-1');

            expect(calledUrl()).toBe(`${baseUrl}/v1/agent/voice/app-1`);
            expect(result).toStrictEqual({ eventStatus: 'ACTIVE', id: 7 });
        });

        test('returns a default status when the request fails', async () => {
            mockRestfulApi.mockRejectedValue(new Error('boom'));

            const result = await InsuranceAppService.getCurrentVoiceEvent('app-1');

            expect(result).toStrictEqual({
                eventStatus: undefined,
                id: 0,
                phoneNumber: '',
                accessCode: '',
            }];
        }];
    }};
});

```
<!-- CODESCAN_FILE_END -->

---

### 18. `DIXUI/src/api/__TEST__/ProductService.test.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/__TEST__/ProductService.test.ts" type=".ts" size="1904" lines="45" chars="1904" startLine="1518" endLine="1566" -->
   ts
import { beforeEach, describe, expect, test, vi } from 'vitest';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { productService } from '../ProductService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const baseUrl = appConfig.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL;

const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledHeaders = () => (mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string> }).headers;

describe('ProductService', () => {
    beforeEach(() => {
        mockRestfulApi.mockReset();
    }};

test('getActiveCoreProductForTenant resolves the active product for the tenant', async ()
        mockRestfulApi.mockResolvedValue({ payload: { productCode: 'TERM' } });

const result = await productService.getActiveCoreProductForTenant('product-1', 'tenant-1);

expect(calledurl()).toBe('${baseUrl}/public/core-products/product-1?resolveActive=true');
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual({ productCode: 'TERM' });
    }};

    test('listProductsForTenant returns every product for the tenant', async () => {
mockRestfulApi.mockResolvedValue({ payload: [{ productCode: 'TERM' }, { productCode: 'GAWL'}] {);

        const result = await productService.listProductsForTenant('tenant-1');

        expect(calledUrl()).toBe(`${baseUrl}/public/core-products`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual([{ productCode: 'TERM' }, { productCode: 'GAWL' }]);
    }};
});

```
<!-- CODESCAN_FILE_END -->

---

### 19. `DIXUI/src/api/__TEST__/TenantService.test.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/__TEST__/TenantService.test.ts" type=".ts" size="2863" lines="69" chars="2863" startLine="1572" endLine="1644" -->
ts
import { beforeEach, describe, expect, test, vi } from 'vitest';
import { restfulApi } from '../../utils/api-client';
import appConfig from '../appConfig';
import { TenantService } from '../TenantService';

vi.mock('../../utils/api-client', () => ({
    restfulApi: vi.fn(),
}));

vi.mock('../../services/headers', () => ({
    getGenericHeaders: () => ({ 'x-correlation-id': 'test-correlation-id' }),
}));

const mockRestfulApi = restfulApi as unknown as ReturnType<typeof vi.fn>;
const root = appConfig.REACT_APP_TENANT_API_BASE_URL;

const calledUrl = () => mockRestfulApi.mock.calls[0][0] as string;
const calledHeaders = () => (mockRestfulApi.mock.calls[o][2] as { headers: Record<string,string> }).headers;

describe('TenantService', () => {
    beforeEach(() => {
        mockRestfulApi.mockReset();
        mockRestfulApi.mockResolvedValue({ payload: { id: 'tenant-1' } });
    }};

    test('getTenants requests the tenant list with a page size', async () => {
        mockRestfulApi.mockResolvedValue({ payload: [{ id: 'tenant-1' }] });

        const result = await TenantService.getTenants();

        expect(calledUrl()).toBe(`${root}/tenants?pageSize=500`);
        expect(result).toStrictEqual([{ id: 'tenant-1' }]);
    }};

    test('getTenantBranding sends the tenant id header', async () => {
        const result = await TenantService.getTenantBranding('tenant-1');

        expect(calledUrl()).toBe(`${root}/public/tenant-brandings/tenant-1`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    });

    test('getTenantBrandingOptions requests the branding options endpoint', async () => {
        mockRestfulApi.mockResolvedValue({ payload: [{ name: 'option-1' }] });

        const result = await TenantService.getTenantBrandingOptions('tenant-1');

        expect(calledUrl()).toBe(`${root}/branding-options`);
        expect(calledHeaders()['X-TENANT-ID']).toBe('tenant-1');
        expect(result).toStrictEqual([{ name: 'option-1' }]);
    });

    test('getTenantDetails accepts a tenant id, contract number or vanity url', async () => {
        const result = await TenantService.getTenantDetails('my-vanity-url');

        expect(calledUrl()).toBe(`${root}/public/tenants/my-vanity-url`);
        expect(calledHeaders()['x-tenant-id']).toBe('my-vanity-url');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    }};

    test('getTenantBrandings returns the branding payload', async () => {
        const result = await TenantService.getTenantBrandings('tenant-1');

        expect(calledUrl()).toBe(`${root}/public/tenant-brandings/tenant-1`);
        expect(calledHeaders()['x-tenant-id']).toBe('tenant-1');
        expect(result).toStrictEqual({ id: 'tenant-1' });
    }};
}};

```
<!-- CODESCAN_FILE_END -->

---

### 20. `DIXUI/src/api/appConfig.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/appConfig.ts" type=".ts" size="3595" lines="70" chars="3595" startLine="1650" endLine="1723" -->
  'ts
/** @summary paraphrased from CDXUI: */
/**
API/External Data Configuration.

This file contains any necessary environment variables used for the storefront application
that ARE ONLY related to API/external data sources.

Please help to ensure that this separation is observed as, in the future, the
API suite may be exported for use in other applications.

*

interface IEnvironmentConfigAPI {
    REACT_APP_API_KEY: string;
    REACT_APP_BUILD_NUMBER: string;
    REACT_APP_AUTHORIZATION_API_BASE_URL: string;
    REACT_APP_CHASE_SCRIPT_HOST: string;
    REACT_APP_GOOGLE_TAG_MANAGER_ID: string;
    REACT_APP_INSURANCE_APP_API_BASE_URL: string;
    REACT_APP_LOAN_MGMT_API_BASE_URL: string;
    REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL: string;
    REACT_APP_RECAPTCHA_SITE_KEY: string;
    REACT_APP_RECAPTCHA_BYPASS: string;
    REACT_APP_RESOURCE_API_BASE_URL: string;
    REACT_APP_SAFETY_NET_LOADING_TIMER: string;
    REACT_APP_TENANT_API_BASE_URL: string;
    REACT_APP_TOKEN_API_BASE_URL: string;
    REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL: string;
    REACT_APP_USER_API_BASE_URL: string;
    REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT: string;
    BASIC_AUTHENTICATION_HEADER: string;
    REACT_APP_FOOTER_SECURITY_LOGO_URL: string;
    REACT_APP_DIGICERT_CID: string;
}

function setConfig(): IEnvironmentConfigAPI {
    if (import.meta.env.PROD) {
        return window.CONFIG_DIXUI as IEnvironmentConfigAPI;
    }
    return {
        REACT_APP_API_KEY: import.meta.env.REACT_APP_API_KEY as string,
REACT_APP_AUTHORIZATION_API_BASE_URL:import.meta.enV.REACT_APP_AUTHORIZATION_API_BASE_URL as string,
        REACT_APP_BUILD_NUMBER: import.meta.env.REACT_APP_BUILD_NUMBER as string,
        REACT_APP_CHASE_SCRIPT_HOST: import.meta.env.REACT_APP_CHASE_SCRIPT_HOST as string,
REACT_APP_GOOGLE_TAG_MANAGER_ID: import.meta.enV.REACT_APP_GOOGLE_TAG_MANAGER_ID as string,
REACT_APP_INSURANCE_APP_API_BASE_URL:import.meta.enV.REACT_APP_INSURANCE_APP_API_BASE_URL as string,
REACT_APP_LOAN_MGMT_API_BASE_URL: import.meta.enV.REACT_APP_LOAN_MGMT_API_BASE_URL as string,
REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL:import.meta.enV.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL as string,
        REACT_APP_RECAPTCHA_SITE_KEY: import.meta.env.REACT_APP_RECAPTCHA_SITE_KEY as string,
        REACT_APP_RECAPTCHA_BYPASS: import.meta.env.REACT_APP_RECAPTCHA_BYPASS as string,
REACT_APP_RESOURCE_API_BASE_URL: import.meta.enV.REACT_APP_RESOURCE_API_BASE_URL as string,
REACT_APP_SAFETY_NET_LOADING_TIMER: import.meta.enV.REACT_APP_SAFETY_NET_LOADING_TIMERas string.
        REACT_APP_TENANT_API_BASE_URL: import.meta.env.REACT_APP_TENANT_API_BASE_URL as string,
        REACT_APP_TOKEN_API_BASE_URL: import.meta.env.REACT_APP_TOKEN_API_BASE_URL as string,
        REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL: import.meta.env
            .REACT_APP_TEST_PAGE_INTERNAL_TOKEN_MGMT_URL as string,
        REACT_APP_USER_API_BASE_URL: import.meta.env.REACT_APP_USER_API_BASE_URL as string,
REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT:import.meta.enV.REACT_APP_ONETRUST_DATA_DOMAIN_SCRIPT as string.
        BASIC_AUTHENTICATION_HEADER: process.env.BASIC_AUTHENTICATION_HEADER as string,
REACT_APP_FOOTER_SECURITY_LOGO_URL: import.meta.enV.REACT_APP_FOOTER_SECURITY_LOGO_URLas string.
        REACT_APP_DIGICERT_CID: import.meta.env.REACT_APP_DIGICERT_CID as string,
    };
}

const config = setConfig();

export const isNonProdEnv =/dev|demo|localhost/.test(config.REACT_APP_INSURANCE_APP_API_BASE_URL);

export default config;

```
<!-- CODESCAN_FILE_END -->

---

### 21. `DIXUI/src/api/InsuranceAppService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/InsuranceAppService.ts" type=".ts" size="8888" lines="226" chars="8888" startLine="1729" endLine="1958" -->
ts
/* eslint-disable class-methods-use-this */

import { isValidUrl, LoanApplicationEntities } from 'commonui';
import { SS_CONSTANTS } from 'services/sessionStorage';
import {
    SubmitLoanAppRequestBody,
    IInsuranceApp,
    IInsuranceAppSummary,
    CobrandingPartner,
    InsuranceStartAppRequest,
    IInsuranceStartAppResponse,
    InsuranceAppQuoteResponse,
    InsuranceAppCancelResponse,
    FiInfo,
    GetCurrentVoiceEventStatus,
} from 'types/customTypes';
import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const baseUrl = appConfig.REACT_APP_INSURANCE_APP_API_BASE_URL;
const getUserTypePath = () => (sessionStorage.getItem(SS_CONSTANTS.ACCESS_TOKEN) ? 'agent' :'public');

export const InsuranceAppService = {
    startInsuranceApp: async (
        startRequest: InsuranceStartAppRequest,
        updatedBaseUrl?: string,
        updatedApiKey?: string
    ): Promise<IInsuranceStartAppResponse> => {
const resp = await restfulApi('${updatedBaseUrl ?? baseUrl}/v1/ext/start-insurance-application','posT',{
            headers: {
                'x-api-key': updatedApiKey || appConfig.REACT_APP_API_KEY,
                ...getGenericHeaders(),
            },
            body: startRequest,
        }];
        return resp;
    },
resumestartedApp: async (redirectId: string, captchaToken?: string): Promise<IInsuranceApp>
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/started-insurance-applications/${redirectId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
                },
            }
        ).then((result: any) => result.payload);
        return resp;
    },
getInsuranceApp: (insuranceAppId: string, captchaToken?: string): Promise<IInsuranceApp> =>
return restfulApi('${baseUrl}/v1/$getUserTypePath()}/insurance-applications/${insuranceAppId}','GET',{
            headers: {
                ...getGenericHeaders(),
                ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
            },
        }).then((result: any) => result.payload);
    },
    getInsuranceAppSummary: (
        tenantId: string,
        insuranceAppId: string,
        captchaToken?: string
    ): Promise<IInsuranceAppSummary> => {
        return restfulApi(
'${baseUrl}/v1/${getUserTypePath()}/insurance-application-summaries/${insuranceAppId}',
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    'x-tenant-id': tenantId,
                    ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
                },
            }
        ).then((result: any) => result.payload);
    },
    getCobrandingPartner: (partnerContractNumber: string): Promise<CobrandingPartner> => {
        return restfulApi(`${baseUrl}/v1/public/partner-info/${partnerContractNumber}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    getInsuranceCarriers: async (input: string): Promise<string[]> => {
        return restfulApi(`${baseUrl}/v1/public/carriers?contains=${input}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    getRoutingNumberFiInfo: async (input: string): Promise<FiInfo> => {
        return restfulApi(`${baseUrl}/v1/public/financial-institutions/${input}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((result: any) => result.payload);
    },
    updateInsuranceAppSegment: (
        insuranceAppId: string,
        navRequest: LoanApplicationEntities.IApplicationCallPayload,
        mode: 'none' | 'save',
        captchaToken?: string
    ): Promise<IInsuranceApp> => {
return restfulApi('${baseUrl}/v1/$(getUserTypePath()}/insurance-application-data/${insuranceAppId}','PUT',{
            body: { ...navRequest, mode },
            headers: {
                ...getGenericHeaders(),
                ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
            },
        }).then((result: any) => result.payload);
    },
    submitInsuranceApp: (
        insuranceAppId: string,
        submissionData?: SubmitLoanAppRequestBody,
        captchaToken?: string
    ): Promise<IInsuranceApp> => {
        return restfulApi(
'${baseUrl}/v1/${getUserTypePath()}/insurance-application-submissions/$insuranceAppId}',
            'POST',
            {
                body: { ...submissionData },
                headers: {
                    ...getGenericHeaders(),
                    ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
                },
            }
        ).then((result: any) => result);
    },
getCreditCardImageUrl: async (insuranceAppId: string, captchaToken?: string): Promise<string> => {
const resp = await restfulApi('${baseUrl}/v1/${getUserTypePath()}/card-payment-url/${insuranceAppId}','GET',{
            headers: {
                ...getGenericHeaders(),
                ...(captchaToken ? { 'X-CAPTCHA-TOKEN': captchaToken } : {}),
            },
        }];
        let iframeUrl = resp.payload;
        if (!isValidUrl(iframeUrl)) {
            iframeUrl = `https://${iframeUrl}`;
        }
        return iframeUrl;
    },
getCreditCardProcessedPayment: async (insuranceAppId: string, uId: string): Promise<Record<string, string>> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/card-payment-metadata/${insuranceAppId}/${uId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            }
        };
        return resp.payload as Record<string, string>;
    },
    getAppQuote: async (insuranceAppId: string): Promise<InsuranceAppQuoteResponse> => {
        const resp = await restfulApi(
            `${baseUrl}/v1/${getUserTypePath()}/insurance-application-quote/${insuranceAppId}`,
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            }
        };
        return resp.payload as InsuranceAppQuoteResponse;
    },
    getDocumentContent: async (documentId: string, insuranceAppId: string): Promise<Blob> => {
        const resp = await restfulApi(
'${baseUrl}/v1/${getUserTypePath()}/applications/${insuranceAppId}/documents/${documentId}/content',
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                },
            },
            true /* Return data is blob */
        };
        return resp;
    },
    cancelInsuranceApp: async (insuranceAppId: string, reason?: string): Promise<InsuranceAppCancelResponse> => {
let url = ‘${baseUrl}/v1/${getUserTypePath()}/insurance-application-cancel/${insuranceAppId}';
        if (reason) {
            url = `${url}?reason=${reason}`;
        }
        const resp = await restfulApi(url, 'POST', {
            headers: {
                ...getGenericHeaders(),
            },
        }];
        return resp.payload;
    },
    getRefreshedAccessToken: async (
        refreshToken: string
    ): Promise<{ accessToken: string; expiresAt: number; refreshToken: string }> => {
        const resp = await restfulApi(`${baseUrl}/v1/public/token/refresh`, 'POST', {
            body: { refreshToken },
            headers: {
                ...getGenericHeaders(),
            },
        }];
        return {
            accessToken: resp.ficusAccessToken,
            expiresAt: resp.expiresAt,
            refreshToken: resp.ficusRefreshToken,
        };
    },
getCurrentVoiceEvent: async (insuranceAppId: string): Promise<GetCurrentVoiceEventstatus>
        const url = `${baseUrl}/v1/agent/voice/${insuranceAppId}`;
        try {
            const resp = await restfulApi(url, 'GET', {
                headers: {
                    ...getGenericHeaders(),
                },
            }];
            return resp.payload as GetCurrentVoiceEventStatus;
        } catch {
            const defaultStatus: GetCurrentVoiceEventStatus = {
                eventStatus: undefined,
                id: 0,
                phoneNumber: '',
                accessCode: '',
            };
            return defaultStatus;
        }
    },
};

```
<!-- CODESCAN_FILE_END -->

---

### 22. `DIXUI/src/api/LoanManagementService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/LoanManagementService.ts" type=".ts" size="609" lines="15" chars="609" startLine="1964" endLine="1982" -->
   'ts
import { getGenericHeaders } from 'services/headers';
import { LoanForm } from '../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_LOAN_MGMT_API_BASE_URL;

export const LoanManagementService = {
    getLoanFormForProduct: (tenantId: string, productId: string): Promise<LoanForm> => {
        return restfulApi(`${root}/public/product-loan-form/${productId}`, 'GET', {
            headers: { ...getGenericHeaders(), 'x-tenant-id': tenantId },
        }).then((result: any) => result.payload);
    },
};

```
<!-- CODESCAN_FILE_END -->

---

### 23. `DIXUI/src/api/ProductService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/ProductService.ts" type=".ts" size="1151" lines="32" chars="1151" startLine="1988" endLine="2023" -->
  'ts
/* eslint-disable class-methods-use-this */
import { getGenericHeaders } from 'services/headers';
import { CoreProduct } from '../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const baseUrl = appConfig.REACT_APP_PRODUCT_MANAGEMENT_API_BASE_URL;

class ProductService {
public getActiveCoreProductForTenant = async (productId: string, tenantId: string): Promise<CoreProduct> => {
const resp = await restfulApi('${baseurl}/public/core-products/${productId}? resolveActive=true',,'GET',{
            headers: {
                ...getGenericHeaders(),
                'X-TENANT-ID': tenantId,
            },
        }];
        return resp.payload;
    };

    public listProductsForTenant = async (tenantId: string): Promise<CoreProduct[]> => {
        const resp = await restfulApi(`${baseUrl}/public/core-products`, 'GET', {
            headers: {
                ...getGenericHeaders(),
                'X-TENANT-ID': tenantId,
            },
        }];
        return resp.payload;
    };
}

export const productService = new ProductService();

```
<!-- CODESCAN_FILE_END -->

---

### 24. `DIXUI/src/api/ResourceManagementService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/ResourceManagementService.ts" type=".ts" size="750" lines="21" chars="750" startLine="2029" endLine="2053" -->
   'ts
import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_RESOURCE_API_BASE_URL;

export const ResourceManagementService = {
getResourceContent: (typeId: number, version: number, resourceId: string, tenantId: string)"v
        restfulApi(
'${root}/public/resource-content?tenantId=${tenantId}&typeId=${typeId}&version=${version}&resourceId=${resourceId}',
            'GET',
            {
                headers: {
                    ...getGenericHeaders(),
                    'x-tenant-id': tenantId,
                },
            },
            true /* Return data is blob */
        },
};

```
<!-- CODESCAN_FILE_END -->

---

### 25. `DIXUI/src/api/TenantService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/TenantService.ts" type=".ts" size="2144" lines="54" chars="2144" startLine="2059" endLine="2116" -->
  'ts
import { getGenericHeaders } from 'services/headers';
import { ITenantBranding, ITenantDetails, TenantBranding, TenantBrandingOption  from'../types/customTypes';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_TENANT_API_BASE_URL;
export const TenantService = {
    getTenants: (): Promise<any> => {
        return restfulApi(`${root}/tenants?pageSize=500`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }).then((resp) => {
            return resp.payload;
        }];
    },
    getTenantBranding: (tenantId: string): Promise<TenantBranding> => {
        return restfulApi(`${root}/public/tenant-brandings/${tenantId}`, 'GET', {
            headers: { ...getGenericHeaders(), 'X-TENANT-ID': tenantId },
        }).then((resp) => {
            return resp.payload;
        }];
    },
    getTenantBrandingOptions: (tenantId: string): Promise<TenantBrandingOption[]> => {
        return restfulApi(`${root}/branding-options`, 'GET', {
            headers: { ...getGenericHeaders(), 'X-TENANT-ID': tenantId },
        }).then((resp) => {
            return resp.payload;
        }];
    },
getTenantDetails: (tenantIdorContractNumberOrVanityUrl: string): Promise<ITenantDetails> =>
        const url = `${root}/public/tenants/${tenantIdOrContractNumberOrVanityUrl}`;
        return restfulApi(url, 'GET', {
            headers: {
                ...getGenericHeaders(),
                'x-tenant-id': tenantIdOrContractNumberOrVanityUrl,
            },
        }).then((resp: any) => {
            return resp.payload as ITenantDetails;
        }];
    },
    getTenantBrandings: (tenantId: string): Promise<ITenantBranding> => {
        const url = `${root}/public/tenant-brandings/${tenantId}`;
        return restfulApi(url, 'GET', {
            headers: {
                ...getGenericHeaders(),
                'x-tenant-id': tenantId,
            },
        }).then((resp: any) => {
            return resp.payload as ITenantBranding;
        }];
    },
};

```
<!-- CODESCAN_FILE_END -->

---

### 26. `DIXUI/src/api/TokenManagementService.ts`

<!-- CODESCAN_FILE_START path="DIXUI/src/api/TokenManagementService.ts" type=".ts" size="623" lines="18" chars="623" startLine="2122" endLine="2143" -->
  'ts
import { getGenericHeaders } from 'services/headers';
import { restfulApi } from '../utils/api-client';
import appConfig from './appConfig';

const root = appConfig.REACT_APP_TOKEN_API_BASE_URL;

export const TokenManagementService = {
    // get all user filters for the smart queue
    getAccessLevel: (contractId: string) =>
        restfulApi(`${root}/accessLevel/${contractId}`, 'GET', {
            headers: {
                ...getGenericHeaders(),
            },
        }],
    // delete all user filters for the smart queue
    deleteToken: () => restfulApi('${root}/oauth2/token','DELETE'),


```
<!-- CODESCAN_FILE_END -->

---

### 27. ^DIXUI/src/components/atoms/AgentApprovalModal/__TEsT__/AgentApprovalModal.test.tsx

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/AgentApprovalModal/__TEsT__/AgentApprovalModal.test.tsx" type=".tsx" size="4632" lines="133" chars="4632" startLine="2149" endLine="2285" -->
   tsx
import { describe, expect, it, vi } from 'vitest';
import React, { useEffect, usestate  from 'react';
import { fireEvent, render, screen  from '@testing-library/react';
import { axe } from 'vitest-axe';
import { TestProviders  from '../../../../tests/TestProviders';
import { IInsuranceApp, Underwritingstatus  from '../../../../types/customTypes';
import { useAgentApprovalModal } from '../useAgentApprovalModal'

const AgentApprovalModalwrapper = (
    app,
    onContinue,

    app: IInsuranceApp;
    onContinue?: () => void;
}): JSX.Element => {
    const [loading, setLoading] = usestate(true);
    const showAgentApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: app,
        onContinue,
    }};
    useEffect(() => {
        if(!loading){
            return;
        }
        showAgentApprovalModal?.();
        setLoading(false);
    },[loading, showAgentApprovalModal]);

    return <div />;

describe('AgentApprovalModal Test Cases',() => {
    it('Should demonstrate no aXe violations', async () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
            },
        as any;
        const { container } = render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };
        const results = await axe(container, {
            rules: {
                'aria-allowed-attr': { enabled: false ,
                 'aria-prohibited-attr': { enabled: false },
            },
        }];
        expect(results).toHaveNoViolations();
    }};

    it('Should render Approved modal with correct content', () => {
        const mockInsuranceApp = {
            insuranceAppId: ‘12345',
externalApp: {
                underwritingStatus: UnderwritingStatus.APPROvED,
            },
        as any;
        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('AGENT_APPROVAL__APPROVED_HEADER')).toBeInTheDocument();
        expect(screen.getByText('AGENT_APPROVAL__APPROVED_MESSAGE')).toBeInTheDocument();
    }};

    it('Should render Declined modal with correct content', () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
            },
        as any;
        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('AGENT_APPROVAL__DECLINED_HEADER')).toBeInTheDocument();
        expect(screen.getByText('AGENT_APPROVAL__DECLINED_MESSAGE')).toBeInTheDocument();
    }};

    it('Should render Declined modal with custom modal config when provided', () => {
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.DECLINED,
                modals:[
                    {
id:'AGENT-DECLINED-MODAL'
                        title: 'Custom Declined Title',
                        body: 'Custom declined message for testing purposes.',
                    },
                ],
            },
        as any;

        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} />
            </TestProviders>
        };

        expect(screen.getByText('Custom Declined Title')).toBeInTheDocument();
expect(screen.getByText('Custom declined message for testing purposes.')).toBeInTheDocument();
    }};

    it('Should call onContinue callback when continue button is clicked', async () => {
        const onContinueMock = vi.fn();
        const mockInsuranceApp = {
            insuranceAppId: '12345',
            externalApp: {
                underwritingStatus: UnderwritingStatus.APPROVED,
            },
        } as any;

        render(
            <TestProviders>
                <AgentApprovalModalwrapper app={mockInsuranceApp} onContinue={onContinueMock} />
            </TestProviders>
        };

        const continueBtn = await screen.findByRole('button', { name: 'oKAY' );
        fireEvent.click(continueBtn);

        expect(onContinueMock).toHaveBeenCalled();
    }};


```
<!-- CODESCAN_FILE_END -->

---

### 28. DIxUI/src/components/atoms/AgentApprovalModal/AgentApprovalModalBody.stories.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/AgentApprovalModal/AgentApprovalModalBody.stories.tsx" type=".tsx" size="2950" lines="93" chars="2950" startLine="2291" endLine="2387" -->
   tsx
import { useEffect, useMemo, useRef } from 'react';
import type { StoryFn } from '@storybook/react';
// eslint-disable-next-line import/no-unresolved
import { fn } from 'storybook/test';
import { AgentApprovalModalBody } from './AgentApprovalModalBody';
import  useAgentApprovalModal } from './useAgentApprovalModal';

export default {
    title: 'Atoms/AgentApprovalModalBody',
    component: AgentApprovalModalBody,


const mockInsuranceAppResponse =
    insuranceAppId: '123',
    externalApp: {
        underwritingstatus: 'Approved',
        modals:[
            {
                id: 'AGENT-APPROVED-MODAL',
                title: 'Application Approved!',
body: 'Congratulations! Your insurance application has been approved by our underwriting team. You can now proceed with the next steps.',
                continueButtonText: 'Continue',
                cancelButtonText: 'Edit Coverage',
            },
            {
id: 'AGENT-DENIED-MODAL'
                title: 'Application Status Update',
body: 'After careful review, your application cannot be approved at this time. Please contact our customer service team for more information.',
                continueButtonText: 'OKk',
            },
        ],
    },


export const Approved: StoryFn< onContinue: () => void }> = ({ onContinue }) =>
    const didshowModal = useRef(false);
    const showApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: mockInsuranceAppResponse as any,
        onContinue,
    }};
    const showApprovalModalRef = useRef(showApprovalModal);
    showApprovalModalRef.current = showApprovalModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showApprovalModalRef.current?.():
        }
    },[;

    return null;


Approved.storyName = 'Approved';
Approved.args = {
    onContinue: fn(),


export const Denied: StoryFn< onContinue: () => void }> = (({ onContinue }) => {
    const didshowModal = useRef(false);
    const deniedInsuranceAppResponse = useMemo(
         ()=>(
             ..mockInsuranceAppResponse,
            externalApp: {
                  ..mockInsuranceAppResponse.externalApp,
                underwritingstatus: 'Denied',
            },
        }],
        []
    ];

    const showApprovalModal = useAgentApprovalModal({
        insuranceAppResponse: deniedInsuranceAppResponse as any,
        onContinue,
    }};
    const showApprovalModalRef = useRef(showApprovalModal);
    showApprovalModalRef.current = showApprovalModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showApprovalModalRef.current?.():
        }
    },[;

    return null;


Denied.storyName = 'Denied';
Denied.args = {
    onContinue: fn(),


```
<!-- CODESCAN_FILE_END -->

---

### 29.^DIXxUI/src/components/atoms/AgentApprovalModal/AgentApprovalModalBody.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/AgentApprovalModal/AgentApprovalModalBody.tsx" type=".tsx" size="1513" lines="39" chars="1513" startLine="2393" endLine="2435" -->
.'tsx
import React, { useContext } from 'react';
import { Markdown } from 'commonui'
import { useTypedTranslation } from 'i18n';
import { InsuranceAppContext } from 'contexts/InsuranceAppContext';
import { SCContent, SCHeader } from './styles';

export interface AgentApprovalModalBodyProps {
    modalType: 'Approved' | 'Declined';


export const AgentApprovalModalBody = ( modalType }: AgentApprovalModalBodyProps): JSX.ElementI null => {
    const { t } = useTypedTranslation();
    const { insuranceAppResponse } = useContext(InsuranceAppContext);
    if (!insuranceAppResponse){
        return null;
    }

    // Find the appropriate modal configuration from externalApp.modals
    const modalId = modalType === 'Approved' ? 'AGENT-APPROVED-MODAL' : 'AGENT-DECLINED-MODAL';
    const modalConfig = insuranceAppResponse.externalApp.modals?.find((modal) => modal.id ===

    // Fallback to translation keys if modal config is not found
const headerText =
modalConfig?.title
(modalType === 'Approved' ? t('AGENT_APPROVAL__APPROVED_HEADER') : t('AGENT_APPROVAL__DECLINED_HEADER'));

    const messageText =
        modalConfig?.body Il
(modalType === 'Approved' ? t('AGENT_APPROVAL__APPROVED_MESSAGE') : t('AGENT_APPROVAL__DECLINED_MESSAGE'));
    return(
        >>
            <SCHeader>{headerText}</SCHeader>
            <SCContent>
                <Markdown text={messageText} />
            </SCContent>
        >[>
    ];


```
<!-- CODESCAN_FILE_END -->

---

### 30. ‘DIxUI/src/components/atoms/AgentApprovalModal/index.ts'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/AgentApprovalModal/index.ts" type=".ts" size="212" lines="4" chars="212" startLine="2441" endLine="2448" -->
  'ts
export { AgentApprovalModalBody } from './AgentApprovalModalBody'
export { useAgentApprovalModal } from './useAgentApprovalModal'
export type { AgentApprovalModalBodyProps } from './AgentApprovalModalBody

```
<!-- CODESCAN_FILE_END -->

---

### 31. ‘DIxUI/src/components/atoms/AgentApprovalModal/styles.ts

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/AgentApprovalModal/styles.ts" type=".ts" size="1200" lines="48" chars="1200" startLine="2454" endLine="2505" -->
ts
import  Theme } from 'commonui'
import styled from 'styled-components';

export const SCHeader = styled.h1
    display: flex;
    padding: 0px Opx 24px 0px;
`;

export const sccontent = styled.div
    padding: Opx 16px;
    display: flex;
    flex-direction: column;
    gap: 16px;


export const scMessage = styled.div'
    ${Theme.getFontstyles('body1')};
    color: #262c30;
    line-height: 1.5;


export const scstatusContainer = styled.div
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 16px;
    border-radius: 8px;
    background-color: #f8f9fa;


export const ScstatusIcon = styled.div<{ status: 'approved' I 'denied' }>'
    width: 24px;
    height: 24px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: ${(props) => (props.status === 'approved' ? '#28a745' : '#dc3545')};
    color: white;
    font-weight: bold;


export const ScstatusText = styled.div<{ status: 'approved' I 'denied' }>'
    ${Theme.getFontstyles('title6')};
    font-weight: 500;
    color: ${(props) => (props.status === 'approved' ? '#28a745' : '#dc3545')};


```
<!-- CODESCAN_FILE_END -->

---

### 32. ‘DIxuI/src/components/atoms/AgentApprovalModal/useAgentApprovalModal.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/AgentApprovalModal/useAgentApprovalModal.tsx" type=".tsx" size="2263" lines="57" chars="2263" startLine="2511" endLine="2571" -->
.'tsx
import React, { useContext } from 'react';
import { DisplayMode, IUseModalProps, useConfirmModal } from 'commonui';
import { useTypedTranslation } from 'i18n';
import { IInsuranceApp  from 'types/customTypes';
import { InsuranceAppContext } from 'contexts/InsuranceAppContext';
import { AgentApprovalModalBody } from './AgentApprovalModalBody';

export function useAgentApprovalModal(params?: { insuranceAppResponse?: IInsuranceApp;onContinue?:() => void }) {
    const insuranceCtx = useContext(InsuranceAppContext);
const insuranceAppResponse = params?.insuranceAppResponse ?? insuranceCtx.insuranceAppResponse:
    const onContinue = params?.onContinue;
    const showConfirmModal = useConfirmModal();
    const { t } = useTypedTranslation();

    const handleContinue = () => {
        if (onContinue){
            onContinue();
        }
    };

    if (!insuranceAppResponse) {
        return undefined;
    }

    return async () => {
        const underwritingstatus = insuranceAppResponse.externalApp?.underwritingstatus;
const modalType: 'Approved' | 'Declined' = underwritingStatus === 'Approved' ?'Approved' : 'Declined';

        const modalProps: IUseModalProps = {
            body:(
                <InsuranceAppContext.Provider value={ ...insuranceCtx, insuranceAppResponse }}>
                    <AgentApprovalModalBody modalType={modalType} />
                </InsuranceAppContext.Provider>
            },
            ariaTitle:
modalType === 'Approved' ? t('AGENT_APPROVAL__APPROVED_HEADER') : t('AGENT_APPROVAL__DECLINED_HEADER'),
            modalwindowClassName: 'agent-approval-modal agent-approval-modal--${modalType}',
            width: '512px',
            continueBtnDisabled: false,
            onContinueBtnClick: handleContinue,
            onclose:() => {,
            continueBtnText: 'OKAY',
            displayMode: DisplayMode.LIGHT,
            stacked: true,
        };

        try {
            const modal = await showConfirmModal(modalProps);
            return modal;
        } catch (error)
            // eslint-disable-next-line no-console
            console.error(error);
        }
        return undefined;
    };


```
<!-- CODESCAN_FILE_END -->



### 33. ‘DIXUI/src/components/atoms/CardTag/__TEST__/CardTag.test.tsx

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CardTag/__TEST__/CardTag.test.tsx" type=".tsx" size="798" lines="22" chars="798" startLine="2577" endLine="2602" -->
   'tsx
import { describe, expect, it  from 'vitest';
import React from 'react';
import { render, screen } from '@testing-library/react';
import { axe } from 'vitest-axe';
import { CardTag } from '../CardTag';
import { CardTagType } from '../ I../../../types/customTypes';

describe('CardTag',()=>{
    it('Should demonstrate no aXe violations (Approved)', async () => {
        const { container  = render(<CardTag id='- type={CardTagType.APPRoVED} />);
        const results = await axe(container);
        expect(results).toHaveNoViolations();
    }};

    it('Should render content (Approved)',() => {
        render(<CardTag id='- type={CardTagType.APPROVED} />);

const text = screen.queryByText('CARD_TAG_APPROVED');
        expect(text).toBeVisible();
    }};


```
<!-- CODESCAN_FILE_END -->



### 34. ‘DIxUI/src/components/atoms/CardTag/CardTag.tsx'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CardTag/CardTag.tsx" type=".tsx" size="965" lines="31" chars="965" startLine="2608" endLine="2642" -->
  *'tsx
import React from 'react';
import { useTypedTranslation } from 'i18n';
import { CardTagType } from 'types/customTypes';
import { ITagProps, ICardTagProps } from './types';
import { SCCardTag, SCTag } from './styles';

const CardTag = ({ type: targetType, id : ICardTagProps): JSX.Element => {
    const { t } = useTypedTranslation();
    const allTagProps: ITagProps[] = [
        {
            id:"${id}-approved',
            type: CardTagType.APPROVED,
            bgColor: '#193062',
            fontColor:'#FFFFFF',
            text: t('CARD_TAG__APPROVED'),
        },
    ];

    return(
        <SCCardTag id={id}>
            {allTagProps.map(({ id, type, bgColor, fontColor, text ) => (
<scTag key={id} id={id} displayed={type === targetType} bgColor={bgColor} fontColor={fontColor}>
                    {text}
                </SCTag>

        </SCCardTag>
    ];


export { CardTag };

```
<!-- CODESCAN_FILE_END -->

---

### 35. ‘DIxUI/src/components/atoms/CardTag/index.ts'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CardTag/index.ts" type=".ts" size="28" lines="2" chars="28" startLine="2648" endLine="2653" -->
  'ts
export * from './CardTag';

```
<!-- CODESCAN_FILE_END -->



### 36. ‘DIxUI/src/components/atoms/CardTag/styles.ts

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CardTag/styles.ts" type=".ts" size="1382" lines="49" chars="1382" startLine="2659" endLine="2711" -->
ts
import styled, { css } from 'styled-components';
import { Theme } from 'commonui';

export const ScCardTag = styled.div'
    position: absolute;
    top: 0;
    left: o;
    overflow: hidden;
    height: 24px;
    width: 240px;
    border-top-left-radius: 2opx;


export const ScTag = styled.div<{ displayed: boolean; bgColor?: string; fontColor?: string }>
    position: absolute;
    ${Theme.getFontStyles('label4')}
    padding: 0 20px;
    height: 24px;
    line-height: 24px;
    font-weight: 500;
    text-transform: uppercase;
    white-space: nowrap;
    color: ${Theme.getColor('contrastwhite')};
    border-bottom-right-radius: 2opx;
    transition-property: left, visibility;
    transition-duration: 0.3s, Os;
    transition-timing-function: ease-out, linear;
    transition-delay: Os, 0.3s;
    left: -400px;
    visibility: hidden;

    ${({ displayed ) =>
        displayed &&
        css'
            left: o;
            transition-timing-function: ease-in, linear;
            transition-delay: Os, Os;
            visibility: visible;
        `}

    ${({ bgColor, fontColor }) =>
        bgColor &&
        fontColor &&
        css'
            color: ${fontColor.startswith('#') ? fontColor : ‘#${fontColor}'};
            background-color: ${bgColor.startswith('#') ? bgColor : ‘#${bgColor}'};
        `}
`;

```
<!-- CODESCAN_FILE_END -->



### 37. ‘DIxUI/src/components/atoms/CardTag/types.ts'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CardTag/types.ts" type=".ts" size="274" lines="15" chars="274" startLine="2717" endLine="2735" -->
   ts
import { CardTagType } from 'types/customTypes';

export interface ITagProps {
    id: string;
    type: CardTagType;
    bgColor?: string;
    fontColor?: string;
    text: string;


export interface ICardTagProps {
    type: CardTagType;
    id?: string:


```
<!-- CODESCAN_FILE_END -->

---

### 38. ‘DIXUI/src/components/atoms/ChasePaymentModal/__TEsT__/ChasePaymentModal.test.tsx

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/__TEsT__/ChasePaymentModal.test.tsx" type=".tsx" size="2849" lines="67" chars="2849" startLine="2741" endLine="2811" -->
"tsx
import { describe, expect, it, vi } from 'vitest';
import React from 'react';
import { fireEvent, render, waitFor } from '@testing-library/react';
import { axe } from 'vitest-axe';
import { TestProviders } from '../../../../tests/TestProviders';
import { ChasePaymentModalBody } from '../ChasePaymentModalBody';
import { CaptchaAction, getCaptchaToken } from '../../../../utils/recaptcha';

describe('ChasePaymentModal Test Cases',() => {
    it('Should demonstrate no aXe violations', async () => {
        const props = {
insuranceAppId:123',
            hasPmtDetails: false,
            setHasPmtDetails: vi.fn(),
            setPmtDetailsFormData: vi.fn(),
            onGoBack: vi.fn(),
            setMaxAttemptsReached: vi.fn(),
            productSpec: JsoN.stringify(
                sections: [
                    {
                        sectionCode: 'FUNDING',
                        isused: true,
                        settings: [
{ settingCode: 'FIELD-CARD-PAYMENT-MODAL-HEADER', ValueType: 'code', value: 'Header test' },
{ settingCode: 'FIELD-CARD-PAYMENT-MODAL-FOOTER', ValueType: 'code', value: 'Footer test' },
                        ],
                    },
                ],
            }],
        };
        const { container } = render(
            <TestProviders>
                <ChasePaymentModalBody {...props} />
            </TestProviders>
        };
        const results = await axe(container):
        expect(results).toHaveNoViolations():
    }};

    it('sends a payment token when requesting the card iframe', async () => {
        const getChaseIframeUrl = vi.fn().mockResolvedValue('https://example.com/payment');
        vi.mocked(getCaptchaToken).mockResolvedValueOnce('payment-token'):
        render(
            <TestProviders>
                <ChasePaymentModalBody
                    insuranceAppId='app-1'
                    hasPmtDetails={false}
                    setHasPmtDetails={vi.fn()}
                    setPmtDetailsFormData={vi.fn()}
                    onGoBack={vi.fn()}
                    setMaxAttemptsReached={vi.fn()}
                    getChaseIframeUrl={getChaseIframeUrl}

             </TestProviders>
        };
        // eslint-disable-next-line testing-library/no-node-access
        const scripts = document.querySelectorAll('script[src*="hpfParent.min.js"j');
        const script = scripts.item(scripts.length - 1);
        expect(script).not.toBeNull();
        fireEvent.load(script!);
        await waitFor(() => {
            expect(getChaseIframeUrl).toHaveBeenCalledwith('app-1','payment-token');
        }];
        expect(getCaptchaToken).toHaveBeenCalledwith(CaptchaAction.Payment);
    }};


```
<!-- CODESCAN_FILE_END -->



### 39. ‘DIxUI/src/components/atoms/ChasePaymentModal/__TEsT__/utils.test.tsx'

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/__TEsT__/utils.test.tsx" type=".tsx" size="9996" lines="284" chars="9996" startLine="2817" endLine="3104" -->
   'tsx
import { describe, expect, test, vi } from 'vitest';
import React from 'react';
import { ChaseTransactionErrorEvent } from '../types';
import +
    createPaymentEventListener,
    NotificationFunctions,
    getChaseIframeLoadScript,
    addwindowEventOverrides,
    removewindowEventoverrides,
} from ' ../utils'

describe('ChasePaymentModal utils Test Cases',() => {
    test('Test iframe event handlers', () => {
        let clearCounter = O;
        let notification: any = {};

        const mockNotifFuncs: NotificationFunctions = {
            clearAllDisplayNotifications(): void {
                clearCounter += 1;
            },
            addNotification(notification_: any): void {
                notification = notification_;
            },
        };

        const setuid = vi.fn();
        const setHasPmtDetails = vi.fn();
        const onGoBack = vi.fn();
        const closeModal = vi.fn();

        const listener = createPaymentEventListener(
            mockNotifFuncs,
            setUid,
            false,
            setHasPmtDetails,
            onGoBack,
            closeModal,
            ()=>
        };

        const startPaymentEvent = {
            data: {
                subject: 'startPayment',
                content: -',
            },
        } as MessageEvent<any>;

        listener(startPaymentEvent);
        expect(clearCounter).toBe(1);

        const cancelPaymentEvent = {
            data: {
                subject: 'cancelPayment',
                content: ,
            },
} as MessageEvent<any>;

        listener(cancelPaymentEvent);
        expect(onGoBack).toHaveBeenCalled();
        expect(closeModal).toHaveBeenCalled();

        const completePaymentEvent = {
            data: {
                subject: 'completePayment',
                content: -',
            },
        } as MessageEvent<any>;

        listener(completePaymentEvent);
        expect(setUid).toHaveBeenCalled();
        expect(setHasPmtDetails).toHaveBeenCalled():

        const handleTxnErrorsEvent = {
            data: {
                subject: 'handleTransactionErrors',
                content: -',
            },
        } as MessageEvent<any>;

        listener(handleTxnErrorsEvent);
        expect(notification).tostrictEqual(
            dismissable: true,
            display: 'GLOBAL',
            errorCode: 'ERR_CC_PAYMENT_INFO',
            icon: 'error',
            message: 'please update with a valid credit card.',
            title: 'Invalid payment information.',
            type: 'ERROR',
        }];
    }};

    test('Test iframe error event messages', () => {
        let clearCounter: number = O;
        let notification: any = {};

const mockNotifFuncs: NotificationFunctions =
            clearAllDisplayNotifications(): void {
                clearCounter += 1;
            },
            addNotification(notification_: any): void {
                notification = notification_;
            },
        };

        const setuid = vi.fn();
        const setHasPmtDetails = vi.fn();
        const onGoBack = vi.fn();
        const closeModal = vi.fn();

        const listener = createPaymentEventListener(
            mockNotifFuncs,
            setUid,
            false,
            setHasPmtDetails,
            onGoBack,
            closeModal,
            ()=>
        };

        const errorContent: ChaseTransactionErrorEvent[] = [
            {
                status_message: 'First error',
            },
            {
                status_message: 'Second error',
            },
        ] as ChaseTransactionErrorEvent[l;

        const handleTxnErrorsEvent = {
            data: {
                subject: 'handleTransactionErrors',
                content: errorContent,
            },
        } as MessageEvent<any>;

        listener(handleTxnErrorsEvent);
        expect(JsoN.stringify(notification)).toBe(
            JSoN.stringify({
                type: 'ERROR',
                display: 'GLOBAL',
                title: 'Invalid payment information.',
                message:(
                    <div>
                        <p>Please fix the following issues:</p>
                        {errorContent.map((v) => (
                             <li>{v.status_message}</li>
                         ]}}
                    </div>
                },
                dismissable: true,
                icon: 'error',
                errorCode: 'ERR_CC_PAYMENT_INFO',
            }]
        };
        expect(clearCounter).tostrictEqual(o);


    test('getChaseIframeLoadScript points at the Chase parent script', () => {
        expect(getChaseIframeLoadScript()).toContain('includes/hpfParent.min.js');
    }};

    describe('window event overrides',() => {
        test('addwindowEventoverrides replaces the Chase alert handlers with no-ops', () => {
            const fakewindow = {} as unknown as window & Record<string, unknown>;

addwindowEventOverrides(fakewindow);

            expect(typeof fakewindow.handleTransactionErrors).toBe('function');
            expect(typeof fakewindow.handlePaymentErrors).toBe('function');
            expect((fakewindow.handlePaymentErrors as () => void)()).toBeUndefined();
        }];

        test('removewindowEventoverrides clears the overridden handlers', () => {
            const fakewindow = {} as unknown as window & Record<string, unknown>;

            addwindowEventoverrides(fakewindow);
            removewindowEventOverrides(fakeindow);

            expect(fakewindow.handlePaymentErrors).toBeNull();
            expect(fakewindow.cancelPayment).toBeNull();
        }];
    }};

    describe('remaining iframe event subjects', () => {
        const buildListener = (hasPmtDetails: boolean) => {
            const addNotification = vi.fn();
            const clearAllDisplayNotifications = vi.fn();
const onGoBack = vi.fn();
            const closeModal = vi.fn();
            const incrementAttempts = vi.fn();
            const listener = createPaymentEventListener(
                { addNotification, clearAllDisplayNotifications },
                vi.fn(),
                hasPmtDetails,
                vi.fn(),
                onGoBack,
                closeModal,
                incrementAttempts
            };
            return { listener, addNotification, onGoBack, closeModal, incrementAttempts };
        };

        test('init does nothing',() => {
            const { listener, addNotification, closeModal } = buildListener(false);

            listener({ data: { subject: 'init', content: - } } as MessageEvent);

            expect(addNotification).not.toHaveBeenCalled();
            expect(closeModal).not.toHaveBeenCalled():
        }];

        test('cancelPayment closes without going back when payment details already exist', ()
            const { listener, onGoBack, closeModal } = buildListener(true);

            listener({ data: { subject: 'cancelPayment', content: -- } } as MessageEvent);

            expect(onGoBack).not.toHaveBeenCalled();
            expect(closeModal).toHaveBeenCalled();
        }];

        test('completePayment forwards the uid from the event content', () => {
            const setUID = vi.fn();
            const listener = createPaymentEventListener(
                { addNotification: vi.fn(), clearAllDisplayNotifications: vi.fn() },
                setUID,
                false,
                vi.fn(),
                vi.fn(),
                vi.fn(),
                vi.fn()
            };

listener({ data: { subject: 'completePayment', content: { uid: 'uid-1' } } } as MessageEvent);

            expect(setUID).toHaveBeenCalledwith('uid-1');
        }];

        test('handlePaymentErrors adds an error notification and counts the attempt', () => {
            const { listener, addNotification, incrementAttempts } = buildListener(false);

            listener({ data: { subject: 'handlePaymentErrors', content: -- } } as MessageEvent);

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({ errorCode: 'ERR_CC_PAYMENT_INFO', type: 'ERROR' )
            };
            expect(incrementAttempts).toHaveBeenCalled();
        }];

        test('whatsThis adds an informational notification', () => {
            const { listener, addNotification  = buildListener(false);

            listener({ data: { subject: 'whatsThis', content: -' } } as MessageEvent);

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({
                    type: 'INFO',
                    title: 'CvC stands for Card Verification Code.',
                }}
            };
        }];

        test('an unknown subject is logged and ignored', () => {
            const consoleLog = vi.spyon(console, 'log').mockImplementation(() => undefined);
            const { listener, addNotification  = buildListener(false);

            listener({ data: { subject: 'somethingElse', content: ' } } as MessageEvent);

            expect(addNotification).not.toHaveBeenCalled();
            expect(consoleLog).toHaveBeenCalledwith('Unhandled event type');
            consoleLog.mockRestore();
        }];

        test('an empty error array falls back to the default message', () => {
            const { listener, addNotification  = buildListener(false);

listener({ data: { subject: 'handleTransactionErrors', content: []  } as MessageEvent):

            expect(addNotification).toHaveBeenCalledwith(
                expect.objectContaining({ message: 'please update with a valid credit card.' })
            };
        }];
    }};
}};

```
<!-- CODESCAN_FILE_END -->



### 4o. DIxUI/src/components/atoms/ChasePaymentModal/chaseFormStyles.css

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/chaseFormStyles.css" type=".css" size="4222" lines="185" chars="4222" startLine="3110" endLine="3298" -->
  'css
body
    font-family: "GTAmerica", "Helvetica", sans-serif;
    font-size: 14px;
    margin: O;
    overflow-x: hidden;


.hps-row {
    padding-top: 12px;


.hps-submit-row
    padding-right: 24px;
    display: block;
    justify-content: space-evenly:
    gap: 16px;
    margin-bottom: 12px;

    @media (max-width: 374px) {
        flex-direction: column;
        gap: Opx;
    }


.hps-custom-first-row {
  padding-top: Opx;

.hps-custom {
  display: flex;
  flex-direction: column;

  ＆ label {
    padding-top: Opx;
  }

.hps-custom-multifield {
  display: block;
  flex-wrap: wrap;
  gap: 0px 16px;
  margin-right: 48px;


.hps-row-month-wrap {
  overflow: visible;
  width: 225px;


.creNameLabel, .creTypeLabel, .creNumberLabel, .creCVV2Label, .creExpirationLabel, .creZipCodeLabel {
    color: #576975;
    margin-bottom: 8px;
    padding-top: 24px;
    padding-right: 12px;
    font-size: 14px;


.creNameField, .creNumberField, .creCVV2Field, .creZipCodeField {
    font-family: "GTAmerica", "Helvetica", sans-serif;
    font-size: 14px;
    background-color: #f3f5f5;
    border: 1px solid #677178;
    border-radius: 10px;
    padding-left: 12px;
padding-right: 12px;
    margin-top: 8px;
    height: 38px;
    color: #262c30;
    padding-bottom: Opx;
    padding-top: Opx;

    &:focus {
        outline: none;
        border-color: #131515;
        box-shadow: rgba(230, 234, 235, 0.2) -1px -4px 6px 0px inset;
    }

    &::placeholder {
      color: #576975;
    }


.creTypeField, .creExpirationMonthField, .creExpirationYearField
    font-family: "GTAmerica", "Helvetica", sans-serif;
    appearance: none;
    padding: 10px 12px;
    border-radius: 10px;
    color: #262c30;
    border: 1px solid #677178;
    background-color: #f3f5f5;
    line-height: 20px;
    font-size: 14px;
    padding-right: 34px;
background-image:url('data : image/svg+xml,%3Csvg%20width%3D%2216%22%20height%3D%228%22%20viewB0x%3D%220%200%2016%208%22%20fi11%3D%22none%22%20xmlns%3D%22http%3A%2F%2Fwww.w3 .0rg%2F2000%2Fsvg%22%3E%0A%3Cpath%20d%3D%22M8.00122%205.50466L1.56015%200.337912L0.370117%201.56944L7.38694%207.1978L7.3882%207.1988L8.00092%207.6838L8.61431%207.196168.61516%207.19548L15.6324%201.56678L14.4452%200.337891L8.00122%205.50466Z%22%20fi11%3D%22%23262C30%22%2F%3E%0A%3C%2FsVg%3E') ;
    background-repeat: no-repeat;
    background-position-x: calc(100% - 10px);
    background-position-y: 15px;
    height: 40px;

    &:focus {
        outline: none;
        border-color: #131515;
        box-shadow: rgba(230, 234, 235, 0.2) -1px -4px 6px 0px inset;
    }


.creCVV2WhatLink {
    color: #576975;
    margin-left: 2px;


.creExpirationMonthField {
    margin-right: 16px;

    @media (max-width: 374px){
      margin-right: 8px;
    }


.creNameLabel {
    padding-top: Opx;


.creNameField, .creNumberField {
    width: 100%;
    max-width: calc(100vw - 48px);


.creTypeField {
    max-width: calc(100vw - 22px)


.creZipCodeField {
    max-width: calc(100vw - 132px);
    width: 160px;
    margin-top: Opx;

    @media (max-width: 374px) {
      max-width: unset;
    }


.creCVV2Field {
  margin-top: Opx;
  max-width: calc(100vw - 12px);
  width: 100%;


.mainTable {
    width: 100%;


.creAmountRow, .creAmountLabel, .orderIdRow, .creOrderIdBlock
    display: none;


.completeButton {
    font-family: "GTAmerica","Helvetica", sans-serif;
    background-color: #193062;
    color: #ffffff;
    padding: 10px 40px;
    border-radius: 43px;
    border: 1px solid transparent;
    width: 100%;
    font-size: 14px;
    margin-top: 24px;
    text-transform: uppercase;
    cursor: pointer;

    @media (max-width: 374px){
      margin-top: 12px;
    }


.cancelButton {
    font-family: "GTAmerica", "Helvetica", sans-serif;
    background-color: transparent;
    color: #262c30;
    padding: 10px 20px;
    border-radius: 43px;
    border: 1px solid #262C30;
    width: 100%;
    font-size: 14px;
    margin-top: 16px;
    text-transform: uppercase;
    cursor: pointer;

```
<!-- CODESCAN_FILE_END -->

---

### 41. ‘DIxUI/src/components/atoms/ChasePaymentModal/chaseIframe.html'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/ChasePaymentModal/chaseIframe.html" type=".html" size="3168" lines="62" chars="3168" startLine="3304" endLine="3369" -->
"*html
<div id="errorMsg"></div>
<div class="mainTable">
    <div class="hps-row hps-custom-first-row">
        <label for="billing_name" class="creNameLabel">Name on Card</label>
<input type="text" id="billing_name" name="billing_name" autocomplete="cc-name" aria-label="{billing_name}" class="creNameField" required="required" placeholder="Enter name oncard" />
    </div>
    <div class="hps-row">
<label for="pan" class="creNumberLabel">Credit Card Number</label>
<input type="text" id="pan" name="pan" autocomplete="cc-number" aria-label=" {card_number}" required="required" class="creNameField" placeholder="Enter credit card number"
    </div>
    <div class="hps-custom-multifield">
        <div class="hps-row hps-custom">
<label for="exp_month" class="creExpirationLabel">Expiration Date</label>
            <div class="hps-row-month-wrap">
<select id="exp_month" name="exp_month" autocomplete="cc-exp-month" aria-label=" {exp_month}" required="required" class="creExpirationMonthField">
                    <option value="01">{month_01}</option>
                    <option value="02">{month_02}</option>
                    <option value="03">{month_03}</option>
                    <option value="04">{month_04}</option>
                    <option value="05">{month_05}</option>
<option value="06">{month_06}</option>
                    <option value="07">{month_07}</option>
                    <option value="08">{month_08}</option>
                    <option value="09">{month_09}</option>
                    <option value="10">{month_10}</option>
                    <option value="11">{month_11}</option>
                    <option value="12">{month_12}</option>
                </select>
<select id="exp_year" name="exp_year" autocomplete="cc-exp-year" aria-label=" {exp_year}" required="required" class="creExpirationYearField">
                    <option value="2024">2024</option>
                    <option value="2025">2025</option>
                    <option value="2026">2026</option>
                    <option value="2027">2027</option>
                    <option value="2028">2028</option>
                    <option value="2029">2029</option>
                    <option value="2030">2030</option>
                    <option value="2031">2031</option>
                    <option value="2032">2032</option>
                    <option value="2033">2033</option>
                    <option value="2034">2034</option>
                    <option value="2035">2035</option>
                    <option value="2036">2036</option>
                    <option value="2037">2037</option>
                    <option value="2038">2038</option>
                </select>
            </div>
        </div>
        <div class="hps-row hps-custom">
            <label for="cvv" class="creCVV2Label">{cvv} Number</label>
<input type="text" id="cvv" name="cvv" autocomplete="cc-csc" aria-label="{cvv}" class="creCVV2Field" required="required" placeholder="Enter CVV/CVC number" />
        </div>
    </div>
    <div class="hps-row hps-custom">
        <label for="postal_code" class="creZipCodeLabel">Zip Code</label>
<input type="text" id="postal_code" name="postal_code" autocomplete="postal-code" aria-label="{postalcode}" class="creZipCodeField" required="required" placeholder="Enter ZIP code" />
    </div>
    <div class="hps-submit-row">
        <button type="button" id="cancelBtn" aria-label="{cancel}" class="cancelButton">{cancel}
<button type="submit" id="submitBtn" aria-label="{submit}" class="completeButton">Submit</button>
    </div>
</div>

```
<!-- CODESCAN_FILE_END -->

---

### 42.'DIxUI/src/components/atoms/ChasePaymentModal/ChasePaymentModalBody.stories.tsx

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/ChasePaymentModalBody.stories.tsx" type=".tsx" size="1909" lines="62" chars="1909" startLine="3375" endLine="3440" -->
  'tsx
import  useEffect, useRef } from 'react';
import { ChasePaymentModalBody } from './ChasePaymentModalBody'
import { useChasePaymentModal } from './useChasePaymentModal';

export default {
    title: 'Atoms/ChasePaymentModalBody',
    component: ChasePaymentModalBody.


export const Default = (): Jsx.Element I null => {
    const props = {
        insuranceAppId: '123',
        hasPmtDetails: false,
        setHasPmtDetails:() => {},
        setPmtDetailsFormData:()=> {},
        onGoBack:() => {},
        setMaxAttemptsReached: () => {},
        productSpec: JSoN.stringify(
            sections: [
                {
                    sectionCode: 'FUNDING',
                    isused: true,
                    settings: [
                        {
                            settingCode: 'FIELD-CARD-PAYMENT-MODAL-HEADER',
                            valueType: 'code',
value: **NoTE:** app modal dimensions are different when in an iframe - please pop this story out into a separate window.',
                        },
                        {
                             settingCode: 'FIELD-CARD-PAYMENT-MODAL-FOOTER',
                            valueType: 'code',
                            value: 'Footer test',
                        },
                    ],
                },
            ],
        }],
        getChaseIframeUrl: async () => '/chase-iframe.html',
    };

    const didshowModal = useRef(false);

    const showPaymentModal = useChasePaymentModal(props);

    const showPaymentModalRef = useRef(showPaymentModal);
    showPaymentModalRef.current = showPaymentModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            showPaymentModalRef.current?.();
        }
    },[;

    return null;


Default.storyName = 'Default';
Default.args = {
    isFullscreen: true,


```
<!-- CODESCAN_FILE_END -->



### 43. ‘DIxUI/src/components/atoms/ChasePaymentModal/ChasePaymentModalBody.tsx'

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/ChasePaymentModalBody.tsx" type=".tsx" -->size="6386" lines="179" chars="6386" startLine="3446" endline="3628" -->
  'tsx
/* istanbul ignore file */

import React, { useContext, useEffect, usestate } from 'react';
import { nonHookTypedTranslation } from 'i18n';
import { DynamicNotification, ModalContext, NotificationContext, NotificationDisplay  from'commonui';
import { InsuranceAppService } from 'api/InsuranceAppService';
import { CaptchaAction, getCaptchaToken } from 'utils/recaptcha';
34551 import { ApiAppError } from 'types/customTypes'
import { isJsonstring } from 'utils/isJsonstring';
import { generatePath } from 'react-router';
import { useNavigate } from 'react-router-dom';
import +
    addwindowEventOverrides,
    createPaymentEventListener,
    getChaseIframeLoadScript,
    removewindowEventoverrides,
} from './utils';
import { SCHeader, SCSubheader, SCNotificationwrap, SCIframe } from './styles';
import { LoadingIcon } from '../LoadingIcon';
import  ChasePaymentModalBodyProps } from './types';
import { ListedRoutes } from '../../Router/ListedRoutes';

const MAX_CC_ATTEMPTS_STRING = import.meta.enV.REACT_APP_MAX_CC_ATTEMPTS;
Const maxRetryAttempts = MAX_CC_ATTEMPTS_STRING ? +MAX_CC_ATTEMPTS_STRING : 5;

const ChasePaymentModalBody = ({
    insuranceAppId,
    hasPmtDetails,
    setHasPmtDetails,
    setPmtDetailsFormData,
    onGoBack,
    setMaxAttemptsReached,
    getChaseIframeUrl = InsuranceAppService.getCreditCardImageUrl,
}: ChasePaymentModalBodyProps): JSX.Element => {
    const { addNotification, clearAllDisplayNotifications  = useContext(NotificationContext);
    const { close } = useContext(ModalContext);

    const [url, setUrl] = usestate(-');
    const [uID, setUID] = useState('');

    const [scriptLoading, setScriptLoading] = usestate(true);
    const [loadIframe, setLoadIframe] = useState(false);
    const [addEventListeners, setAddEventListeners] = usestate(false);
    const iframeLoaded: boolean = addEventListeners;

    const [invalidPmtCounter, setInvalidPmtCounter] = usestate(o);

    const navigate = useNavigate();

    const incrementAttempts = (): void => {
        setInvalidPmtCounter((prev) => prev + 1);
    };

    useEffect(() => {
        if (!scriptLoading){
            return;
        }
        // Load the external JavaScript file
        const script = document.createElement('script');
        script.src = getChaseIframeLoadScript();
        document.body.appendChild(script);
        script.onload = () => {
            setScriptLoading(false);
            setLoadIframe(true);
        };
    },[scriptLoading]);

    useEffect(() => {
        if(!loadIframe){
            return;
        }
        clearAllDisplayNotifications('GLOBAL');
        const fetchUrl = async () => {
            try {
                const captchaToken = await getCaptchaToken(CaptchaAction.Payment);
                const respUrl = await getChaseIframeUrl(insuranceAppId, captchaToken);
                setUrl(respUrl);
                setAddEventListeners(true);
            } catch (e: unknown){
                if (e instanceof Error) {
                    const appResultError: ApiAppError = isJsonstring(e.message)
                        ? JsoN.parse(e.message).payload?.appResult
                         : undefined;
                    if (appResultError?.redirect) {
                        navigate(generatePath(ListedRoutes.summary, { insuranceAppId:
                    }
                }
                setLoadIframe(false);
                close();
            }
        };

        fetchUrl();
}, [clearAllDisplayNotifications, getChaseIframeUrl, close, insuranceAppId, loadIframe,navigatel);

    useEffect(() => {
        if (!addEventListeners){
            return undefined;
        }

        addwindowEventOverrides(window);
        const customEventListener = createPaymentEventListener(
            { clearAllDisplayNotifications, addNotification },
            setUID,
            hasPmtDetails,
            setHasPmtDetails,
            onGoBack,
            close,
            incrementAttempts
        };

        window.addEventListener('message', customEventListener);

        const errorListener = (event: ErrorEvent) => {
            // eslint-disable-next-line no-console
            console.error('Uncaught Error:', event.error);
        };
        window.addEventListener('error', errorListener);

        // setIframeLoaded(true);

        // cleanup function when the component is unmounted
        return()=> {
            removewindowEventoverrides(window);
            window.removeEventListener('message', customEventListener);
            window.removeEventListener('error', errorListener);
        };
    }, [
        addEventListeners,
        addNotification,
        clearAllDisplayNotifications,
        close,
        hasPmtDetails,
        onGoBack,
        setHasPmtDetails,
    ]};

    useEffect(() => {
        if(!uID){
            return;
        }
        const fetchPaymentDetails = async () => {
const fields = await InsuranceAppService.getCreditCardProcessedPayment(insuranceAppId, uID);
            setPmtDetailsFormData(fields);
            close();
        };
fetchPaymentDetails();
    , [uID, close, setMaxAttemptsReached, insuranceAppId, setPmtDetailsFormData]);

    useEffect(() => {
        if (invalidPmtCounter < maxRetryAttempts){
            return;
        }
        setMaxAttemptsReached(true):
        close();
    }, [invalidPmtCounter, close, setMaxAttemptsReachedj);

    if (!iframeLoaded){
        return <LoadingIcon backgroundColor='contrastwhite' fixedHeight={5oo} />;
    }

    return(
        >>
            <SCNotificationwrap>
                <DynamicNotification display={NotificationDisplay.GLoBAL} limit={5} />
            </SCNotificationwrap>
            {!scriptLoading && url && (
                >>
<SCHeader>{nonHookTypedTranslation('CHASE_PAYMENT__MODAL_HEADER')}</SCHeader>
                    <SCSubheader>{nonHookTypedTranslation('CHASE_PAYMENT__MODAL_SUBHEADER')}
<scIframe id='credit-card-payment-iframe' title='Chase Credit Card iframe' src={url} />
                >[>
            }}
        >[>
    ];


export { ChasePaymentModalBody

```
<!-- CODESCAN_FILE_END -->

---

###44.'DIxuI/src/components/atoms/ChasePaymentModal/styles.ts

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/ChasePaymentModal/styles.ts" type=".ts" size="764" lines="35" chars="764" startLine="3634" endLine="3672" -->
   'ts
import { Theme } from 'commonui'
import styled from 'styled-components'

export const SCHeader = styled.h1'
    display: flex;
`;

export const scsubheader = styled.div
    ${Theme.getFontstyles('body1')};
    color: ${Theme.getColor('contrastGreyscaleo8');
    display: flex;
    margin: 12px 0px 24px 0px;
`;

export const scFooter = styled.div'
    ${Theme.getFontstyles('body1')}:
    color: ${Theme.getColor('contrastGreyscaleo8');
    display: flex;


export const scNotificationwrap = styled.div
    .notification {
        margin-top: Opx;

        & #notification-title {
            font-weight: 500;
        }
    }


export const scIframe = styled.iframe
    width: calc(100% + 24px);
    height: 520px;
`;

```
<!-- CODESCAN_FILE_END -->

---

### 45. ‘DIxUI/src/components/atoms/ChasePaymentModal/types.ts

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/ChasePaymentModal/types.ts" type=".ts" size="542" lines="17" chars="542" startLine="3678" endLine="3698" -->
   'ts
export interface ChaseTransactionErrorEvent {
    field: string;
    status_code: number;
    status_message: string;


export interface ChasePaymentModalBodyProps
    insuranceAppId: string;
    hasPmtDetails: boolean;
    setHasPmtDetails: (v: boolean) => void;
    setPmtDetailsFormData: (v: Record<string, string>) => void;
    onGoBack: () => void;
    setMaxAttemptsReached: (v: boolean) => void;
    productSpec?: string:
    getChaseIframeUrl?: (insuranceAppId: string, captchaToken?: string) => Promise<string>;


```
<!-- CODESCAN_FILE_END -->

---

### 46. ‘DIxUI/src/components/atoms/ChasePaymentModal/useChasePaymentModal.tsx'

<!-- CODESCAN_FILE_START path="DIxUI/src/components/atoms/ChasePaymentModal/useChasePaymentModal.tsx" type=".tsx" size="1215" lines="35" chars="1215" startLine="3704" endLine="3742" -->
  'tsx
import React from 'react';
import { IUseModalProps, useConfirmModal } from 'commonui';
import { useTypedTranslation } from 'i18n';
import { ChasePaymentModalBody } from './ChasePaymentModalBody';
import { ChasePaymentModalBodyProps } from './types';

export function useChasePaymentModal(props: ChasePaymentModalBodyProps) :
    const showConfirmModal = useConfirmModal();
    const { t  = useTypedTranslation();
    const { hasPmtDetails: hasPmtDetailsOnLoad, onGoBack } = props;

    return async () => {
        const modalProps: IUseModalProps = {
            body: <ChasePaymentModalBody {...props} />,
            ariaTitle: t('CHASE_PAYMENT_MODAL_HEADER'),
            title: -',
            modalwindowClassName: 'chase-payment-modal',
            onclose:()=> {
                if(!hasPmtDetailsOnLoad){
                    onGoBack();
                }
            },
            width: '512px',
        };
        try
            const modal = await showConfirmModal(modalProps):
            return modal;
        } catch (error){
            // eslint-disable-next-line no-console
            console.error(error);
        }
        return undefined;
    };


```
<!-- CODESCAN_FILE_END -->

---

### 47. ‘DIxUI/src/components/atoms/ChasePaymentModal/utils.tsx'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/ChasePaymentModal/utils.tsx" type=".tsx" size="5271" lines="137" chars="5271" startLine="3748" endLine="3888" -->
  'tsx
import React from 'react';
import  IcoN_TYPES, NotificationDisplay, NotificationType } from 'commonui'
import appConfig from 'api/appConfig'
import { ChaseTransactionErrorEvent } from './types';

Const CHASE_LOAD_SCRIPT_HOST = appConfig.REACT_APP_CHASE_SCRIPT_HOST;
const CHASE_LOAD_SCRIPT_PATH = 'includes/hpfParent.min.js';

const formatErrorMessage = (
    errorContent: ChaseTransactionErrorEvent | ChaseTransactionErrorEvent[]
): JSX.Element I string => {
    if (!errorContent) {
        return 'please update with a valid credit card.';
    }
    const errorArray = !Array.isArray(errorContent) ? [errorContent] : errorContent;
    if (errorArray.length === 0) {
        return 'please update with a valid credit card.'
    }
    return(
        <div>
            <p>Please fix the following issues:</p>
            {errorArray.map((it) =>(
                <li>{it.status_message}</li>
            }]}
        </div>
    ];


export const getChaseIframeLoadScript = (): string => {
    return‘${CHASE_LOAD_SCRIPT_HOST}/${CHASE_LOAD_SCRIPT_PATH}';


/** This function disables the default event handling functions that
    the Chase payment iframe configures. Currently, only the 'handlePaymentErrors'
    function is overridden, since it produces an alert that is unwanted. All
    other event handlers remain unaffected, and we simply attach additional handlers
    to each event type using the 'createPaymentEventListener' function.
>[
export const addwindowEventoverrides = (window: window): void => {
    const cw = window as any;
    cw.handleTransactionErrors = () => {};
    cw.handlePaymentErrors = () => {};


export const removewindowEventoverrides = (window: Window): void =>
    const cw = window as any;
    cw.handlePaymentErrors = null;
    cw.cancelPayment = null;


export interface NotificationFunctions
    clearAllDisplayNotifications: (notification: any) => void;
    addNotification: (notification: any) => void;


export const createPaymentEventListener =
    notificationFunctions: NotificationFunctions,
    setUID: (v: string) => void,
    hasPmtDetails: boolean,
    setHasPmtDetails: (v: boolean) => void,
    onGoBack: () => void,
    closeModal: () => void,
    incrementAttempts: () => void
): ((ev: MessageEvent<any>) => any) => {
    const { clearAllDisplayNotifications, addNotification } = notificationFunctions;

    return (event) => {
        const {
            data: { subject, content },
        } = event;
        const uId = content ? content.uid : undefined;
        switch(subject){
            case 'init':
                break;
            case 'startPayment':
                clearAllDisplayNotifications('GLOBAL');
                break;
            case 'cancelPayment':
                if(!hasPmtDetails){
                    onGoBack();
                }
                closeModal();
                break;
            case 'completePayment':
                setUID(uId);
                setHasPmtDetails(true);
                addNotification({
                    type: NotificationType.SUcCEsS,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Payment successfully processed',
                    dismissable: true,
                    icOn: ICON_TYPES.INFORMATION,
                }};
                break;
            case 'handleTransactionErrors':
                addNotification({
                    type: NotificationType.ERROR,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Invalid payment information.',
                    message: formatErrorMessage(content),
                    dismissable: true,
                    icOn: ICON_TYPES.ERROR,
                    errorCode: 'ERR_CC_PAYMENT_INFO',
                }};
                incrementAttempts():
                break;
            case 'handlePaymentErrors':
                addNotification({
                    type: NotificationType.ERROR,
                    display: NotificationDisplay.GLOBAL,
                    title: 'Invalid payment information.',
                    message: formatErrorMessage(content),
                    dismissable: true,
                    icOn: ICON_TYPES.ERROR,
                    errorCode: 'ERR_CC_PAYMENT_INFO',
                }};
                incrementAttempts():
                break;
            case 'whatsThis':
                addNotification({
                    type: NotificationType.INFO,
                    display: NotificationDisplay.GLOBAL,
                    title: 'CvC stands for Card Verification Code.',
                    message:
'The CvC is usually the last three digits on the signature strip on the back of the card, but it can also be a four-digit code on the front of an American Expresscard.',
                    dismissable: true,
                    icon: ICON_TYPES.INFO_BLUE,
                }};
                break;
            default:
                // eslint-disable-next-line no-console
                console.log('Unhandled event type');
                break;
        }
    };


```
<!-- CODESCAN_FILE_END -->

---

### 48。'DIxuI/src/components/atoms/CoverageAdjusterModal/__test__/CoverageAdjusterModalBody.test.tsx'

<!-- CODESCAN_FILE_START -->
  'tsx
import { afterEach, describe, expect, test, vi  from 'vitest'
import React, { useEffect, usestate } from 'react';
1 import { render, screen } from '@testing-library/react';
import '@testing-library/jest-dom';
import { axe } from 'vitest-axe';
import { useCoverageAdjusterModal } from '../useCoverageAdjusterModal';
39o2 import mockApp from './mockCoverageAdjusterApp.json';
import mockQuotes from './mockQuote.json';
import { IInsuranceApp, InsuranceAppQuoteResponse, ProductSubType } from'../../../../types/customtypes';
import { nonHookTypedTranslation } from '../../../../i18n';
import * as translations from '../../../../i18n';
import { TestProviders } from '../../../../tests/TestProviders';
import { InsuranceAppservice } from '../../../../api/InsuranceAppService';

describe('CoverageAdjusterModalBody Test Cases', () =>
    afterEach(() => {
        vi.restoreAllMocks();
    }};

    const getAppResponse = (): IInsuranceApp => {
        return JSoN.parse(JsoN.stringify(mockApp)) as IInsuranceApp;
    };

const getAppQuote = async (): Promise<InsuranceAppQuoteResponse> =>
        return JsoN.parse(JsoN.stringify(mockQuotes)) as InsuranceAppQuoteResponse;
    };

    Element.prototype.scrollTo = vi.fn();

    const CoverageAdjusterModalwrapper = ({ app }: { app: IInsuranceApp ): Jsx.Element => {
        const [loading, setLoading] = usestate(true);
        const mockSetInsuranceAppResponse = vi.fn();
        const mockIncrementRefreshCounter = vi.fn();

        const showCoverageAdjusterModal = useCoverageAdjusterModal({
            insuranceAppResponse: app,
            getAppQuote,
            setAppLoading: () => {},
            updateInsuranceAppSegment: async () => getAppResponse(),
            setInsuranceAppResponse: mockSetInsuranceAppResponse,
            setIsFormLoading: () => {},
            incrementRefreshCounter: mockIncrementRefreshCounter,
        }];
        useEffect(() => {
            if(!loading){
                return;
            }
            showCoverageAdjusterModal?.();
            setLoading(false);
        }, [loading, showCoverageAdjusterModal]);

        return <div />;
    };

    test('sIwL modal renders shortened full product name with real translations', async () => {
vi.spyon(translations, 'useTypedTranslation').mockReturnValue({ t: nonHookTypedTranslation );
        const app = getAppResponse();
        app.coreProduct.subtype = ProductSubType.SIwL;
        app.externalApp.contentAuthoring = {
            productName: 'Trustage Simplified Issue whole Life Insurance',
            productType: 'whole Life',
        };

        render(
            <TestProviders>
                <CoverageAdjusterModalwrapper app={app} />
            </TestProviders>
        };

expect(await screen.findByText('You are applying for $42,0o0.00 of whole life insurance')).toBeInTheDocument();
        expect(
screen.getByText('You can adjust your monthly payment and whole life insurance coverage below.')
        ).toBeInTheDocument();
        expect(screen.getByText('whole Life coverage')).toBeInTheDocument();
expect(app.externalApp.contentAuthoring.productName).toBe('Trustage Simplified Issue whole Life Insurance');
        expect(await axe(document.body)).toHaveNoViolations();
    }};

    test('Modal loads with the insurance app information', async () => {
        vi.spyOn(InsuranceAppService, 'getAppQuote').mockResolvedValueOnce(getAppQuote()):

        render(
            <TestProviders>
                <CoverageAdjusterModalwrapper app={getAppResponse()} />
            </TestProviders>
        };

        const headerText = await screen.findByText(
'COVERAGE_ADJUSTER_HEADER (initialCoverageAmount=$42,O00.00,productName=term life insurance)'
        };
        expect(headerText).toBeInTheDocument();

        const billingAmount = await screen.findByText('$313.26');
        expect(billingAmount).toBeInTheDocument();

        const results = await axe(document.body);
        expect(results).toHaveNoViolations():
    }};


```
<!-- CODESCAN_FILE_END -->

---

### 49. ‘DIxuI/src/components/atoms/CoverageAdjusterModal/__test__/mockCoverageAdjusterApp.json

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/CoverageAdjusterModal/__test__/mockCoverageAdjusterApp.json" type=".json" size="64439" lines="1525" chars="64415" startLine="4003" endLine="5531" -->
   'json

    "consumerId": null,
    "memberNumber": null,
    "insuranceAppVersion": 1,
    "complete": false,
    "submittedDate": null,
    "insuranceAppId": "150ca837-d9e8-408f-8850-eaaad03ee93e",
    "coreProduct": {
        "name": "Trustage Term Life Insurance",
        "version": 7.
        "category": "Trustage",
"type": "Life",
        "subtype": "Term",
        "pr0ductTemplateId": "CF998EC2-D614-4B1E-8A48-B45B4BA01DC0",
        "pr0ductId":"773294EC-3C41-439C-A026-37575C7DEE4D",
        "tenantId": "F46C1637-5161-4FBA-A799-88C348A3DD25"
    },
    "insuranceForm": {
        "formId":"3E253A5C-111C-45C1-A5CA-C905CDE09CAB",
        "formName": "24-11-13:1605 TruStage SITerm Life Insurance Form Template",
        "formVersion": 5
    },
    "recordstate": "In Progress",
    "createdDate": "2024-11-14T22:28:14.747Z",
    "lastUpdated": "2024-11-14T22:30:29.951+00:00",
    "forwardEnabled": false,
    "backEnabled": true,
    "segment": {
        "segmentCode": "SEGMENT-REVIEW-APPLICATION",
        "segmentTitle": "Review",
        "segmentSubTitle": "",
        "navigationTitle": "Review",
        "ariaLabel": "",
        "helpText": "",
        "progressItemCode": "PROGRESS-REVIEW-AND-SUBMIT",
        "isComplete": false,
        "presentationorder": 1,
        "hidden": false,
        "required": true,
        "prefilled": false,
        "prefillsource": "",
        "exposition": [
            {
                "order": 1,
"content": "You're almost finished! Please look over your information.InlnIf something's not quite right, use the edit button to change it."
            }
        ],
        "fieldGroups":[
            {
                "groupCode": "GROUP-REVIEW-APPLICATION",
                "groupTitle": "Application Details",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 1,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[
                    {
                        "order": 1,
"content": "We want to help you avoid coverage denials or delays. Please understand that all questions must be answered honestly, accurately and completely. Thisapplication is for your use only, do not use it to take out a policy on someone else."
                    }
                ],
                "dataFields":[]
            },
            {
                "grOupCode": "GROUP-REVIEW-APPLICATION-PRODUCT",
                "groupTitle": "Selected Coverage",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 2,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[].
                "dataFields":[
                    {
                         "fieldCode": "FIELD-INSURANCE-COVERAGE",
                         "fieldLabel": "Coverage Amount",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 2,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "dollar-amount",
                         "maxLength": 50,
                         "default": "",
                         "value": 42000
                    },
                    {
                         "fieldCode": "FIELD-INSURANCE-PRODUCT-TYPE",
                         "fieldlabel": "Coverage Type",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 3,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "Term Life",
                         "presentationRules": [
                             {
                                 "field": "FIELD-INSURANCE-PRODUCT-TYPE",
                                 "value": "ANY_VALUE",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY",
                         "fieldLabel":"Cost (Quarterly)",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 4,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "value": "$148.62",
                         "presentationRules":[
                             {
                                 "field": "FIELD-INSURANCE-PREMIUM-AMOUNT-FREQUENCY",
                                 "value": "ANY_VALUE",
                                 "hidden": false
                             }
                         ]
                    }
                ]
            },
            {
                "groupCode": "GROUP-REVIEW-BENEFICIARIES-INFO",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 3,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[],
                "presentationRules": [],
                "dataFields":[
                    {
                         "fieldCode":"FIELD-EDIT-BENEFICIARIES-INFO",
                         "fieldLabel":"## Beneficiaries",
                         "arialabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 1,
                         "hidden": false,
                         "usage": "progress",
                         "disabled": false,
                         "required": false,
                         "fieldType": "edit-link",
                         "maxLength": 50,
                         "Value": "SEGMENT-BENEFICIARIES-INFO",
                         "presentationRules": [],
                         "sectionNumber": 1,
                         "segmentNumber": 1
                    },
                    {
                         "fieldCode": "FIELD-BENEFICIARY-FULL-NAME-O",
                         "fieldLabel": "Name",
                         "ariaLabel":"",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 2,
                         "usage": "display",
                         "hidden": false,
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 150,
                         "value": "Sally Sue",
                         "presentationRules":[]
                    },
                    {
                         "fieldCode":"FIELD-BENEFICIARY-RELATIONSHIP-O",
                         "fieldLabel": "Relationship to you",
                         "ariaLabel":"",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 3,
                         "usage":"display",
                         "hidden": false,
                         "disabled": false,
                         "required": false,
                         "fieldType":"text",
                         "maxLength": 50,
                         "value": "Child",
                         "presentationRules":[]
                    }
                ]
            },
            {
                "grOupCode":"GROUP-REVIEW-APPLICATION-HEALTH",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 4,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[].
                "dataFields":[
                    {
                         "fieldCode": "FIELD-EDIT-HEALTH-QUESTIONS",
                         "fieldLabel": "## Health Questions",
                         "ariaLabel": "",
                         "helpText": "",
                        "placeholder": "",
                        "presentationorder": 14,
                        "hidden": false,
                        "usage": "progress",
                        "disabled": false,
                        "required": false,
                        "fieldType": "edit-link",
                        "maxLength": 50,
                        "Value" : "SEGMENT-HEALTH-QUESTIONS"
                    },
                    {
                        "fieldCode": "FIELD-HEALTH-QUESTION-Retirement",
"fieldLabel": "Are you unable to work or perform normal activities due to a chronic illness or permanent injury?",
                        "ariaLabel": "",
                        "helpText": "",
                        "placeholder": "",
                        "presentationorder": 15,
                        "usage": "display",
"hidden": false,
                        "disabled": false,
                        "required": false,
                        "fieldType": "single-select",
                        "default": "",
                        "value": "false",
                        "options":[
                            {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                            },
                            {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                            }
                        ],
                         "presentationRules": []
                    },
                    {
                        "fieldCode": "FIELD-HEALTH-QUESTION-Medical",
"fieldLabel": "Have you, within the past 5 years, been treated for or diagnosed by a medical professional with the following: (check all that apply)",
                        "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 16,
                         "usage": "display",
                         "hidden": false,
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "default": "",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             }
                         ],
                         "presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_HIVAIDS",
                         "fieldLabel": " · HIV, AIDS, or AIDS-Related Complex",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 17,
                         "hidden": false,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules":[]
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_Cancer",
                         "fieldlabel": " : Cancer (except basal cell)",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 18,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules":[]
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_Stroke",
                         "fieldlabel": " · Stroke",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 19,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         'presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_Diabetes",
                         "fieldLabel": " · Diabetes requiring Insulin",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
"presentationorder": 20,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"

                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules":[]
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_HeartDisease",
"fieldLabel": " · Heart Disease/ Condition (except high blood pressure)",
                        "ariaLabel": "",
                        "helpText": "",
                        "placeholder": "",
                        "presentationorder": 21,
                        "hidden": false,
                        "usage": "display",
                        "disabled": false,
                        "required": false,
                        "fieldType": "single-select",
                        "value": "false",
                        "options":[
                            {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                            },
                            {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
"label": "No"
                                 "value": ""
                             }
                         ],
                         'presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_MentalDisorder",
                         "fieldLabel": "  Mental Disorder",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 22,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules":[]
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_AlcoholDrug",
                         "fieldLabel": " · Alcohol or Drug Abuse",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 23,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
"value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         'presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_ChronicLiver",
                         "fieldLabel": " · Chronic Liver Disease",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 24,
                         "hidden": false,
"usage": "display"
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules": []
                    },
                    {
                         "fieldCode":"FIELD-HEALTH-QUESTION-MedicalChk_ChronicDisorder",
                         "fieldLabel": " · Chronic Disorder of the Brain or Spinal Nerve",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 25,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_ChronicDepression",
                         "fieldLabel": " · Chronic Depression",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 26,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[

                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         'presentationRules": []
                    },
                    {
                         "fieldCode": "FIELD-HEALTH-QUESTION-MedicalChk_ChronicKidney",
                         "fieldLabel": " · Chronic Kidney Disease",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 27,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         "presentationRules":[]
                    },
                    {
                         "fieldCode":"FIELD-HEALTH-QUESTION-MedicalChk_ChronicLung",
                         "fieldLabel": " · Chronic Lung Condition ",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 28,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "value": "false",
                         "options":[
                             {
                                 "hidden": false,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": "false"
                             },
                             {
                                 "hidden": false,
                                 "label": "No",
                                 "value": ""
                             }
                         ],
                         'presentationRules": []
                    }
                ]
            },
            {
                "groupCode": "GROUP-REVIEW-APPLICATION-PERSONAL",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 5,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[],.
                "dataFields":[
                    {
                         "fieldCode": "FIELD-EDIT-PERSONAL-INFO",
                         "fieldLabel": "## Personal Info",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 29,
                         "hidden": false,
                         "usage": "progress",
                         "disabled": false,
                         "required": false,
                         "fieldType": "edit-link",
"maxLength": 50
                         "Value": "SEGMENT-PERSONAL-INFO",
                         "sectionNumber": 1,
                         "segmentNumber": 3
                    },
                    {
                         "fieldCode": "FIELD-FULL-NAME",
                         "fieldLabel": "Name",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 50,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 100,
                         "default": "",
                         "value": "John Smith"
                    },
                    {
                         "fieldCode": "FIELD-DATE-OF-BIRTH",
                         "fieldLabel": "Date of birth",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 31,
                         "hidden": false,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "dob",
                         "maxLength": 50,
                         "default": "",
                         "value": "1971-07-03"
                    },
                    {
                         "fieldCode": "FIELD-SSN",
                         "fieldLabel": "SSN",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 32,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "SSN",
                         "maxLength": 50,
                         "default": "",
                         "value":"563563653"
                    },
                    {
                         "fieldCode": "FIELD-GENDER",
                         "fieldLabel": "Gender",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 33,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "maxLength": 50,
                         "default": "",
                         "value": "M",
                         "options":[
                             {
                                 "order": 1,
                                 "label":"Female",
                                 "value": "F"
                             },
                             {
                                 "order": 2,
                                 "label": "Male",
                                 "value": "M"
                             }
                         ]
                    },
                    {
                         "fieldCode":"FIELD-CITIZENSHIP",
                         "fieldLabel": "Citizen or permanent resident of the UsA",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 35,
                         "hidden": false,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "maxLength": 50,
                         "default": "",
                         "value": "",
                         "options":[
                             {
                                 "order": 1,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "order": 2,
                                 "label": "No",
                                 "value": "false"
                             }
                         ]
                    },
                    {
"fieldCode": "FIELD-MAIL-ADDR-LINE1"
                         "fieldlabel": "street Address",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 36,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 200,
                         "default": "",
                         "value": "111 Some Street"
                    },
                    {
                         "fieldCode": "FIELD-MAIL-ADDR-LINE2",
                         "fieldlabel": "Street Address 2",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 36,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 200,
                         "default": "",
                         "value": "",
                         "presentationRules": [
                             {
                                 "field": "FIELD-MAIL-ADDR-LINE2",
                                 "value": "ANY_VALUE",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-MAIL-ADDR-CITY",
                         "fieldlabel": "City",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 36,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
"maxLength": 200,
                         "default": "",
                         "value": "Chicago"
                    },
                    {
                         "fieldCode":"FIELD-MAIL-ADDR-STATE",
                         "fieldlabel": "State",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 36,
                         "hidden": false,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 200,
                         "default": "",
                         "value": "Il"
                    },
                    {
                         "fieldCode": "FIELD-MAIL-ADDR-ZIP-CODE",
                         "fieldLabel": "ZIP Code",
                         "ariaLabel":"",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 36,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 200,
                         "default": "",
                         "value":"60606"
                    },
                    {
                         "fieldCode":"FIELD-EMAIL-ADDRESS",
                         "fieldLabel":"Email",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 37,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "email-address",
                         "maxLength": 200,
                         "default": "",
                         "value":"a9998885555@gmail.com"
                    },
                    {
                         "fieldCode": "FIELD-HOME-PHONE",
                         "fieldLabel":"Phone",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 38,
                         "hidden": false,
"usage":"display"
                         "disabled": false,
                         "required": false,
                         "fieldType": "phone-number",
                         "maxLength": 50,
                         "default": "",
                         "value": "(999) 888-5550"
                    },
                    {
                         "fieldCode": "FIELD-EXISTING-COVERAGE-CHECK",
                         "fieldLabel": "Current Coverage",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 39,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "maxLength": 50,
                         "default": "",
                         "value": "false",
                         "options":[
                             {
                                 "order": 1,
                                 "label": "Yes",
                                 "value": "true"
                             },
                             {
                                 "order": 2,
                                 "label": "None",
                                 "value": "false"
                             }
                         ]
                    }
                ]
            },
            {
                "groupCode": "GROUP-REVIEW-EXISTING-COVERAGE",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "repeatable",
                "jsOnValueField": "GROUP-ADD-EXISTING-COVERAGE-HIDDEN-FIELD",
                "arialabel":"",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 6,
                "hidden": true,
                "disabled": false,
                "required": false,
                "exposition": [],
                "presentationRules":[
                    {
                         "field": "FIELD-EXISTING-COVERAGE-CHECK",
                         "value": "true",
                         "hidden": false
                    }
                ],
                "dataFields":[
                    {
                         "fieldCode": "FIELD-EDIT-EXISTING-COVERAGE",
                         "fieldLabel": "## Existing Coverage",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 1,
                         "hidden": false,
                         "usage": "progress",
                         "disabled": false,
                         "required": false,
                         "fieldType": "edit-link",
                         "maxLength": 50,
                         "Value": "SEGMENT-PERSONAL-INFO",
                         "presentationRules": [].
                         "sectionNumber": 1,
                         "segmentNumber": 3
                    }
                ]
            },
            {
                "grOupCode": "GROUP-REVIEW-APPLICATION-PAYMENT",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "terms-summary",
                "arialabel": "",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 7,
                "hidden": false,
                "disabled": false,
                "required": false,
                "exposition":[].
                "dataFields":[
                    {
                         "fieldCode":"FIELD-EDIT-PAYMENT-INFO",
                         "fieldLabel": "## Payment Information",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 44,
                         "hidden": false,
                         "usage": "progress",
                         "disabled": false,
                         "required": false,
                         "fieldType": "edit-link",
                         "maxLength": 50,
                         "Value": "SEGMENT-PAYMENT-METHOD",
                         "sectionNumber": 2,
                         "segmentNumber": 1
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-SOURCE",
                         "fieldLabel": "Payment Source",
                         "ariaLabel":"",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 45,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"single-select",
                         "maxLength": 2,
                         "Value": "CREDIT-CARD",
                         "options":[
                             {
                                 "order": 1,
                                 "label": "Checking Account",
                                 "value": "CHECKING",
                                 "hidden": false
                             },
                             {
                                 "order": 2,
                                 "label": "Savings Account",
                                 "value": "SAVINGS",
                                 "hidden": false
                             },
                             {
                                 "order": 3,
                                 "label": "Credit Card",
                                 "value": "CREDIT-CARD",
                                 "hidden": false,
                                 "disabled": true
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-BILLING-METHOD",
                         "fieldLabel": "Billing Method",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 46,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "CreditCard"
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-FINANCIAL-INSTITUTION",
                         "fieldLabel": "Financial Institution",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 47,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "",
                         "presentationRules":[
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "ACH",
                                 "hidden": false
                             },
                             {
                                 "field": "FIELD-PAYMENT-FINANCIAL-INSTITUTION",
                                 "value": "",
                                 "hidden": true
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-ROUTING-NUMBER",
                         "fieldLabel": "Routing Number",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 48,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "integer",
                         "maxLength": 9,
                         "default": "",
                         "value": "",
                         "presentationRules":[
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "ACH",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-ACCOUNT-NUMBER-MASKED",
                         "fieldLabel": "Account Number",
                         "arialabel":"",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 49,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"text",
                         "maxLength": 20,
                         "default": "",
                         "value": "",
                         "presentationRules":[
                             {
                                 "field":"FIELD-BILLING-METHOD",
                                 "value": "ACH",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-CC-NAME-ON-CARD",
                         "fieldLabel": "Cardholder Name",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 50,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "Sam Samson",
                         "presentationRules":[
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "CreditCard",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-CC-MASKED-NUMBER",
                         "fieldLabel": "Credit Card",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder":"",
                         "presentationorder": 51,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value":"xxxxxxxxxxxx6557",
                         "presentationRules":[
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "CreditCard",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-CC-CARD-TYPE",
                         "fieldLabel": "Card Type",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 52,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"text",
                         "maxLength": 50,
                         "default": "",
                         "value": "Discover",
                         "presentationRules":[
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "CreditCard",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-CC-EXPIRATION-DATE",
                         "fieldLabel": "Card Expiration",
                         "ariaLabel":"",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 53,
                         "hidden": true,
                         "usage":"display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value":"11/2025",
                         "presentationRules": [
                             {
                                 "field": "FIELD-BILLING-METHOD",
                                 "value": "CreditCard",
                                 "hidden": false
                             }
                         ]
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-AMOUNT-FREQUENCY",
                         "fieldLabel": "Payment Amount and Frequency",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 54,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "$148.62 Quarterly"
                    },
                    {
                         "fieldCode": "FIELD-PAYMENT-DATE-RECEIPT",
                         "fieldLabel": "Payment Date",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 55,
                         "hidden": false,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType": "text",
                         "maxLength": 50,
                         "default": "",
                         "value": "11/18/2024"
                    },
                    {
                         "fieldCode": "FIELD-CURR-ADDR-STATE",
                         "fieldlabel": "",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 56,
                         "hidden": true,
                         "usage": "display",
                         "disabled": false,
                         "required": false,
                         "fieldType":"single-select",
                         "maxLength": 2,
                         "value": "Il"
                    }
                ]
            },
            {
                "groupCode": "GROUP-SUBMIT-REVIEW-APPLICATION",
                "groupTitle": "",
                "groupSubTitle": "",
                "groupType": "progress",
                "arialabel":"",
                "helpText": "",
                "isComplete": false,
                "presentationorder": 8,
                "hidden": false,
                "disabled": false,
                "required": false,
                "dataFields":[
                    {
                         "fieldCode":"FIELD-SUBMIT-REVIEW-APPLICATION",
                         "fieldlabel": "",
                         "ariaLabel": "",
                         "helpText": "",
                         "placeholder": "",
                         "presentationorder": 1,
                         "hidden": false,
                         "usage": "progress",
                         "disabled": false,
                         "required": false,
                         "fieldType": "single-select",
                         "maxLength": 30,
                         "default":"save",
                         "value": "save",
                         "options":[
                             {
                                 "order": 1,
                                 "label": "BACK",
                                 "value": "back",
                                 "hidden": false,
                                 "disabled": false
                             },
                             {
                                 "order": 2,
                                 "label": "CONTINUE",
                                 "value": "save",
                                 "hidden": false,
                                 "disabled": false
                             }
                         ],
                         "exposition": []
                    }
                ]
            }
        ],
        "fieldGroupCount": 8,
        "sectionNumber": 3,
        "segmentNumber": 1,
        "visited": true
    },
    "progress": {
        "sectionsCount": 3,
        "sectionsComplete": 2,
        "sectionsRequired": 3,
        "segmentsCount": 11,
        "segmentsComplete": 6,
        "segmentsRequired": 2,
        "currentSection": 3,
"currentSegment": 1,
        "currentSegmentCode": "SEGMENT-REVIEW-APPLICATION",
        "currentProgItemCode": "PROGRESS-REVIEW-AND-SUBMIT",
        "progressItemList":[
            {
                "progressItemTitle": "Personal Information",
                "arialabel": "",
                "progressItemCode": "PROGRESS-PERSONAL-INFO",
                "isComplete": true,
                "active": false,
                "display": true,
                "progressSegmentCount": 4,
                "progressSegmentsComplete": 4,
                "sectionNumber": 1,
                "startTimestamp": "2024-11-14T22:28:14.523+00:00",
                "segmentNumber": 1,
                "segments":[
                    {
                         "segmentNumber": 1,
                         "navigationTitle": "Name Beneficiaries",
                         "isComplete": true,
                         "active": false
                    },
                    {
                         "segmentNumber": 2,
                         "navigationTitle": "Health Questions",
                         "isComplete": true,
                         "active": false
                    },
                    {
                         "segmentNumber": 3,
                         "navigationTitle": "Personal Information",
                         "isComplete": true,
                         "active": false
                    },
                    {
                         "segmentNumber": 4,
                         "navigationTitle":"Additional Information",
                         "isComplete": true,
                         "active": false

                ],
                 "completeTimestamp": "2024-11-14T22:29:04.955+00:00"
            },
            {
                "progressItemTitle":"Payment",
                "arialabel": "",
                "progressItemCode": "PROGRESS-PAYMENT-INFO",
                "isComplete": true,
                "active": false,
                "display": true,
                "progressSegmentCount": 3,
                "progressSegmentsComplete": 2,
                "sectionNumber": 2,
                "segments":[
                    {
                         "segmentNumber": 1,
                         "navigationTitle": "Payment Method",
                         "isComplete": true,
                         "active": false
                    },
                    {
                         "segmentNumber": 3,
                         "navigationTitle": "Payment Details",
                         "isComplete": true,
                         "active": false
                    }
                ],
                "segmentNumber": 1,
                "startTimestamp": "2024-11-14T22:29:04.955+00:00",
                "completeTimestamp": "2024-11-14T22:29:36.380+00:00"
            },
            {
                "progressItemTitle": "Review & Submit",
                "arialabel": "",
                "progressItemCode": "PROGRESS-REVIEW-AND-SUBMIT",
                "isComplete": false,
                "active": true,
                "display": true,
                "progressSegmentCount": 3,
                "progressSegmentsComplete": 0,
                "sectionNumber": 3,
                "segments":[
                    {
                         "segmentNumber": 1,
                         "navigationTitle": "Review",
                         "isComplete": false,
                         "active": true
                    },
                    {
                         "segmentNumber": 2,
                         "navigationTitle": "Applicant Certification",
                         "isComplete": false,
                         "active": false
                    },
                    {
                         "segmentNumber": 3,
                         "navigationTitle": "Agree and Sign",
                         "isComplete": false,
                         "active": false
                    }
                ],
                "segmentNumber": 1,.
                "startTimestamp": "2024-11-14T22:29:36.381+00:00"
            }
        ]
    },
    "externalApp": {
        "appId":"dde6ce61-bb83-4fc6-b451-bb0b295fbc41",
        "appstatus": "Approved",
"appSubstatus": "Approved",
        "underwritingstatus": "Approved",
        "underwritingclass":"Standard",
        "billingstatus": "Incomplete",
        "insuredstatus": "Approved",
        "coverageAmount": 42000,
        "coverageMaximumAmount": 58000,
        "billingAmount":"$313.26",
        "billingFreq":"Quarterly",
        "insuredFirstName": "John",
        "insuredLastName": "Smith",
        "insuredFullName": "John Smith",
        "productCode": "2016 SITERM80",
        "productType": "Term Life",
        "urlsuccessRedirect": "https://trustage.com",
        "urlDeclineRedirect":"https://trustage.com/cancel-application",
        "urlstartover": "https://trustage.com",
        "urlsource": "https://trustage.com",
        "urlPrescriptionDecline": "https://trustage.com/cancel-application",
        "beneficiaries":[
            {
                "name": {
                    "firstName": "Sally",
                    "lastName": "Sue"
                },
                "relationship": "CHILD"
            }
        ]
    },
     "googleAnalyticsData": {
        "id":"dde6ce61-bb83-4fc6-b451-bb0b295fbc41",
        "eAppId":"150ca837-d9e8-408f-8850-eaaad03ee93e",
        "correlationId":"4b6478ee-6784-4544-85bd-1458e2bbbed3",
        "insuredstatus": "Approved",
        "productCode": "2016 SITERM80",
        "coverageAmount": "42000",
        "premiumAmount": "313.26",
        "paymentFreq": "Quarterly",
        "paymentMethod": "CREDIT-CARD",
        "gender": "M",
        "state": "IL",
        "issueAge": "53"
    },
    "sessionId": "e9a21e53-e3e0-45bb-85ac-6954c8a9e7a3",
    "lastFourSSN": "3653"

```
<!-- CODESCAN_FILE_END -->



### 50. ‘DIxuI/src/components/atoms/CoverageAdjusterModal/__test__/mockQuote.json'

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/CoverageAdjusterModal/__test__/mockQuote.json" type=".json" size="57476" lines="3157" chars="57476" startLine="5537" endLine="8697" -->
‘json

    "appId":"fd5fcf69-1bb6-4e08-8a35-dc100114fe6f",
    "maximumApplicationCoverage": 100000,
    "quote": {
        "productCode": "2016 SITERM80",
        "displayName": "SIT",
        "productType": "Term",
        "productCategory": "Simplified Issue Term",
        "lineofBusiness": "Life",
        "productDescription": "sI Term to Age 8o",
        "isApplyonline": true,
        "errors": [].
        "billingMethods": ["ACH/PAc", "Credit Card","Direct Bill"],
        "billingFrequencies":["Annual","Monthly","Quarterly","Semiannual"],
            "coverageoptions":[
                {
                    "billingMethod":"ACH",
                    "billingFrequency":"Monthly",
                    "underwritingClassCode": "N",
                    "underwritingDescription": "Standard",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 15.71
                        },
                        {
                             "coverage": 6000,
                             "premium": 18.23
                        },
                        {
                             "coverage": 7000,
                             "premium": 20.74
                        },
                        {
                             "coverage": 8000,
                             "premium": 23.26
                        },

                             "coverage": 9000,
                             "premium": 25.77
                        },
                        {
                             "coverage": 10000,
                             "premium": 28.29
                        },
                        {
                             "coverage": 11000.
                             "premium": 30.81
                        },
                        {
                             "coverage": 12000,
                             "premium": 33.32
                        },
                        {
                             "coverage": 13000,
                             "premium": 35.84
                        },
                        {
                             "coverage": 14000,
                             "premium": 38.35
                        },
                        {
                             "coverage": 15000,
                             "premium": 40.87
                        },
                        {
                             "coverage": 16000,
                             "premium": 43.39
                        },
                        {
                             "coverage": 17000.
                             "premium": 45.9
                        },
                        {
                             "coverage": 18000,
"premium": 48.42
                        },
                        {
                             "coverage": 19000,
                             "premium": 50.93
                        },
                        {
                             "coverage": 20000,
                             "premium": 53.45
                        },
                        {
                             "coverage": 21000,
                             "premium": 55.97
                        },
                        {
                             "coverage": 22000,
                             "premium": 58.48
                        },
                        {
                             "coverage": 23000,
                             "premium": 61
                        },
                        {
                             "coverage": 24000,
                             "premium": 63.51
                        },
                        {
                             "coverage": 25000,
                             "premium": 63.42
                        },
                        {
                             "coverage": 26000,
                             "premium": 65.83
                        },
                        {
                             "coverage": 27000,
                             "premium": 68.24
                        },
                        {
                             "coverage": 28000,
                             "premium": 70.66
                        },
                        {
                             "coverage": 29000,
                             "premium": 73.07
                        },
                        {
                             "coverage": 30000,
                             "premium": 75.48
                        },
                        {
                             "coverage": 31000,
                             "premium": 77.89
                        },
                        {
                             "coverage": 32000,
                             "premium": 80.3
                        },
                        {
                             "coverage": 33000,
                             "premium": 82.71
                        },
                        {
                             "coverage": 34000,
                             "premium": 85.13
                        },
                        {
                             "coverage": 35000,
                             "premium": 87.54
                        },
                        {
                             "coverage": 36000,
                             "premium": 89.95
                        },
                        {
                             "coverage": 37000,
                             "premium": 92.36
                        },
                        {
                             "coverage": 38000,
                             "premium": 94.77
                        },
                        {
                             "coverage": 39000,
                             "premium": 97.18
                        },
                        {
                             "coverage": 40000,
                             "premium": 99.6
                        },
                        {
                             "coverage": 41000,
                             "premium": 102.01
                        },
                        {
                             "coverage": 42000,
                             "premium": 104.42
                        },
                        {
                             "coverage": 43000,
"premium": 106.83
                        },
                        {
                             "coverage": 44000,
                             "premium": 109.24
                        },
                        {
                             "coverage": 45000,
                             "premium": 111.65
                        },
                        {
                             "coverage": 46000,
                             "premium": 114.07
                        },
                        {
                             "coverage": 47000,
                             "premium": 116.48
                        },
                        {
                             "coverage": 48000,
                             "premium": 118.89
                        },
                        {
                             "coverage": 49000,
                             "premium": 121.3
                        },
                        {
                             "coverage": 50000,
                             "premium": 119.01
                        },
                        {
                             "coverage": 51000,
                             "premium": 121.33
                        },
                        {
                             "coverage": 52000,
                             "premium": 123.65
                        },
                        {
                             "coverage": 53000,
                             "premium": 125.97
                        },
                        {
                             "coverage": 54000,
                             "premium": 128.28
                        },
                        {
                             "coverage": 55000,
                             "premium": 130.6
                        },
                        {
                             "coverage": 56000,
                             "premium": 132.92
                        },
                        {
                             "coverage": 57000,
                             "premium": 135.24
                        },
                        {
                             "coverage": 58000,
                             "premium": 137.56
                        },
                        {
                             "coverage": 59000,
                             "premium": 139.87
                        },
                        {
                             "coverage": 60000,
                             "premium": 142.19
                        },
                        {
                             "coverage": 61000.
                             "premium": 144.51
                        },
                        {
                             "coverage": 62000,
                             "premium": 146.83
                        },
                        {
                             "coverage": 63000,
                             "premium": 149.14
                        },
                        {
                             "coverage": 64000,
                             "premium": 151.46
                        },
                        {
                             "coverage": 65000,
                             "premium": 153.78
                        },
                        {
                             "coverage": 66000,
                             "premium": 156.1
                        },
                        {
                             "coverage": 67000,
                             "premium": 158.41
                        },
                        {
                             "coverage": 68000,
                             "premium": 160.73
                        },
                        {
                             "coverage": 69000,
                             "premium": 163.05
                        },
                        {
                             "coverage": 70000,
                             "premium": 165.37
                        },
                        {
                             "coverage": 71000,
                             "premium": 167.69
                        },
                        {
                             "coverage": 72000,
                             "premium": 170
                        },
                        {
                             "coverage": 73000,
"premium": 172.32
                        },
                        {
                             "coverage": 74000,
                             "premium": 174.64
                        },
                        {
                             "coverage": 75000,
                             "premium": 176.96
                        },
                        {
                             "coverage": 76000,
                             "premium": 179.27
                        },
                        {
                             "coverage": 77000,
                             "premium": 181.59
                        },
                        {
                             "coverage": 78000,
                             "premium": 183.91
                        },
                        {
                             "coverage": 79000,
                             "premium": 186.23
                        },
                        {
                             "coverage": 80000,
                             "premium": 188.54
                        },
                        {
                             "coverage": 81000,
                             "premium": 190.86
                        },
                        {
                             "coverage": 82000,
                             "premium": 193.18
                        },
                        {
                             "coverage": 83000,
                             "premium": 195.5
                        },
                        {
                             "coverage": 84000,
                             "premium": 197.82
                        },
                        {
                             "coverage": 85000,
                             "premium": 200.13
                        },
                        {
                             "coverage": 86000,
                             "premium": 202.45
                        },
                        {
                             "coverage": 87000,
                             "premium": 204.77
                        },
                        {
                             "coverage": 88000,
                             "premium": 207.09
                        },
                        {
                             "coverage": 89000,
                             "premium": 209.4
                        },
                        {
                             "coverage": 90000,
                             "premium": 211.72
                        },
                        {
                             "coverage": 91000,
                             "premium": 214.04
                        },
                        {
                             "coverage": 92000,
                             "premium": 216.36
                        },
                        {
                             "coverage": 93000,
                             "premium": 218.67
                        },
                        {
                             "coverage": 94000,
                             "premium": 220.99
                        },
                        {
                             "coverage": 95000,
                             "premium": 223.31
                        },
                        {
                             "coverage": 96000,
                             "premium": 225.63
                        },
                        {
                             "coverage": 97000,
                             "premium": 227.94
                        },
                        {
                             "coverage": 98000,
                             "premium": 230.26
                        },
                        {
                             "coverage": 99000,
                             "premium": 232.58
                        },
                        {
                             "coverage": 100000,
                             "premium": 234.9
                        }
                    ]
                },
                {
                    "billingMethod":"ACH",
                    "billingFrequency": "Quarterly",
                    "underwritingClassCode": "N",
                    "underwritingDescription": "Standard",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 47.13
                        },
                        {
                             "coverage": 6000,
                             "premium": 54.68
                        },
                        {
                             "coverage": 7000,
                             "premium": 62.23
                        },
                        {
                             "coverage": 8000,
                             "premium": 69.77
                        },
                        {
                             "coverage": 9000,
                             "premium": 77.32
                        },
                        {
                             "coverage": 10000,
                             "premium": 84.87
                        },
                        {
                             "coverage": 11000,
                             "premium": 92.42
                        },
                        {
                             "coverage": 12000,
                             "premium": 99.97
                        },
                        {
                             "coverage": 13000,
                             "premium": 107.52
                        },
                        {
                             "coverage": 14000,
                             "premium": 115.06
                        },
                        {
                             "coverage": 15000,
                             "premium": 122.61
                        },
                        {
                             "coverage": 16000.
                             "premium": 130.16
                        },
                        {
                             "coverage": 17000,
                             "premium": 137.71
                        },
                        {
                             "coverage": 18000,
                             "premium": 145.26
                        },
                        {
                             "coverage": 19000,
                             "premium": 152.8
                        },
                        {
                             "coverage": 20000,
                             "premium": 160.35
                        },
                        {
                             "coverage": 21000,
                             "premium": 167.9
                        },
                        {
                             "coverage": 22000,
                             "premium": 175.45
                        },
                        {
                             "coverage": 23000,
                             "premium": 183
                        },
                        {
                             "coverage": 24000,
                             "premium": 190.54
                        },
                        {
                             "coverage": 25000,
                             "premium": 190.26
                        },
                        {
                             "coverage": 26000,
                             "premium": 197.5
                        },
                        {
                             "coverage": 27000,
                             "premium": 204.73
                        },
                        {
                             "coverage": 28000,
                             "premium": 211.97
                        },
                        {
                             "coverage": 29000.
                             "premium": 219.2
                        },
                        {
                             "coverage": 30000,
"premium": 226.44
                        },
                        {
                             "coverage": 31000,
                             "premium": 233.67
                        },
                        {
                             "coverage": 32000,
                             "premium": 240.91
                        },
                        {
                             "coverage": 33000,
                             "premium": 248.14
                        },
                        {
                             "coverage": 34000,
                             "premium": 255.38
                        },
                        {
                             "coverage": 35000,
                             "premium": 262.61
                        },

                             "coverage": 36000,
                             "premium": 269.85
                        },
                        {
                             "coverage": 37000,
                             "premium": 277.08
                        },
                        {
                             "coverage": 38000,
                             "premium": 284.32
                        },
                        {
                             "coverage": 39000,
                             "premium": 291.55
                        },
                        {
                             "coverage": 40000.
                             "premium": 298.79
                        },
                        {
                             "coverage": 41000,
                             "premium": 306.02
                        },
                        {
                             "coverage": 42000,
                             "premium": 313.26
                        },
                        {
                             "coverage": 43000,
                             "premium": 320.49
                        },
                        {
                             "coverage": 44000,
                             "premium": 327.73
                        },
                        {
                             "coverage": 45000,
                             "premium": 334.96
                        },
                        {
                             "coverage": 46000,
                             "premium": 342.2
                        },
                        {
                             "coverage": 47000,
                             "premium": 349.43
                        },
                        {
                             "coverage": 48000,
                             "premium": 356.67
                        },
                        {
                             "coverage": 49000,
                             "premium": 363.9
                        },
                        {
                             "coverage": 50000,
                             "premium": 357.04
                        },
                        {
                             "coverage": 51000.
                             "premium": 364
                        },
                        {
                             "coverage": 52000,
                             "premium": 370.95
                        },
                        {
                             "coverage": 53000,
                             "premium": 377.9
                        },
                        {
                             "coverage": 54000,
                             "premium": 384.85
                        },
                        {
                             "coverage": 55000,
                             "premium": 391.81
                        },
                        {
                             "coverage": 56000,
                             "premium": 398.76
                        },
                        {
                             "coverage": 57000,
                             "premium": 405.71
                        },

                             "coverage": 58000,
                             "premium": 412.67
                        },
                        {
                             "coverage": 59000,
                             "premium": 419.62
                        },
                        {
                             "coverage": 60000,
                             "premium": 426.57
                        },
                        {
                             "coverage": 61000,
                             "premium": 433.53
                        },
                        {
                             "coverage": 62000,
                             "premium": 440.48
                        },
                        {
                             "coverage": 63000,
                             "premium": 447.43
                        },
                        {
                             "coverage": 64000,
                             "premium": 454.38
                        },
                        {
                             "coverage": 65000,
                             "premium": 461.34
                        },
                        {
                             "coverage": 66000,
                             "premium": 468.29
                        },
                        {
                             "coverage": 67000,
                             "premium": 475.24
                        },
                        {
                             "coverage": 68000,
                             "premium": 482.2
                        },
                        {
                             "coverage": 69000,
                             "premium": 489.15
                        },
                        {
                             "coverage": 70000,
"premium": 496.1
                        },
                        {
                             "coverage": 71000,
                             "premium": 503.06
                        },
                        {
                             "coverage": 72000,
                             "premium": 510.01
                        },
                        {
                             "coverage": 73000,
                             "premium": 516.96
                        },
                        {
                             "coverage": 74000,
                             "premium": 523.91
                        },
                        {
                             "coverage": 75000,
                             "premium": 530.87
                        },
                        {
                             "coverage": 76000,
                             "premium": 537.82
                        },
                        {
                             "coverage": 77000,
                             "premium": 544.77
                        },
                        {
                             "coverage": 78000,
                             "premium": 551.73
                        },
                        {
                             "coverage": 79000,
                             "premium": 558.68
                        },
                        {
                             "coverage": 80000,
                             "premium": 565.63
                        },
                        {
                             "coverage": 81000,
                             "premium": 572.59
                        },
                        {
                             "coverage": 82000,
                             "premium": 579.54
                        },
                        {
                             "coverage": 83000,
                             "premium": 586.49
                        },
                        {
                             "coverage": 84000,
                             "premium": 593.45
                        },
                        {
                             "coverage": 85000,
"premium": 600.4
                        },
                        {
                             "coverage": 86000,
                             "premium": 607.35
                        },
                        {
                             "coverage": 87000,
                             "premium": 614.3
                        },
                        {
                             "coverage": 88000,
                             "premium": 621.26
                        },
                        {
                             "coverage": 89000,
                             "premium": 628.21
                        },
                        {
                             "coverage": 90000,
                             "premium": 635.16
                        },
                        {
                             "coverage": 91000,
                             "premium": 642.12
                        },
                        {
                             "coverage": 92000,
                             "premium": 649.07
                        },
                        {
                             "coverage": 93000,
                             "premium": 656.02
                        },
                        {
                             "coverage": 94000,
                             "premium": 662.98
                        },
                        {
                             "coverage": 95000,
                             "premium": 669.93
                        },
                        {
                             "coverage": 96000,
                             "premium": 676.88
                        },
                        {
                             "coverage": 97000,
                             "premium": 683.83
                        },
                        {
                             "coverage": 98000,
                             "premium": 690.79
                        },
                        {
                             "coverage": 99000,
                             "premium": 697.74
                        },
                        {
                             "coverage": 100000,
                             "premium": 704.69
                        }
                    ]
                },
                {
                    "billingMethod":"ACH",
                    "billingFrequency": "SemiAnnually",
                    "underwritingClassCode": "N",
                    "underwritingDescription": "Standard",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 94.27
                        },
                        {
                             "coverage": 6000,
                             "premium": 109.37
                        },
                        {
                             "coverage": 7000,
                             "premium": 124.46
                        },
                        {
                             "coverage": 8000,
                             "premium": 139.56
                        },
                        {
                             "coverage": 9000,
                             "premium": 154.66
                        },
                        {
                             "coverage": 10000.
                             "premium": 169.75
                        },
                        {
                             "coverage": 11000,
                             "premium": 184.85
                        },
                        {
                             "coverage": 12000,
                             "premium": 199.94
                        },
                        {
                             "coverage": 13000,
                             "premium": 215.04
                        },
                        {
                             "coverage": 14000,
                             "premium": 230.14
                        },
                        {
                             "coverage": 15000,
                             "premium": 245.23
                        },
                        {
                             "coverage": 16000,
                             "premium": 260.33
                        },
                        {
                             "coverage": 17000,
                             "premium": 275.43
                        },
                        {
                             "coverage": 18000,
                             "premium": 290.52
                        },
                        {
                             "coverage": 19000,
                             "premium": 305.62
                        },
                        {
                             "coverage": 20000,
                             "premium": 320.71
                        },
                        {
                             "coverage": 21000,
                             "premium": 335.81
                        },
                        {
                             "coverage": 22000,
                             "premium": 350.91
                        },
                        {
                             "coverage": 23000,
                             "premium": 366
                        },
                        {
                             "coverage": 24000,
                             "premium": 381.1
                        },
                        {
                             "coverage": 25000,
                             "premium": 380.54
                        },
                        {
                             "coverage": 26000,
                             "premium": 395.01
                        },
                        {
                             "coverage": 27000,
                             "premium": 409.48
                        },
                        {
                             "coverage": 28000,
                             "premium": 423.95
                        },
                        {
                             "coverage": 29000,
                             "premium": 438.42
                        },
                        {
                             "coverage": 30000,
                             "premium": 452.89
                        },
                        {
                             "coverage": 31000,
                             "premium": 467.36
                        },
                        {
                             "coverage": 32000,
                             "premium": 481.82
                        },
                        {
                             "coverage": 33000,
                             "premium": 496.29
                        },
                        {
                             "coverage": 34000,
                             "premium": 510.76
                        },
                        {
                             "coverage": 35000,
                             "premium": 525.23
                        },
                        {
                             "coverage": 36000,
                             "premium": 539.7
                        },
                        {
                             "coverage": 37000,
                             "premium": 554.17
                        },
                        {
                             "coverage": 38000,
                             "premium": 568.64
                        },
                        {
                             "coverage": 39000,
                             "premium": 583.11
                        },
                        {
                             "coverage": 40000,
                             "premium": 597.58
                        },
                        {
                             "coverage": 41000.
                             "premium": 612.05
                        },
                        {
                             "coverage": 42000,
                             "premium": 626.52
                        },
                        {
                             "coverage": 43000,
                             "premium": 640.99
                        },
                        {
                             "coverage": 44000,
                             "premium": 655.46
                        },
                        {
                             "coverage": 45000,
                             "premium": 669.93
                        },
                        {
                             "coverage": 46000,
                             "premium": 684.4
                        },
                        {
                             "coverage": 47000,
                             "premium": 698.87
                        },

                             "coverage": 48000,
                             "premium": 713.34
                        },
                        {
                             "coverage": 49000,
                             "premium": 727.81
                        },
                        {
                             "coverage": 50000,
                             "premium": 714.09
                        },
                        {
                             "coverage": 51000,
                             "premium": 728
                        },
                        {
                             "coverage": 52000,
                             "premium": 741.91
                        },
                        {
                             "coverage": 53000,
                             "premium": 755.81
                        },
                        {
                             "coverage": 54000,
                             "premium": 769.72
                        },
                        {
                             "coverage": 55000,
                             "premium": 783.62
                        },
                        {
                             "coverage": 56000,
                             "premium": 797.53
                        },
                        {
                             "coverage": 57000,
                             "premium": 811.44
                        },
                        {
                             "coverage": 58000,
                             "premium": 825.34
                        },
                        {
                             "coverage": 59000,
                             "premium": 839.25
                        },
                        {
                             "coverage": 60000,
                             "premium": 853.15
                        },
                        {
                             "coverage": 61000,
                             "premium": 867.06
                        },
                        {
                             "coverage": 62000,
                             "premium": 880.97
                        },
                        {
                             "coverage": 63000,
                             "premium": 894.87
                        },
                        {
                             "coverage": 64000,
                             "premium": 908.78
                        },
                        {
                             "coverage": 65000,
                             "premium": 922.69
                        },
                        {
                             "coverage": 66000,
                             "premium": 936.59
                        },
                        {
                             "coverage": 67000,
                             "premium": 950.5
                        },
                        {
                             "coverage": 68000,
                             "premium": 964.4
                        },
                        {
                             "coverage": 69000,
                             "premium": 978.31
                        },
                        {
                             "coverage": 70000,
                             "premium": 992.22
                        },
                        {
                             "coverage": 71000,
                             "premium": 1006.12
                        },
                        {
                             "coverage": 72000,
                             "premium": 1020.03
                        },
                        {
                             "coverage": 73000,
                             "premium": 1033.93
                        },
                        {
                             "coverage": 74000,
                             "premium": 1047.84
                        },
                        {
                             "coverage": 75000,
                             "premium": 1061.75
                        },
                        {
                             "coverage": 76000,
                             "premium": 1075.65
                        },
                        {
                             "coverage": 77000,
                             "premium": 1089.56
                        },
                        {
                             "coverage": 78000,
                             "premium": 1103.46
                        },
                        {
                             "coverage": 79000,
                             "premium": 1117.37
                        },
                        {
                             "coverage": 80000,
                             "premium": 1131.28
                        },
                        {
                             "coverage": 81000,
                             "premium": 1145.18
                        },
                        {
                             "coverage": 82000,
                             "premium": 1159.09
                        },
                        {
                             "coverage": 83000,
                             "premium": 1172.99
                        },
                        {
                             "coverage": 84000,
                             "premium": 1186.9
                        },
                        {
                             "coverage": 85000,
                             "premium": 1200.81
                        },
                        {
                             "coverage": 86000,
                             "premium": 1214.71
                        },
                        {
                             "coverage": 87000,
                             "premium": 1228.62
                        },

                             "coverage": 88000,
                             "premium": 1242.53
                        },
                        {
                             "coverage": 89000,
                             "premium": 1256.43
                        },
                        {
                             "coverage": 90000,
                             "premium": 1270.34
                        },
                        {
                             "coverage": 91000,
                             "premium": 1284.24
                        },
                        {
                             "coverage": 92000,
                             "premium": 1298.15
                        },
                        {
                             "coverage": 93000,
                             "premium": 1312.06
                        },
                        {
                             "coverage": 94000,
                             "premium": 1325.96
                        },
                        {
                             "coverage": 95000,
                             "premium": 1339.87
                        },
                        {
                             "coverage": 96000,
                             "premium": 1353.77
                        },
                        {
                             "coverage": 97000,
"premium": 1367.68
                        },
                        {
                             "coverage": 98000,
                             "premium": 1381.59
                        },
                        {
                             "coverage": 99000,
                             "premium": 1395.49
                        },
                        {
                             "coverage": 100000,
                             "premium": 1409.4
                        }
                    ]
                },
                {
                    "billingMethod":"ACH",
                    "billingFrequency": "Annually",
                    "underwritingClassCode": "N",
                    "underwritingDescription":"Standard",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 180.6
                        },
                        {
                             "coverage": 6000,
                             "premium": 209.52
                        },
                        {
                             "coverage": 7000,
                             "premium": 238.44
                        },
                        {
                             "coverage": 8000,
                             "premium": 267.36
                        },
                        {
                             "coverage": 9000,
                             "premium": 296.28
                        },
                        {
                             "coverage": 10000,
                             "premium": 325.2
                        },
                        {
                             "coverage": 11000,
                             "premium": 354.12
                        },
                        {
                             "coverage": 12000,
                             "premium": 383.04
                        },
                        {
                             "coverage": 13000,
                             "premium": 411.96
                        },
                        {
                             "coverage": 14000,
                             "premium": 440.88
                        },
                        {
                             "coverage": 15000,
                             "premium": 469.8
                        },
                        {
                             "coverage": 16000,
                             "premium": 498.72
                        },
                        {
                             "coverage": 17000,
                             "premium": 527.64
                        },
                        {
                             "coverage": 18000,
                             "premium": 556.56
                        },
                        {
                             "coverage": 19000,
                             "premium": 585.48
                        },
                        {
                             "coverage": 20000,
                             "premium": 614.4
                        },
                        {
                             "coverage": 21000,
                             "premium": 643.32
                        },
                        {
                             "coverage": 22000,
                             "premium": 672.24
                        },
                        {
                             "coverage": 23000,
                             "premium": 701.16
                        },
                        {
                             "coverage": 24000,
                             "premium": 730.08
                        },
                        {
                             "coverage": 25000,
                             "premium": 729
                        },
                        {
                             "coverage": 26000,
                             "premium": 756.72
                        },

                             "coverage": 27000,
                             "premium": 784.44
                        },
                        {
                             "coverage": 28000,
                             "premium": 812.16
                        },
                        {
                             "coverage": 29000,
                             "premium": 839.88
                        },
                        {
                             "coverage": 30000,
                             "premium": 867.6
                        },
                        {
                             "coverage": 31000,
                             "premium": 895.32
                        },
                        {
                             "coverage": 32000,
                             "premium": 923.04
                        },
                        {
                             "coverage": 33000,
                             "premium": 950.76
                        },
                        {
                             "coverage": 34000,
                             "premium": 978.48
                        },
                        {
                             "coverage": 35000,
                             "premium": 1006.2
                        },
                        {
                             "coverage": 36000,
                             "premium": 1033.92
                        },
                        {
                             "coverage": 37000,
                             "premium": 1061.64
                        },
                        {
                             "coverage": 38000,
                             "premium": 1089.36
                        },
                        {
                             "coverage": 39000,
"premium": 1117.08
                        },
                        {
                             "coverage": 40000,
                             "premium": 1144.8
                        },
                        {
                             "coverage": 41000,
                             "premium": 1172.52
                        },
                        {
                             "coverage": 42000,
                             "premium": 1200.24
                        },
                        {
                             "coverage": 43000,
                             "premium": 1227.96
                        },
                        {
                             "coverage": 44000,
                             "premium": 1255.68
                        },
                        {
                             "coverage": 45000,
                             "premium": 1283.4
                        },
                        {
                             "coverage": 46000,
                             "premium": 1311.12
                        },
                        {
                             "coverage": 47000,
                             "premium": 1338.84
                        },
                        {
                             "coverage": 48000,
                             "premium": 1366.56
                        },
                        {
                             "coverage": 49000,
                             "premium": 1394.28
                        },
                        {
                             "coverage": 50000,
                             "premium": 1368
                        },
                        {
                             "coverage": 51000,
                             "premium": 1394.64
                        },
                        {
                             "coverage": 52000,
                             "premium": 1421.28
                        },
                        {
                             "coverage": 53000,
                             "premium": 1447.92
                        },
                        {
                             "coverage": 54000,
"premium": 1474.56
                        },
                        {
                             "coverage": 55000,
                             "premium": 1501.2
                        },
                        {
                             "coverage": 56000,
                             "premium": 1527.84
                        },
                        {
                             "coverage": 57000,
                             "premium": 1554.48
                        },
                        {
                             "coverage": 58000,
                             "premium": 1581.12
                        },
                        {
                             "coverage": 59000,
                             "premium": 1607.76
                        },
                        {
                             "coverage": 60000,
                             "premium": 1634.4
                        },
                        {
                             "coverage": 61000,
                             "premium": 1661.04
                        },
                        {
                             "coverage": 62000,
                             "premium": 1687.68
                        },
                        {
                             "coverage": 63000,
                             "premium": 1714.32
                        },
                        {
                             "coverage": 64000,
                             "premium": 1740.96
                        },
                        {
                             "coverage": 65000,
                             "premium": 1767.6
                        },
                        {
                             "coverage": 66000,
                             "premium": 1794.24
                        },
                        {
                             "coverage": 67000,
                             "premium": 1820.88
                        },
                        {
                             "coverage": 68000,
                             "premium": 1847.52
                        },
                        {
                             "coverage": 69000,
                             "premium": 1874.16
                        },
                        {
                             "coverage": 70000,
                             "premium": 1900.8
                        },
                        {
                             "coverage": 71000,
                             "premium": 1927.44
                        },
                        {
                             "coverage": 72000,
                             "premium": 1954.08
                        },
                        {
                             "coverage": 73000,
                             "premium": 1980.72
                        },
                        {
                             "coverage": 74000,
                             "premium": 2007.36
                        },
                        {
                             "coverage": 75000,
                             "premium": 2034
                        },
                        {
                             "coverage": 76000,
                             "premium": 2060.64
                        },
                        {
                             "coverage": 77000,
                             "premium": 2087.28
                        },
                        {
                             "coverage": 78000,
                             "premium": 2113.92
                        },
                        {
                             "coverage": 79000,
                             "premium": 2140.56
                        },
                        {
                             "coverage": 80000,
                             "premium": 2167.2
                        },
                        {
                             "coverage": 81000,
                             "premium": 2193.84
                        },
                        {
                             "coverage": 82000,
                             "premium": 2220.48
                        },
                        {
                             "coverage": 83000,
                             "premium": 2247.12
                        },
                        {
                             "coverage": 84000,
                             "premium": 2273.76
                        },
                        {
                             "coverage": 85000,
                             "premium": 2300.4
                        },
                        {
                             "coverage": 86000,
                             "premium": 2327.04
                        },
                        {
                             "coverage": 87000,
                             "premium": 2353.68
                        },
                        {
                             "coverage": 88000,
                             "premium": 2380.32
                        },
                        {
                             "coverage": 89000,
                             "premium": 2406.96
                        },
                        {
                             "coverage": 90000,
                             "premium": 2433.6
                        },
                        {
                             "coverage": 91000,
                             "premium": 2460.24
                        },
                        {
                             "coverage": 92000,
                             "premium": 2486.88
                        },
                        {
                             "coverage": 93000,
                             "premium": 2513.52
                        },
                        {
                             "coverage": 94000,
                             "premium": 2540.16
                        },
                        {
                             "coverage": 95000,
                             "premium": 2566.8
                        },
                        {
                             "coverage": 96000,
                             "premium": 2593.44
                        },
                        {
                             "coverage": 97000,
                             "premium": 2620.08
                        },
                        {
                             "coverage": 98000,
                             "premium": 2646.72
                        },
                        {
                             "coverage": 99000,
                             "premium": 2673.36
                        },
                        {
                             "coverage": 100000,
                             "premium": 2700
                        }
                    ]
                },
                {
                    "billingMethod": "ACH",
                    "billingFrequency": "Monthly",
                    "underwritingClassCode": "p",
                    "underwritingDescription": "Preferred",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 15.03
                        },
                        {
                             "coverage": 6000,
                             "premium": 17.41
                        },
                        {
                             "coverage": 7000,
                             "premium": 19.79
                        },
                        {
                             "coverage": 8000,
                             "premium": 22.17
                        },
                        {
                             "coverage": 9000,
                             "premium": 24.55
                        },
                        {
                             "coverage": 10000,
                             "premium": 26.93
                        },
                        {
                             "coverage": 11000,
                             "premium": 29.31
                        },
                        {
                             "coverage": 12000,
                             "premium": 31.69
                        },
                        {
                             "coverage": 13000,
                             "premium": 34.07
                        },
                        {
                             "coverage": 14000,
                             "premium": 36.45
                        },
                        {
                             "coverage": 15000,
                             "premium": 38.83
                        },
                        {
                             "coverage": 16000.
                             "premium": 41.22
                        },
                        {
                             "coverage": 17000,
                             "premium": 43.6
                        },
                        {
                             "coverage": 18000,
                             "premium": 45.98
                        },
                        {
                             "coverage": 19000.
                             "premium": 48.36
                        },
                        {
                             "coverage": 20000,
                             "premium": 50.74
                        },
                        {
                             "coverage": 21000,
                             "premium": 53.12
                        },
                        {
                             "coverage": 22000,
                             "premium": 55.5
                        },
                        {
                             "coverage": 23000,
                             "premium": 57.88
                        },
                        {
                             "coverage": 24000,
                             "premium": 60.26
                        },
                        {
                             "coverage": 25000,
                             "premium": 60.29
                        },
                        {
                             "coverage": 26000,
                             "premium": 62.58
                        },
                        {
                             "coverage": 27000,
                             "premium": 64.86
                        },
                        {
                             "coverage": 28000,
                             "premium": 67.15
                        },
                        {
                             "coverage": 29000,
                             "premium": 69.43
                        },
                        {
                             "coverage": 30000,
                             "premium": 71.72
                        },
                        {
                             "coverage": 31000,
                             "premium": 74.01
                        },
                        {
                             "coverage": 32000,
                             "premium": 76.29
                        },
                        {
                             "coverage": 33000,
                             "premium": 78.58
                        },
                        {
                             "coverage": 34000,
                             "premium": 80.87
                        },
                        {
                             "coverage": 35000,
                             "premium": 83.15
                        },
                        {
                             "coverage": 36000,
                             "premium": 85.44
                        },
                        {
                             "coverage": 37000,
                             "premium": 87.73
                        },
                        {
                             "coverage": 38000,
                             "premium": 90.01
                        },
                        {
                             "coverage": 39000,
                             "premium": 92.3
                        },
                        {
                             "coverage": 40000,
                             "premium": 94.58
                        },
                        {
                             "coverage": 41000,
                             "premium": 96.87
                        },
                        {
                             "coverage": 42000,
                             "premium": 99.16
                        },
                        {
                             "coverage": 43000,
                             "premium": 101.44
                        },
                        {
                             "coverage": 44000,
                             "premium": 103.73
                        },
                        {
                             "coverage": 45000,
                             "premium": 106.02
                        },
                        {
                             "coverage": 46000,
                             "premium": 108.3
                        },
                        {
                             "coverage": 47000,
                             "premium": 110.59
                        },
                        {
                             "coverage": 48000,
                             "premium": 112.88
                        },
                        {
                             "coverage": 49000,
                             "premium": 115.16
                        },
                        {
                             "coverage": 50000,
                             "premium": 112.75
                        },
                        {
                             "coverage": 51000,
"premium": 114.94
                        },
                        {
                             "coverage": 52000,
                             "premium": 117.13
                        },
                        {
                             "coverage": 53000,
                             "premium": 119.33
                        },
                        {
                             "coverage": 54000,
                             "premium": 121.52
                        },
                        {
                             "coverage": 55000,
                             "premium": 123.71
                        },
                        {
                             "coverage": 56000,
                             "premium": 125.9
                        },
                        {
                             "coverage": 57000,
                             "premium": 128.1
                        },
                        {
                             "coverage": 58000,
                             "premium": 130.29
                        },
                        {
                             "coverage": 59000,
                             "premium": 132.48
                        },
                        {
                             "coverage": 60000,
                             "premium": 134.67
                        },
                        {
                             "coverage": 61000,
                             "premium": 136.87
                        },
                        {
                             "coverage": 62000,
                             "premium": 139.06
                        },
                        {
                             "coverage": 63000,
                             "premium": 141.25
                        },
                        {
                             "coverage": 64000,
                             "premium": 143.44
                        },
                        {
                             "coverage": 65000,
                             "premium": 145.64
                        },
                        {
                             "coverage": 66000,
"premium": 147.83
                        },
                        {
                             "coverage": 67000,
                             "premium": 150.02
                        },
                        {
                             "coverage": 68000,
                             "premium": 152.21
                        },
                        {
                             "coverage": 69000,
                             "premium": 154.41
                        },
                        {
                             "coverage": 70000,
                             "premium": 156.6
                        },
                        {
                             "coverage": 71000,
                             "premium": 158.79
                        },
                        {
                             "coverage": 72000,
                             "premium": 160.98
                        },
                        {
                             "coverage": 73000,
                             "premium": 163.18
                        },
                        {
                             "coverage": 74000.
                             "premium": 165.37
                        },
                        {
                             "coverage": 75000,
                             "premium": 167.56
                        },
                        {
                             "coverage": 76000,
"premium": 169.75
                        },
                        {
                             "coverage": 77000,
                             "premium": 171.94
                        },
                        {
                             "coverage": 78000,
                             "premium": 174.14
                        },
                        {
                             "coverage": 79000,
                             "premium": 176.33
                        },
                        {
                             "coverage": 80000,
                             "premium": 178.52
                        },
                        {
                             "coverage": 81000,
                             "premium": 180.71
                        },
                        {
                             "coverage": 82000,
                             "premium": 182.91
                        },
                        {
                             "coverage": 83000,
                             "premium": 185.1
                        },
                        {
                             "coverage": 84000,
                             "premium": 187.29
                        },
                        {
                             "coverage": 85000,
                             "premium": 189.48
                        },
                        {
                             "coverage": 86000,
                             "premium": 191.68
                        },
                        {
                             "coverage": 87000.
                             "premium": 193.87
                        },
                        {
                             "coverage": 88000,
                             "premium": 196.06
                        },
                        {
                             "coverage": 89000,
                             "premium": 198.25
                        },
                        {
                             "coverage": 90000,
                             "premium": 200.45
                        },
                        {
                             "coverage": 91000,
"premium": 202.64
                        },
                        {
                             "coverage": 92000,
                             "premium": 204.83
                        },
                        {
                             "coverage": 93000,
                             "premium": 207.02
                        },
                        {
                             "coverage": 94000,
                             "premium": 209.22
                        },
                        {
                             "coverage": 95000,
                             "premium": 211.41
                        },
                        {
                             "coverage": 96000,
                             "premium": 213.6
                        },
                        {
                             "coverage": 97000,
                             "premium": 215.79
                        },
                        {
                             "coverage": 98000,
                             "premium": 217.99
                        },
                        {
                             "coverage": 99000,
                             "premium": 220.18
                        },
                        {
                             "coverage": 100000,
                             "premium": 222.37
                        }
                    ]
                },
                {
                    "billingMethod":"ACH",
                    "billingFrequency": "Quarterly",
                    "underwritingclassCode": "p",
                    "underwritingDescription":"Preferred",
                    "coveragePremiums": [
                        {
                             "coverage": 5000,
                             "premium": 45.09
                        },
                        {
                             "coverage": 6000,
                             "premium": 52.24
                        },
                        {
                             "coverage": 7000,
                             "premium": 59.38
                        },
                        {
                             "coverage": 8000,
                             "premium": 66.52
                        },
                        {
                             "coverage": 9000,
                             "premium": 73.66
                        },
                        {
                             "coverage": 10000,
                             "premium": 80.8
                        },
                        {
                             "coverage": 11000.
                             "premium": 87.94
                        },
                        {
                             "coverage": 12000,
                             "premium": 95.08
                        },
                        {
                             "coverage": 13000,
                             "premium": 102.22
                        },

                             "coverage": 14000.
                             "premium": 109.36
                        },
                        {
                             "coverage": 15000,
                             "premium": 116.5
                        },
                        {
                             "coverage": 16000,
                             "premium": 123.65
                        },
                        {
                             "coverage": 17000,
                             "premium": 130.79
                        },
                        {
                             "coverage": 18000,
                             "premium": 137.93
                        },
                        {
                             "coverage": 19000,
                             "premium": 145.07
                        },
                        {
                             "coverage": 20000,
                             "premium": 152.21
                        },
                        {
                             "coverage": 21000,
                             "premium": 159.35
                        },
                        {
                             "coverage": 22000,
                             "premium": 166.49
                        },
                        {
                             "coverage": 23000,
"premium": 173.63
                        },
                        {
                             "coverage": 24000,
                             "premium": 180.77
                        },
                        {
                             "coverage": 25000,
                             "premium": 180.87
                        },
                        {
                             "coverage": 26000,
                             "premium": 187.73
                        },
                        {
                             "coverage": 27000,
                             "premium": 194.59
                        },
                        {
                             "coverage": 28000,
                             "premium": 201.44
                        },

                             "coverage": 29000,
                             "premium": 208.3
                        },
                        {
                             "coverage": 30000,
                             "premium": 215.16
                        },
                        {
                             "coverage": 31000,
                             "premium": 222.02
                        },
                        {
                             "coverage": 32000,
                             "premium": 228.88
                        },
                        {
                             "coverage": 33000,
                             "premium": 235.74
                        },
                        {
                             "coverage": 34000,
                             "premium": 242.6
                        },
                        {
                             "coverage": 35000,
                             "premium": 249.46
                        },
                        {
                             "coverage": 36000,
                             "premium": 256.32
                        },
                        {
                             "coverage": 37000,
                             "premium": 263.18
                        },
                        {
                             "coverage": 38000,
                             "premium": 270.04
                        },
                        {
                             "coverage": 39000,
                             "premium": 276.89
                        },
                        {
                             "coverage": 40000,
                             "premium": 283.75
                        },
                        {
                             "coverage": 41000,
                             "premium": 290.61
                        },
                        {
                             "coverage": 42000,
                             "premium": 297.47
                        },
                        {
                             "coverage": 43000,
                             "premium": 304.33
                        },
                        {
                             "coverage": 44000.
                             "premium": 311.19
                        },
                        {
                             "coverage": 45000,
                             "premium": 318.05
                        },
                        {
                             "coverage": 46000,
                             "premium": 324.91
                        },
                        {
                             "coverage": 47000,
                             "premium": 331.77
                        },
                        {
                             "coverage": 48000,
                             "premium": 338.63
                        },
                        {
                             "coverage": 49000,
                             "premium": 345.48
                        },
                        {
                             "coverage": 50000,
                             "premium": 338.25
                        },

                             "coverage": 51000,
                             "premium": 344.83
                        },
                        {
                             "coverage": 52000,
                             "premium": 351.4
                        },
                        {
                             "coverage": 53000,
                             "premium": 357.98
                        },
                        {
                             "coverage": 54000,
                             "premium": 364.56
                        },
                        {
                             "coverage": 55000,
                             "premium": 371.14
                        },
                        {
                             "coverage": 56000,
                             "premium": 377.71
                        },
                        {
                             "coverage": 57000,
                             "premium": 384.29
                        },
                        {
                             "coverage": 58000,
                             "premium": 390.87
                        },
                        {
                             "coverage": 59000,
                             "premium": 397.44
                        },
                        {
                             "coverage": 60000,
                             "premium": 404.02
                        },
                        {
                             "coverage": 61000,
                             "premium": 410.6
                        },
                        {
                             "coverage": 62000,
                             "premium": 417.18
                        },
                        {
                             "coverage": 63000,
                             "premium": 423.75
                        },
                        {
                             "coverage": 6 64000,
                             "premium": 430.33
                        },
                        {
                             "coverage": 65000,
                             "premium": 436.91
                        },
                        {
                             "coverage": 66000,
                             "premium": 443.49
                        },
                        {
                             "coverage": 67000,
                             "premium": 450.06
                        },
                        {
                             "coverage": 68000,
                             "premium": 456.64
                        },
                        {
                             "coverage": 69000,
                             "premium": 463.22
                        },
                        {
                             "coverage": 70000,
                             "premium": 469.79
                        },
                        {
                             "coverage": 71000,
                             "premium": 476.37
                        },
                        {
                             "coverage": 72000,
                             "premium": 482.95
                        },
                        {
                             "coverage": 73000,
                             "premium": 489.53
                        },
                        {
                             "coverage": 74000,
                             "premium": 496.1
                        },
                        {
                             "coverage": 75000,
                             "premium": 502.68
                        },
                        {
                             "coverage": 76000,
                             "premium": 509.26
                        },
                        {
                             "coverage": 77000,
                             "premium": 515.83
                        },
                        {
                             "coverage": 78000,
"premium": 522.41
                        },
                        {
                             "coverage": 79000,
                             "premium": 528.99
                        },
                        {
                             "coverage": 80000,
                             "premium": 535.57
                        },
                        {
                             "coverage": 81000,
                             "premium": 542.14
                        },
                        {
                             "coverage": 82000,
                             "premium": 548.72
                        },
                        {
                             "coverage": 83000,
                             "premium": 555.3
                        },
                        {
                             "coverage": 84000,
                             "premium": 561.87
                        },
                        {
                             "coverage": 85000,
                             "premium": 568.45
                        },
                        {
                             "coverage": 86000,
                             "premium": 575.03
                        },
                        {
                             "coverage": 87000,
                             "premium": 581.61
                        },
                        {
                             "coverage": 88000,
                             "premium": 588.18
                        },
                        {
                             "coverage": 89000,
                             "premium": 594.76
                        },
                        {
                             "coverage": 90000,
                             "premium": 601.34
                        },
                        {
                             "coverage": 91000,
                             "premium": 607.92
                        },
                        {
                             "coverage": 92000,
                             "premium": 614.49
                        },
                        {
                             "coverage": 93000,
                             "premium": 621.07
                        },
                        {
                             "coverage": 94000,
                             "premium": 627.65
                        },
                        {
                             "coverage": 95000,
                             "premium": 634.22
                        },
                        {
                             "coverage": 96000,
                             "premium": 640.8
                        },
                        {
                             "coverage": 97000,
                             "premium": 647.38
                        },
                        {
                             "coverage": 98000,
                             "premium": 653.96
                        },
                        {
                             "coverage": 99000,
                             "premium": 660.53
                        },
                        {
                             "coverage": 100000,
                             "premium": 667.11
                        }
                    ]
                },
                {
                    "billingMethod":"ACH",
                    "billingFrequency": "SemiAnnually",
                    "underwritingClassCode": "p",
                    "underwritingDescription": "Preferred",
                    "coveragePremiums":[
                        {
                             "coverage": 5000,
                             "premium": 90.2
                        },
                        {
                             "coverage": 6000,
                             "premium": 104.48
                        },
                        {
                             "coverage": 7000,
                             "premium": 118.76
                        },

                             "coverage": 8000,
                             "premium": 133.05
                        },
                        {
                             "coverage": 9000,
                             "premium": 147.33
                        },
                        {
                             "coverage": 10000.
                             "premium": 161.61
                        },
                        {
                             "coverage": 11000.
                             "premium": 175.89
                        },
                        {
                             "coverage": 12000,
                             "premium": 190.17
                        },
                        {
                             "coverage": 13000,
                             "premium": 204.45
                        },
                        {
                             "coverage": 14000.
                             "premium": 218.74
                        },
                        {
                             "coverage": 15000,
                             "premium": 233.02
                        },
                        {
                             "coverage": 16000,
                             "premium": 247.3
                        },
                        {
                             "coverage": 17000,
                             "premium": 261.58
                        },
                        {
                             "coverage": 18000,
                             "premium": 275.86
                        },
                        {
                             "coverage": 19000,
                             "premium": 290.15
                        },
                        {
                             "coverage": 20000,
                             "premium": 304.43
                        },
                        {
                             "coverage": 21000,
                             "premium": 318.71
                        },
                        {
                             "coverage": 22000,
                             "premium": 332.99
                        },
                        {
                             "coverage": 23000,
                             "premium": 347.27
                        },
                        {
                             "coverage": 24000,
                             "premium": 361.56
                        },
                        {
                             "coverage": 25000,
                             "premium": 361.74
                        },
                        {
                             "coverage": 26000,
                             "premium": 375.46
                        },
                        {
                             "coverage": 27000,
                             "premium": 389.18
                        },
                        {
                             "coverage": 28000,
                             "premium": 402.9
                        },
                        {
                             "coverage": 29000,
                             "premium": 416.62
                        },
                        {
                             "coverage": 30000,
                             "premium": 430.33
                        },
                        {
                             "coverage": 31000,
                             "premium": 444.05
                        },
                        {
                             "coverage": 32000,
                             "premium": 457.77
                        },
                        {
                             "coverage": 33000,
                             "premium": 471.49
                        },
                        {
                             "coverage": 34000,
                             "premium": 485.21
                        },
                        {
                             "coverage": 35000,
                             "premium": 498.93
                        },
                        {
                             "coverage": 36000,
                             "premium": 512.64
                        },
                        {
                             "coverage": 37000,
                             "premium": 526.36
                        },
                        {
                             "coverage": 38000,
                             "premium": 540.08
                        },
                        {
                             "coverage": 39000,
                             "premium": 553.8
                        },
                        {
                             "coverage": 40000,
                             "premium": 567.52
                        },
                        {
                             "coverage": 41000,
                             "premium": 581.23
                        },
                        {
                             "coverage": 42000,
                             "premium": 594.95
                        },
                        {
                             "coverage": 43000,
                             "premium": 608.67
                        },
                        {
                             "coverage": 44000,
                             "premium": 622.39
                        },
                        {
                             "coverage": 45000,
                             "premium": 636.11
                        },
                        {
                             "coverage": 46000,
                             "premium": 6 649.83
                        },
                        {
                             "coverage": 47000,
                             "premium": 663.54
                        },
                        {
                             "coverage": 48000,
                             "premium": 677.26
                        },
                        {
                             "coverage": 49000,
                             "premium": 690.98
                        },
                        {
                             "coverage": 50000,
                             "premium": 676.51
                        },
                        {
                             "coverage": 51000,
                             "premium": 689.66
                        },
                        {
                             "coverage": 52000,
                             "premium": 702.82
                        },
                        {
                             "coverage": 53000,
                             "premium": 715.97
                        },
                        {
                             "coverage": 54000,
                             "premium": 729.13
                        },
                        {
                             "coverage": 55000,
                             "premium": 742.28
                        },
                        {
                             "coverage": 56000,
                             "premium": 755.44
                        },
                        {
                             "coverage": 57000,
                             "premium": 768.59
                        },
                        {
                             "coverage": 58000,
                             "premium": 781.75
                        },
                        {
                             "coverage": 59000,
                             "premium": 794.9
                        },
                        {
                             "coverage": 60000,
                             "premium": 808.05
                        },
                        {
                             "coverage": 61000,
                             "premium": 821.21
                        },
                        {
                             "coverage": 62000,
                             "premium": 834.36
                        },
                        {
                             "coverage": 63000,
                             "premium": 847.52
                        },
                        {
                             "coverage": 64000,
                             "premium": 860.67
                        },
                        {
                             "coverage": 65000,
                             "premium": 873.83
                        },
                        {
                             "coverage": 66000,
                             "premium": 886.98
                        },
                        {
                             "coverage": 67000,
                             "premium": 900.13
                        },
                        {
                             "coverage": 68000,
                             "premium": 913.29
                        },
                        {
                             "coverage": 69000,
                             "premium": 926.44
                        },
                        {
                             "coverage": 70000,
                             "premium": 939.6
                        },
                        {
                             "coverage": 71000,
                             "premium": 952.75
                        },
                        {
                             "coverage": 72000,
                             "premium": 965.91
                        },
                        {
                             "coverage": 73000,
                             "premium": 979.06
                        },
                        {
                             "coverage": 74000,
                             "premium": 992.22
                        },
                        {
                             "coverage": 75000,
                             "premium": 1005.37
                        },
                        {
                             "coverage": 76000,
                             "premium": 1018.52
                        },
                        {
                             "coverage": 77000,
                             "premium": 1031.68
                        },
                        {
                             "coverage": 78000.
                             "premium": 1044.83
                        },
                        {
                             "coverage": 79000,
                             "premium": 1057.99
                        },
                        {
                             "coverage": 80000,
                             "premium": 1071.14
                        },

                             "coverage": 81000,
                             "premium": 1084.3
                        },
                        {
                             "coverage": 82000,
                             "premium": 1097.45
                        },
                        {
                             "coverage": 83000,
                             "premium": 1110.61
                        },
                        {
                             "coverage": 84000,
                             "premium": 1123.76
                        },
                        {
                             "coverage": 85000,
                             "premium": 1136.91
                        },
                        {
                             "coverage": 86000,
                             "premium": 1150.07
                        },
                        {
                             "coverage": 87000,
                             "premium": 1163.22
                        },
                        {
                             "coverage": 88000,
                             "premium": 1176.38
                        },
                        {
                             "coverage": 89000,
                             "premium": 1189.53
                        },
                        {
                             "coverage": 90000,
"premium": 1202.69
                        },
                        {
                             "coverage": 91000.
                             "premium": 1215.84
                        },
                        {
                             "coverage": 92000,
                             "premium": 1228.99
                        },
                        {
                             "coverage": 93000,
                             "premium": 1242.15
                        },
                        {
                             "coverage": 94000,
                             "premium": 1255.3
                        },
                        {
                             "coverage": 95000,
                             "premium": 1268.46
                        },
                        {
                             "coverage": 96000,
                             "premium": 1281.61
                        },
                        {
                             "coverage": 97000,
                             "premium": 1294.77
                        },
                        {
                             "coverage": 98000,
                             "premium": 1307.92
                        },
                        {
                             "coverage": 99000,
                             "premium": 1321.08
                        },
                        {
                             "coverage": 100000,
                             "premium": 1334.23
                        }
                    ]
                },
                {
                     "billingMethod": "ACH",
                    "billingFrequency":"Annually",
                    "underwritingClassCode": "p",
                    "underwritingDescription": "Preferred",
                    "coveragePremiums": [
                        {
                             "coverage": 5000,
                             "premium": 172.8
                        },
                        {
                             "coverage": 6000,
                             "premium": 200.16
                        },
                        {
                             "coverage": 7000,
                             "premium": 227.52
                        },
                        {
                             "coverage": 8000,
                             "premium": 254.88
                        },
                        {
                             "coverage": 9000,
                             "premium": 282.24
                        },
                        {
                             "coverage": 10000,
                             "premium": 309.6
                        },
                        {
                             "coverage": 11000,
                             "premium": 336.96
                        },
                        {
                             "coverage": 12000,
                             "premium": 364.32
                        },
                        {
                             "coverage": 13000,
                             "premium": 391.68
                        },
                        {
                             "coverage": 14000,
                             "premium": 419.04
                        },
                        {
                             "coverage": 15000,
                             "premium": 446.4
                        },
                        {
                             "coverage": 16000,
                             "premium": 473.76
                        },
                        {
                             "coverage": 17000,
"premium": 501.12
                        },
                        {
                             "coverage": 18000,
                             "premium": 528.48
                        },
                        {
                             "coverage": 19000,
                             "premium": 555.84
                        },
                        {
                             "coverage": 20000,
                             "premium": 583.2
                        },
                        {
                             "coverage": 21000,
                             "premium": 610.56
                        },
                        {
                             "coverage": 22000,
                             "premium": 637.92
                        },
                        {
                             "coverage": 23000,
                             "premium": 665.28
                        },
                        {
                             "coverage": 24000,
                             "premium": 692.64
                        },
                        {
                             "coverage": 25000,
                             "premium": 693
                        },
                        {
                             "coverage": 26000,
                             "premium": 719.28
                        },
                        {
                             "coverage": 27000,
                             "premium": 745.56
                        },
                        {
                             "coverage": 28000,
                             "premium": 771.84
                        },
                        {
                             "coverage": 29000,
                             "premium": 798.12
                        },
                        {
                             "coverage": 30000,
                             "premium": 824.4
                        },
                        {
                             "coverage": 31000,
                             "premium": 850.68
                        },
                        {
                             "coverage": 32000,
"premium": 876.96
                        },
                        {
                             "coverage": 33000,
                             "premium": 903.24
                        },
                        {
                             "coverage": 34000,
                             "premium": 929.52
                        },
                        {
                             "coverage": 35000,
                             "premium": 955.8
                        },
                        {
                             "coverage": 36000,
                             "premium": 982.08
                        },
                        {
                             "coverage": 37000,
                             "premium": 1008.36
                        },
                        {
                             "coverage": 38000,
                             "premium": 1034.64
                        },
                        {
                             "coverage": 39000,
                             "premium": 1060.92
                        },
                        {
                             "coverage": 40000,
                             "premium": 1087.2
                        },
                        {
                             "coverage": 41000,
                             "premium": 1113.48
                        },
                        {
                             "coverage": 42000,
                             "premium": 1139.76
                        },
                        {
                             "coverage": 43000,
                             "premium": 1166.04
                        },
                        {
                             "coverage": 44000,
                             "premium": 1192.32
                        },
                        {
                             "coverage": 45000,
                             "premium": 1218.6
                        },
                        {
                             "coverage": 46000,
                             "premium": 1244.88
                        },
                        {
                             "coverage": 47000,
"premium": 1271.16
                        },
                        {
                             "coverage": 48000,
                             "premium": 1297.44
                        },
                        {
                             "coverage": 49000,
                             "premium": 1323.72
                        },
                        {
                             "coverage": 50000,
                             "premium": 1296
                        },
                        {
                             "coverage": 51000,
                             "premium": 1321.2
                        },
                        {
                             "coverage": 52000,
                             "premium": 1346.4
                        },
                        {
                             "coverage": 53000,
                             "premium": 1371.6
                        },
                        {
                             "coverage": 54000,
                             "premium": 1396.8
                        },
                        {
                             "coverage": 55000,
                             "premium": 1422
                        },
                        {
                             "coverage": 56000,
                             "premium": 1447.2
                        },
                        {
                             "coverage": 57000,
                             "premium": 1472.4
                        },
                        {
                             "coverage": 58000,
                             "premium": 1497.6
                        },
                        {
                             "coverage": 59000,
                             "premium": 1522.8
                        },
                        {
                             "coverage": 60000,
                             "premium": 1548
                        },
                        {
                             "coverage": 61000,
                             "premium": 1573.2
                        },
                        {
                             "coverage": 62000,
                             "premium": 1598.4
                        },
                        {
                             "coverage": 63000,
                             "premium": 1623.6
                        },
                        {
                             "coverage": 64000,
                             "premium": 1648.8
                        },
                        {
                             "coverage": 65000,
                             "premium": 1674
                        },
                        {
                             "coverage": 66000,
                             "premium": 1699.2
                        },
                        {
                             "coverage": 67000,
                             "premium": 1724.4
                        },
                        {
                             "coverage": 68000,
                             "premium": 1749.6
                        },
                        {
                             "coverage": 69000,
                             "premium": 1774.8
                        },
                        {
                             "coverage": 70000,
                             "premium": 1800
                        },
                        {
                             "coverage": 71000,
                             "premium": 1825.2
                        },
                        {
                             "coverage": 72000,
                             "premium": 1850.4
                        },
                        {
                             "coverage": 73000,
                             "premium": 1875.6
                        },
                        {
                             "coverage": 74000,
                             "premium": 1900.8
                        },

                             "coverage": 75000,
                             "premium": 1926
                        },
                        {
                             "coverage": 76000,
                             "premium": 1951.2
                        },
                        {
                             "coverage": 77000,
                             "premium": 1976.4
                        },
                        {
                             "coverage": 78000,
                             "premium": 2001.6
                        },
                        {
                             "coverage": 79000,
                             "premium": 2026.8
                        },
                        {
                             "coverage": 80000,
                             "premium": 2052
                        },
                        {
                             "coverage": 81000.
                             "premium": 2077.2
                        },
                        {
                             "coverage": 82000,
                             "premium": 2102.4
                        },
                        {
                             "coverage": 83000,
                             "premium": 2127.6
                        },
                        {
                             "coverage": 84000,
                             "premium": 2152.8
                        },
                        {
                             "coverage": 85000,
                             "premium": 2178
                        },
                        {
                             "coverage": 86000,
                             "premium": 2203.2
                        },
                        {
                             "coverage": 87000,
                             "premium": 2228.4
                        },
                        {
                             "coverage": 88000.
                             "premium": 2253.6
                        },
                        {
                             "coverage": 89000,
                             "premium": 2278.8
                        },
                        {
                             "coverage": 90000,
                             "premium": 2304
                        },
                        {
                             "coverage": 91000,
                             "premium": 2329.2
                        },
                        {
                             "coverage": 92000,
                             "premium": 2354.4
                        },
                        {
                             "coverage": 93000,
                             "premium": 2379.6
                        },
                        {
                             "coverage": 94000,
                             "premium": 2404.8
                        },
                        {
                             "coverage": 95000,
                             "premium": 2430
                        },
                        {
                             "coverage": 96000,
                             "premium": 2455.2
                        },
                        {
                             "coverage": 97000,
                             "premium": 2480.4
                        },
                        {
                            "coverage": 98000,
                             "premium": 2505.6
                        },
                        {
                            "coverage": 99000,
                            "premium": 2530.8
                        },
                        {
                            "coverage": 100000,
                             "premium": 2556
                        }
                    ]
                }
            ],
        "perLifeMaxCoverage": "100000",
        "productCategoryMaxCoverage": "1000000"
    }


```
<!-- CODESCAN_FILE_END -->



### 51. 'DIxuI/src/components/atoms/CoverageAdjusterModal/CoverageAdjusterModalBody.stories.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/CoverageAdjusterModal/CoverageAdjusterModalBody.stories.tsx" type=".tsx" size="7504" lines="219" chars="7504" startLine="8703" endLine="8925" -->
***tsx
/* eslint-disable no-console */
import React, { useEffect, useRef } from 'react';
87o7 import { TitleBar } from '../../molecules/TitleBar'
import { getTitleBarHeader, getTitleBarDescription, getTitleBarValues } from'../../pages/ApplicationFlow/helpers';
87o9 import  TitleBarContext, TitleBarKeyEnum } from '../../../contexts/titleBarContext';
871o import  scTitleBarContainer } from '../../Router/styles'
import mockCoverageAdjusterApp from './_test__/mockCoverageAdjusterApp.json';
import mockQuote from './_test__/mockQuote.json';
import { useCoverageAdjusterModal } from './useCoverageAdjusterModal';
import { CoverageAdjusterModalBody } from './CoverageAdjusterModalBody';
import { IInsuranceApp, InsuranceAppQuoteResponse, ProductSubType } from

export default {
    title: 'Atoms/CoverageAdjusterModalBody',
    component: CoverageAdjusterModalBody.
};

export const Default = (): JsX.Element I null => {
    const didshowModal = useRef(false);

    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: mockCoverageAdjusterApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading'):
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode ):
            return undefined as unknown as IInsuranceApp;
        },


    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null:


Default.storyName = 'Default'
Default.args = {
    isFullscreen: true,


const siwlInsuranceApp =
     ...mockCoverageAdjusterApp,
    coreProduct: {
          .mockCoverageAdjusterApp.coreProduct,
        subtype: ProductSubType.SIWL,
        name: 'TruStage Simplified Issue whole Life Insurance',
    },
    externalApp: {
         ...mockCoverageAdjusterApp.externalApp,
        productCode: '2021 SIWLALB',
        productName: 'TruStage Simplified Issue whole Life Insurance',
        productType: 'whole Life',
        contentAuthoring: {
            productName: 'Trustage Simplified Issue whole Life Insurance',
            productType: 'whole Life',
        },
    },
as IInsuranceApp;

const siwlQuote = {
    ...mockQuote,
    quote: {
         ..mockQuote.quote,
        productCode: '2021 SIWLALB',
        displayName: 'SIWL',
        productType: 'whole Life',
        productCategory: 'Simplified Issue whole Life',
        productDescription: 'Simplified Issue whole Life Insurance',
    },
as InsuranceAppQuoteResponse;

export const SIwL = (): JSX.Element I null =>
    const didshowModal = useRef(false);
    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: siwlInsuranceApp,
        getAppQuote: async () => siwlQuote,
        updateInsuranceAppSegment: async () => siwlInsuranceApp,
        setInsuranceAppResponse: () => {},
        incrementRefreshCounter: () => {},
    }};
    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


88o8 sIwL.storyName = 'sIWL Whole Life Insurance';
SIWL.args = {
    isFullscreen: true,


export const SIwLHeaderAndCoverageModal = (): JSX.Element => {
    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: siwlInsuranceApp,
getAppQuote: async () => siwlQuote,
        updateInsuranceAppSegment: async () => siwlInsuranceApp,
        setInsuranceAppResponse: () => {},
        incrementRefreshCounter: () => {},
    }};

    return(
        <TitleBarContext.Provider
            value={{
                handleGetTitleBarCopy:()=>({
                    contextCopy: getTitleBarHeader(siwlInsuranceApp),
                    descriptionCopy: getTitleBarDescription(siwlInsuranceApp),
                      ..getTitleBarValues(siwlInsuranceApp),
                }},
                handleSetTitleBarCopy:() => {},
                handleSetIsTitleBarInUse:() => {},
                isTitleBarInUse: true,
            }}>
<ScTitleBarContainer>
<TitleBar titleBarKey={TitleBarKeyEnum.APPLICATION_FLOW} getAppQuote={async () => siwlQuote} />
            </SCTitleBarContainer>
            <button type='button' onclick={() => showCoverageAdjusterModal?.()}>
                Open SIwWL Coverage Change modal
            </button>
        </TitleBarContext.Provider>
    ];


SIwLHeaderAndCoverageModal.storyName = 'sIwL Header and Coverage Modal'
SIwLHeaderAndCoverageModal.args = {
    isFullscreen: true,


const maxCoverageInsuranceApp = {
    . . .mockCoverageAdjusterApp,
    externalApp: {
         ..mockCoverageAdjusterApp.externalApp,
        coverageMaximumAmount: 60000,
        productMaxCoverageAmount: 100000,
    },


export const MaxCoverageIdentified = (): JSX.Element I null => {
    const didshowModal = useRef(false);

    const showCoverageAdjusterModal = useCoverageAdjusterModal({
        insuranceAppResponse: maxCoverageInsuranceApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading');
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode });
            return undefined as unknown as IInsuranceApp;
        },
    }};

    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


MaxCoverageIdentified.storyName = 'MaxCoverageIdentified'
MaxCoverageIdentified.args = {
    isFullscreen: true,


export const Loading = (): JsX.Element | null => {
    const didShowModal = useRef(false);

const showCoverageAdjusterModal = useCoverageAdjusterModal(
        insuranceAppResponse: mockCoverageAdjusterApp as unknown as any,
        getAppQuote: async () => mockQuote as unknown as any,
        setAppLoading:() => {
            console.log('set app loading');
        },
        updateInsuranceAppSegment: async (insuranceAppId, navRequest, mode) => {
            console.log('update insurance app segment', { insuranceAppId, navRequest, mode });
            return undefined as unknown as IInsuranceApp;
        },
    }};

    const modalRef = useRef(showCoverageAdjusterModal);
    modalRef.current = showCoverageAdjusterModal;

    useEffect(() => {
        if (!didshowModal.current){
            didshowModal.current = true;
            modalRef.current?.();
        }
    },[;

    return null;


Loading.storyName = 'Loading';
Loading.args = {
    isFullscreen: true,


```
<!-- CODESCAN_FILE_END -->

---

### 52. ‘DIxuI/src/components/atoms/CoverageAdjusterModal/CoverageAdjusterModalBody.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/CoverageAdjusterModal/CoverageAdjusterModalBody.tsx" type=".tsx" size="5694" lines="147" chars="5694" startLine="8931" endLine="9081" -->
  'tsx
import React, { useContext, useEffect, usestate } from 'react';
import { MoneyText } from 'commonui'
import { useTypedTranslation } from 'i18n';
import { formatMoney } from 'utils/formatters';
import  InsuranceAppQuoteResponse, ProductSubType, QuoteOption } from 'types/customTypes';
import { InsuranceAppContext } from 'contexts/InsuranceAppContext';
import { LoadingIcon } from 'components/atoms/LoadingIcon';
import
    findInitialQuoteOption,
    getValuesList,
    quoteResponseToAllowedValues,
    getFrequencyLabel,
    getProductText,
} from 'utils/adjustCoverageutils';
import {
    SCCoverageLimitLabel,
    SCDisclaimer,
    SCHeader,
    SCProductLabel,
    SCSummaryLabel,
    ScCoverageValue,
    SCMoneyIncrement,
} from './styles';

export const CoverageAdjusterModalBody = ({
    getAppQuote,
    setQuote,

    getAppQuote: (insuranceAppId: string) => Promise<InsuranceAppQuoteResponse>;
    setQuote: (quote: Quoteoption) => void;
): JsX.Element  null => {
    const { t  = useTypedTranslation();
    const { insuranceAppResponse } = useContext(InsuranceAppContext);
    const externalApp = insuranceAppResponse?.externalApp;
    const insuranceAppId = insuranceAppResponse?.insuranceAppId ?? -';
    const coreProduct = insuranceAppResponse?.coreProduct;
    const initialCoverageAmt = externalApp?.coverageAmount ?? ;
    const billingFreq = externalApp?.billingFreq;
    const coverageMaximumAmount = externalApp?.coverageMaximumAmount;
    const productMaxCoverageAmount = externalApp?.productMaxCoverageAmount;

const [allowedValuesList, setAllowedValuesList] = usestate<QuoteOption[]>([]);

    const loading = allowedValuesList.length === O;

const valuesList: number[] = billingFreq && allowedValuesList ? getValuesList(allowedValuesList, billingFreq) : [l;
let targetIndex = externalApp && allowedValuesList ? findInitialQuoteOption(allowedValuesList, externalApp) : O;
    if (targetIndex < 0)
        targetIndex = 0;
    }
    const targetQuote = allowedValuesList[targetIndex];

    const [selectedIndex, setSelectedIndex] = useState<number>():
    const currentIndex = selectedIndex ?? targetIndex;
    const coverageAmount =
        allowedValuesList[currentIndex]?.coverage ??
        (initialCoverageAmt <= 0 ? (targetQuote?.coverage ?? ) : initialCoverageAmt);

    useEffect(() => {
        if (!loading ll !externalApp) {
            return;

        const fetchUrl = async () => {
            const quoteResp = await getAppQuote(insuranceAppId);
            setAllowedValuesList(quoteResponseToAllowedValues(quoteResp, externalApp));
        };

        fetchUrl();
    }, [loading, externalApp, getAppQuote, insuranceAppIdj);

    useEffect(() => {
if (!externalApp ll !billingFreq ll !allowedValuesList ll allowedValuesList.length ===
            return;
        }

        setQuote(targetQuote);

        // eslint-disable-next-line react-hooks/exhaustive-deps
    },[allowedValuesList]);

    const handleInputChange = (name: string, index: number): void => {
        setSelectedIndex(index);
setQuote(allowedValuesList[index]);
    };

    if (!insuranceAppResponse ll !externalApp l !billingFreg) {
        return null;
    }

    const { productName, subHeaderProductName, labelProductName } = getProductText(
        coreProduct ?? undefined,
        externalApp
    ];
    const isSiwl = coreProduct?.subtype?.toLowerCase() === ProductSubType.SIwL;
const productLabel = t('COVERAGE_ADJUSTER_PRODUCT_INPUT_LABEL', { productName: labelProductName );

    let covSubHeaderText = t('COVERAGE_ADJUSTER_DESCRIPTION');
    if(issiwl){
        covSubHeaderText = t('COVERAGE_ADJUSTER_SIWL_DESCRIPTION', { subHeaderProductName });
    else if(
        coverageMaximumAmount &&
        productMaxCoverageAmount &&
        coverageMaximumAmount !== productMaxCoverageAmount
    ] {
        cOvSubHeaderText = t('COVERAGE_ADJUSTER_DESCRIPTION_MAX_AMOUNT', {
            subHeaderProductName,
            coverageMaximumAmount: formatMoney(coverageMaximumAmount),
            productMaxCoverageAmount: formatMoney(productMaxCoverageAmount),
        }];
    }

    const frequencyLabel = getFrequencyLabel(billingFreg);

    if(loading){
        return <LoadingIcon />;
    }
    return(
        >>
            <SCHeader>
                {t('COVERAGE_ADJUSTER_HEADER',{
                    initialCoverageAmount: formatMoney(initialCoverageAmt),
                    productName,
                }}}
            </SCHeader>
            <SCDisclaimer>{covSubHeaderText}</SCDisclaimer>
            <SCProductLabel>{productLabel}</SCProductLabel>
            <SCSummaryLabel>{frequencyLabel}</SCSummaryLabel>
            <SCMoneyIncrement
                id='tab-payment-slider-id'
                name='tab-payment-slider'
                label={frequencyLabel}
currentIndex={currentIndex}
                valuesList={valuesList}
                onChange={handleInputChange}

{currentIndex ===  && <SCCoverageLimitLabel>{t('COVERAGE_MINIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>}
            {currentIndex === valuesList.length - 1 && (
<SCCoverageLimitLabel>{t('COVERAGE_MAXIMUM_LIMIT_REACHED')}</SCCoverageLimitLabel>
            }}
            <SCSummaryLabel>Coverage</SCSummaryLabel>
            <scCoverageValue aria-live='polite' aria-atomic='true'>
                <MoneyText dollarValue={coverageAmount} showDecimals />
            </SCCoverageValue>
        >[>
    ];


```
<!-- CODESCAN_FILE_END -->

---

### 53. ‘DIxuI/src/components/atoms/CoverageAdjusterModal/styles.ts'

<!-- CODESCAN_FILE_START path="DIXUI/src/components/atoms/CoverageAdjusterModal/styles.ts" type=".ts" size="1276" lines="48" chars="1276" startLine="9087" endLine="9138" -->
  'ts
import { Theme } from 'commonui';
1 import { MoneyIncrement } from 'components/molecules/MoneyIncrement';
import styled from 'styled-components';

export const sCHeader = styled.h2
    ${Theme.getFontstyles('title3')}
    color: ${Theme.getColor('contrastBlack')};

    ${Theme.getMediaQuery(Theme.SM)} {
        ${Theme.getFontStyles('title4')}
    }

    margin-bottom: 24px;
`;

export const ScDisclaimer = styled.div'
    color: ${Theme.getColor('contrastGreyscaleo8')};
    ${Theme.getFontStyles('body2')}
    margin-bottom: 48px;
`;

export const scProductLabel = styled.div
    ${Theme.getFontstyles('body2')}
    color: ${Theme.getColor('contrastBlack')};


export const scSummaryLabel = styled.div
    ${Theme.getFontStyles('body2')}
    color: ${Theme.getColor('contrastGreyscaleo8');


o export const sCMoneyIncrement = styled(MoneyIncrement)
    margin: 12px 0 8px;


export const scCoverageValue = styled.div'
    ${Theme.getFontstyles('title4')}
    font-weight: 500;
    color: ${Theme.getColor('contrastBlack')};
    margin-bottom: 24px;
`;

export const ScCoverageLimitLabel = styled.div'
    ${Theme.getFontStyles('body2')}
    color: ${Theme.getColor('contrastGreyscaleo8');
    margin-bottom: 8px;


```
<!-- CODESCAN_FILE_END -->

---

### 54. ‘DIxuI/src/components/atoms/CoverageAdjusterModal/useCoverageAdjusterModal.tsx

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/CoverageAdjusterModal/useCoverageAdjusterModal.tsx" -->type=".tsx" size="4896" lines="119" chars="4896" startline="9144" endline="9266" -->
   'tsx
import React, { useContext } from 'react'
import
    IUseModalProps,
    useConfirmModal,
    LoanApplicationEntities as InsuranceAppEntities,
    DisplayMode,
    LoanApplicationEntities,
} from 'commonui';
import { quoteToDataFields } from 'utils/adjustCoverageUtils'
import { useTypedTranslation } from 'i18n';
import { CoverageAdjusterModalBody } from './CoverageAdjusterModalBody';
91571 import { InsuranceAppContext } from '../../../contexts/InsuranceAppContext'
import { IInsuranceApp, InsuranceAppQuoteResponse, Quoteoption } from'../../../types/customTypes';

export function useCoverageAdjusterModal({
    insuranceAppResponse: providedInsuranceAppResponse,
    getAppQuote,
    updateInsuranceAppSegment: updateInsuranceAppSegmentOverride,
    setInsuranceAppResponse: setInsuranceAppResponseOverride,
    setIsFormLoading = () => {},
    incrementRefreshCounter: incrementRefreshCounterOverride,

    insuranceAppResponse?: IInsuranceApp;
    getAppQuote: (insuranceAppId: string) => Promise<InsuranceAppQuoteResponse>;
    setAppLoading?: (appLoading: boolean) => void;
    updateInsuranceAppSegment?:(
        insuranceAppId: string,
        navRequest: LoanApplicationEntities.IApplicationCallPayload,
        mode: 'none'  'save',
        captchaRequired: boolean
     ) => Promise<IInsuranceApp>;
    setInsuranceAppResponse?: (app: IInsuranceApp) => void;
    setIsFormLoading?: (loading: boolean) => void;
    incrementRefreshCounter?: () => void;
}} {
    const insuranceCtx = useContext(InsuranceAppContext);
const insuranceAppResponse = providedInsuranceAppResponse ?? insuranceCtx.insuranceAppResponse:
const updateInsuranceAppSegment = updateInsuranceAppSegmentoverride ?? insuranceCtx.updateInsuranceAppSegment;
    const setInsuranceAppResponse = setInsuranceAppResponseOverride ??
const incrementRefreshCounter = incrementRefreshCounterOverride ?? insuranceCtx.incrementRefreshCounter;
    const showConfirmModal = useConfirmModal();
    const { t  = useTypedTranslation();
    if (!insuranceAppResponse){
        return undefined;
    }

    const onSubmit = (quote: Quoteoption) => {
        const {
            insuranceAppId,
            externalApp: { billingFreq },
            progress: { currentSection, currentSegment },
            segment: { captchaRequired },
         = insuranceAppResponse;

        const navRequest: InsuranceAppEntities.IApplicationCallPayload = {
            action: 'SeekToEnd',
            dataValues: quoteToDataFields(quote, billingFreq),
            currentSection,
            currentSegment,
        };
        if (!updateInsuranceAppSegment) {
            setIsFormLoading(false);
            return;
        }
        setIsFormLoading(true);
        updateInsuranceAppSegment(insuranceAppId, navRequest, 'save', captchaRequired)
             .then((res) => {
                setInsuranceAppResponse(res):
incrementRefreshCounter();
                setIsFormLoading(false);
            }]
             .catch((reason) => {
                // eslint-disable-next-line no-console
                console.error(reason);
                setIsFormLoading(false);
            }];
    };

    return async () => {
        let quote = {} as Quoteoption;
        const setQuote = (q: Quoteoption) => {
            quote = q;
        };

        const props: IUseModalProps = {
            ariaTitle: t('COVERAGE_ADJUSTER_MODAL_ARIA_TITLE'),
            title: t('COVERAGE_ADJUSTER_MODAL_TITLE'),
            body:(
<InsuranceAppContext.Provider value={ ..insurancectx, insuranceAppResponse }>
                    <CoverageAdjusterModalBody getAppQuote={getAppQuote} setQuote={setQuote} />
                </InsuranceAppContext.Provider>
            },
            modalwindowClassName: 'coverage-adjuster-modal',
            width: '375px',
            /**
* @todo fix this to allow for a cancel button - currently it updates even if you press the close button,
             * and the "Save and Continue" button is actually a cancel button.

            continueBtnDisabled: false,
            oncloseBtnClick:() => {},
            onclose:()=> {},
            stacked: true,
            cancelBtnText: t('GLOBAL_CANCEL'),
            continueBtnText: t('GLOBAL__SAVE_AND_CONTINUE'),
            onContinue: () => onSubmit(quote),
            onContinueBtnclick: () => onSubmit(quote),
            displayMode: DisplayMode.LIGHT,
        };
        try {
            const modal = await showConfirmModal(props);
            return modal;
         } catch(error){
            // eslint-disable-next-line no-console
            console.error(error);
        }
        return undefined;
    };


```
<!-- CODESCAN_FILE_END -->



### 55. ‘DIxuI/src/components/atoms/EditCoverageModal/__test__/EditCoverageModalBody.test.tsx'

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/EditCoverageModal/__test__/EditCoverageModalBody.test.tsx" type=".tsx" size="25584" lines="607" chars="25580" startLine="9272" endLine="9882" -->
   'tsx
import { beforeEach, describe, expect, it, vi } from 'vitest';
import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { EditCoverageModalBody } from '../EditCoverageModalBody';
import { IInsuranceApp, InsuranceAppQuoteResponse  from '../../../../types/customTypes';
import { TestProviders } from '../../../../tests/TestProviders';
import { InsuranceAppProvider } from '../../../../contexts/InsuranceAppContext';
import mockQuote from './mockQuote.json';
import mockQuoteNoRider from './mockQuoteNoRider.json';
import mockApp from './mockEditCoverage.json'

Element.prototype.scrollIntoView = vi.fn():

const getAppResponse = (): IInsuranceApp => {
    return JsoN.parse(JsoN.stringify(mockApp)).payload as IInsuranceApp;


const getQuoteResp = (): InsuranceAppQuoteResponse => {
    return JsoN.parse(JsoN.stringify(mockQuote)).payload as InsuranceAppQuoteResponse;


const getQuoteRespNoRider = (): InsuranceAppQuoteResponse => {
    return JsoN.parse(JsoN.stringify(mockQuoteNoRider)).payload as InsuranceAppQuoteResponse;


describe('EditCoverageModalBody',() => {
    beforeEach(() => {
        vi.clearAllMocks();
    }};

    describe('Loading state', () => {
        it('shows loading icon when quoteResp is undefined', () => {
render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={undefined} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            expect(screen.getByAltText('loading')).toBeInTheDocument();
        }];

        it('hides loading icon after data loads', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteRespNoRider()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>


            await vi.waitFor(() => {
                expect(screen.queryByAltText('loading')).not.toBeInTheDocument();
            }];
        }];

        it('remains in loading state when quoteResp is undefined', () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={undefined} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            expect(screen.getByAltText('loading')).toBeInTheDocument();
        }];
    }};

    describe('Table mode',() => {
        it('renders the title and disclaimer', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument();
            }];
            expect(screen.getByText('EDIT_COVERAGE_MODAL_DISCLAIMER')).toBeInTheDocument();
        }];

        it('renders a radio input for each coverage option', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument():
            }];

            // mockQuote has 96 monthly premiums (5000-100000)
            const radios = screen.getAllByRole('radio');
            expect(radios).toHaveLength(96);
        }];

        it('pre-selects the radio for the matching billing amount', async (() => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} />
                     </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument();
            }];

            const radios = screen.getAllByRole('radio');
            expect(radios[20]).toBeChecked();
            expect(radios[o]).not.toBeChecked();


        it('calls setQuote with the coverage option matching billingAmount', async () => {
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 25000, monthlyCost: 63.42 }));
            }];
        }];

it('falls back to first option when billingAmount does not match any quote', async ()
            const app = getAppResponse();
const appNoMatch = {
                 ..app.
externalApp: { ...app.externalApp, billingAmount: '$999.99'
            } as IInsuranceApp;
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoMatch}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 5ooo, monthlyCost: 15.71 ));
            }];
        }];

        it('calls setQuote with new option when a radio is clicked', async () =>
const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} />
                    </InsuranceAppProvider>
                 </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('EDIT_COVERAGE_MODAL_TITLE')).toBeInTheDocument():
            }];

            setQuote.mockclear();
            fireEvent.click(screen.getAllByRole('radio')[o]);

expect(setQuote).toHaveBeenCalledwith(expect.objectContaining({ coverage: 5oo0, monthlyCost: 15.71 }));
        }];

        it('renders coverage options from the provided quoteResp', async (() => {
            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteRespNoRider()} setQuote={vi.fn()} />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                const radios = screen.getAllByRole('radio');
                expect(radios.length).toBeGreaterThan(0);
            }];
        }];
    }};

    describe('Dropdown mode',() => {
        it('does not render table title or disclaimer', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteRespNoRider())
                             setQuote={vi.fn()}
                            displayMode='dropdown'
                        [>
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();


            expect(screen.queryByText('EDIT_COVERAGE_MODAL_TITLE')).not.toBeInTheDocument();
expect(screen.queryByText('EDIT_COVERAGE_MODAL_DISCLAIMER')).not.toBeInTheDocument():
        }];

        it('shows the payment amount and label for the selected coverage', async () => {
            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$63.42')).toBeInTheDocument();
            }];
expect(screen.getAllByText('FINAL_RATE__PAYMENT_HEADER(frequency=Monthly)').length).toBeGreaterThanOrEqual(
                ;
            };
        }];

        it('shows correct payment amount for quarterly billing frequency', async () => {
            const app = getAppResponse();
            const quarterlyApp = {
                 ..app.
                externalApp: {
..app.externalApp
                    billingFreq: 'Quarterly',
                    billingAmount: '$999.99',
                },
            as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={quarterlyApp}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteRespNoRider()}
                            setQuote={vi.fn()}
                            displayMode='dropdown'
                        [>
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$47.13')).toBeInTheDocument();
            }];
        }];

it('calls setQuote and updates the payment when a new coverage is selected in the Combobox', async () => {
            const setQuote = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={setQuote} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            }];

const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i }) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$5,0oo.0o' });
fireEvent.click(option);

expect(setQuote).toHaveBeenLastCalledwith(expect.objectContaining({ coverage: 5oo0, monthlyCost: 15.71 }));

            await vi.waitFor(() => {
                expect(screen.getByText('$15.71')).toBeInTheDocument();
            }];
        }];
    }};

    describe('Rider handling', () => {
        it('renders rider section heading in dropdown mode', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            }];
        }];

it('calls setRiderSelections with undefined when no prior rider coverage exists', async
            const app = getAppResponse();
            const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp())
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        [>
                     </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(setRiderSelections).toHaveBeenCalledwith({ ISRDADB24: undefined });
            }];
        }];

it('calls setRiderSelections with pre-existing rider coverage from externalApp', async
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp())
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        [>
</InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(setRiderSelections).toHaveBeenCalledwith({ ISRDADB24: 36000 });
            }];
        }];

        it('shows rider payment amount when a rider coverage is pre-selected', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('$4.68')).toBeInTheDocument();
            }];
        }];

it('calls setRiderSelections and updates payment when a rider option is selected in theCombobox', async () => {
            vi.useRealTimers();
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;
            const setRiderSelections = vi.fn();

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
                        <EditCoverageModalBody
                            quoteResp={getQuoteResp()}
                            setQuote={vi.fn()}
                            setRiderSelections={setRiderSelections}
                            displayMode='dropdown'
                        [>
</InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            }];

            setRiderSelections.mockClear();

const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]):

            const option = await screen.findByRole('option', { name: '$25,0o0.0o' });
            fireEvent.click(option):

            await vi.waitFor(() => {
expect(setRiderSelections).toHaveBeenCalledwith(expect.objectContaining(ISRDADB24: 25000 {));
            }];
            await vi.waitFor(() => {
                expect(screen.getByText('$3.25')).toBeInTheDocument();
            }];
          15000);
    }};

    describe('Coverage exceeded error banner', () => {
it('does not show error banner when rider coverage is within 3x selected base', async
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            }];

expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument():
        }];

        it('does not show error banner when only base coverage is changed', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            }];

// Change base coverage to 76ooo - should NoT show banner since only rider is restricted
const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i }) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$76,oo0.0o' );
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument();
            }];
        }];

it('shows error banner when rider coverage exceeds 3x selected base coverage', async ()
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            }];

            // Base coverage is 25000, 3x = 75000. Select rider coverage > 75000.
const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

            const option = await screen.findByRole('option', { name: '$76,0o0.0o' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            }];
        {, 15000);

it('does not show error banner when rider option within 3x is selected from dropdown',async () => {
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
<TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            }];

            // Select rider within 3x base (25000*3=75000)
const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

            const option = await screen.findByRole('option', { name: '$25,000.0o' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument();
            }];
        {, 15000);

it('shows error banner when base is lowered making existing rider exceed 3x', async ()
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            }];

            // Pre-existing rider coverage is 36000. Lower base to 11000 so 3x=33000 < 36000.
const toggleBtn = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i ) [o];
            fireEvent.click(toggleBtn);

            const option = await screen.findByRole('option', { name: '$11,oo0.00o' );
            fireEvent.click(option);

            await vi.waitFor(() => {
                expect(screen.getByTestId('coverage-exceeded-error-
            }];
        }];

        it('shows heading and message text in the error banner', async () => {
            const app = getAppResponse();
const appNoRider = { ...app, externalApp: { ...app.externalApp, riders: [] } } as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>


            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();


            const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]):

            const option = await screen.findByRole('option', { name: '$76,oo0.0o' );
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            }];
expect(screen.getByText('EDIT_COVERAGE_MODAL_COVERAGE_EXCEEDED_HEADING')).toBeInTheDocument();
expect(screen.getByText('EDIT_COVERAGE_MODAL_COVERAGE_EXCEEDED_ERROR')).toBeInTheDocument();
        {, 15000);
    }};

    describe('ADB rider disable Save button', () => {
        it('disables save when ADB rider coverage exceeds 3x selected base', async () =>
            const app = getAppResponse();
const appNoRider = {
                 ...app.
                externalApp: { ...app.externalApp, riders: [] ,
            as IInsuranceApp;

            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp={appNoRider}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Accidental Death Benefit')).toBeInTheDocument();
            }];

const toggleBtns = screen.getAllByRole('button', { name: /toggle.*dropdown.*menu/i
            fireEvent.click(toggleBtns[1]);

const option = await screen.findByRole('option', { name: '$76,oo0.0o' });
            fireEvent.click(option);

            await vi.waitFor(() => {
expect(screen.getByTestId('coverage-exceeded-error-banner')).toBeInTheDocument();
            }];
        {, 15000);

        it('does not disable save when rider coverage is within 3x', async () => {
            render(
                <TestProviders>
                    <InsuranceAppProvider initialInsuranceApp=getAppResponse()}>
<EditCoverageModalBody quoteResp={getQuoteResp()} setQuote={vi.fn()} displayMode='dropdown' />
                    </InsuranceAppProvider>
                </TestProviders>
            };

            await vi.waitFor(() => {
                expect(screen.getByText('Life Insurance')).toBeInTheDocument();
            }];

expect(screen.queryByTestId('coverage-exceeded-error-banner')).not.toBeInTheDocument():
        }];
    }};


```
<!-- CODESCAN_FILE_END -->

---

### 56. ‘DIxuI/src/components/atoms/EditCoverageModal/__test__/mockEditCoverage.json

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/EditCoverageModal/__test__/mockEditCoverage.json" type=".json" size="11720" lines="288" chars="11716" startLine="9888" endLine="10179" -->
   "json

    "result": {
        "code": O,
        "message": "Success",
"apiVer":"1.0.0",
        "correlationId":"bab7a5a1-46e8-412e-b083-8a6a3493a881",
        "errors": []
    },
    "payload": {
        "consumerId": null,
        "memberNumber": null,
        "insuranceAppVersion": 1,
        "complete": false,
        "submittedDate": null,
        "insuranceAppId":"DF6B0DA0-64D0-47A9-ABF2-B47D932AE8A3",
        "coreProduct": {
            "name": "TruStage Simplified Issue Term",
            "version": 15,
            "category": "Trustage",
            "type": "life",
            "subtype": "whole",
            "productTemplateId":"7F555142-BB71-4147-AB7D-75D832E9ADC8",
            "pr0ductId":"AA751FE8-C1CA-4912-A1FC-89C7F6337183",
            "tenantId": "F46C1637-5161-4FBA-A799-88C348A3DD25"
        },
        "insuranceForm": {
"formId":"78367CFD-9134-4CEF-86C2-FEEC18F83A17"
            "formName": "25-03-27:1724 TruStage TAwL 2.0 Insurance Form Template",
            "formVersion": 19,
            "formTemplateType": "DIX-DTC"
        },
        "recordstate": "In Progress",
        "createdDate":"2025-06-02T15:36:07.776Z",
        "lastUpdated": "2025-06-02T15:37:54.170Z",
        "forwardEnabled": false,
        "backEnabled": true,
        "segment": {
            "segmentCode": "SEGMENT-FINAL-RATE",
            "segmentTitle": "Final Rate",
            "navigationTitle": "Final Rate",
            "segmentSubTitle": "",
            "arialabel": "",
            "helpText": "",
            "progressItemCode": "PROGRESS-PERSONAL-INFO",
            "isComplete": false,
            "presentationorder": 6,
            "hidden": false,
            "required": false,
            "prefilled": false,
            "prefillsource": "",
            "exposition": [],
            "fieldGroups":[
                {
                     "groupCode": "GROUP-FINAL-RATE",
                     "groupTitle": "we've put together your best offer- check it out!",
                    "groupType": "basic",
                    "presentationorder": 1,
                    "hidden": false,
                    "required": false,
                    "exposition":[].
                    "dataFields":[]
                },
                {
                    "groupCode": "GROUP-SUBMIT-FINAL-RATE",
                     "groupTitle": "",
                    "groupSubTitle": "",
                     "groupType": "progress",
                    "ariaLabel": "",
                    "helpText": "",
                    "isComplete": false,
                    "presentationorder": 2,
                    "hidden": false,
                    "disabled": false,
                    "required": false,
                    "dataFields":[
                        {
                             "fieldCode": "FIELD-SUBMIT-FINAL-RATE",
                             "fieldLabel": "",
                             "arialabel": "",
                             "helpText": "",
                             "placeholder": "",
                             "presentationorder": 1,
                             "hidden": false,
                             "usage": "progress",
                             "disabled": false,
                             "required": false,
                             "fieldType": "single-select",
                             "maxLength": 30,
                             "default": "",
                             "value": "",
                             "options":[
                                 {
                                     "order": 1,
                                     "label": "BACK",
                                     "value": "back",
                                     "hidden": false,
                                     "disabled": false
                                 },
                                 {
                                     "order": 2,
                                     "label": "CONTINUE",
                                     "value": "save",
                                     "hidden": false,
                                     "disabled": false
                                 }
                             ],
                              exposition":[]
                        }
                    ]
                }
            ],
            "fieldGroupCount": 2,
            "sectionNumber": 1,
            "segmentNumber": 6,
            "visited": true
        },
        "progress": {
            "sectionsCount": 3,
            "sectionsComplete": O,
            "sectionsRequired": 3,
            "segmentsCount": 13,
            "segmentsComplete": 5,
            "segmentsRequired": 3,
            "currentSection": 1,
            "currentSegment": 6,
            "currentSegmentCode": "SEGMENT-FINAL-RATE",
            "currentProgItemCode": "PROGRESS-PERSONAL-INFO",
            "progressItemList":[
                {
                    "progressItemTitle": "Personal Information",
                    "ariaLabel": "",
                    "progressItemCode": "PROGRESS-PERSONAL-INFO",
                    "isComplete": false,
                    "active": true,
                    "display": true,
                    "progressSegmentCount": 6,
                    "progressSegmentsComplete": 5,
                    "sectionNumber": 1,
                    "startTimestamp": "2025-06-02T15:36:07.687+00:00",
                    "segmentNumber": 1,
                    "segments":[
                        {
                             "segmentNumber": 1,
                             "navigationTitle": "Personal Information",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 2,
                             "navigationTitle": "Additional Information",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 3,
                             "navigationTitle": "Health Questions",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 4,
                             "navigationTitle": "Health Questions Continued",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 5,
                             "navigationTitle": "Name Beneficiaries",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 6,
                             "navigationTitle": "Final Rate",
                             "isComplete": false,
                             "active": true
                        }
                    ]
                },
                {
                    "progressItemTitle":"Payment",
                    "ariaLabel": "",
                    "progressItemCode": "PROGRESS-PAYMENT-INFO",
                    "isComplete": false,
                    "active": false,
                    "display": true,
                    "progressSegmentCount": 3,
                    "progressSegmentsComplete": 0,
                    "sectionNumber": 2,
                    "segments":[]
                },
                {
                    "progressItemTitle": "Review & Submit",
                    "ariaLabel": "",
                    "progressItemCode": "PROGRESS-REVIEW-AND-SUBMIT",
                    "isComplete": false,
                    "active": false,
                    "display": true,
                    "progressSegmentCount": 3,
                    "progressSegmentsComplete": 0,
                    "sectionNumber": 3,
                     "segments":[]
                }
            ]
        },
        "externalApp": {
            "appId":"7195c9a2-1269-423a-afb9-c20253d94503",
            "policyNumber":"Lc0248534",
            "appstatus": "InProgress",
            "appSubstatus": "InProgress",
            "underwritingstatus":"Approved",
            "billingstatus":"Incomplete",
            "insuredstatus": "Approved",
            "underwritingclassNotification": false,
            "underwritingClass": "Standard Non-Tobacco",
            "startAppUnderwritingClass": "Standard Non-Tobacco",
            "finalRatesSectionNumber": 1,
            "finalRatesSegmentNumber": 6,
            "coverageAmount": 25000,
            "productMaxCoverageAmount": 100000,
            "coverageMaximumAmount": 100000,
            "billingAmount":"$63.42",
            "billingFreq": "Monthly",
            "riders":[

                    "code": "ISRDADB24",
                    "name": "Accidental Death Benefit",
                    "coverageAmount": 36000,
                     "premiumAmount": "$4.68"
                }
            ],
            "insuredFirstName": "Samson",
            "insuredLastName": "Washington",
            "insuredFullName": "Samson Washington",
            "productCode": "2016 SITERM80",
            "productName": "TruStage Simplified Issue Term",
            "productType": "Whole Life",
            "urlsuccessRedirect": "https://trustage.com",
            "urlDeclineRedirect": "https://trustage.com/cancel-application",
            "urlstartover": "https://www.trustage.com",
            "urlSource": "https://www.trustage.com",
            "urlCancel": "https://www.trustage.com/cancel-application",
            "urlPrescriptionDecline": "https://trustage.com/cancel-application",
            "phoneHeader": "833-374-1549",
            "phoneContact": "833-492-1398",
            "phoneConfirm": "833-492-1397",
            "phoneDecline":"833-492-1399",
            "beneficiaries":[
                {
                    "name": {
                         "firstName": "Doug",
                         "lastName": "Smith"
                    },
                     'relationship": "CHILD"
                }
            ],
            "banners":[]
        },
         "googleAnalyticsData": {
            "id": "7195c9a2-1269-423a-afb9-c20253d94503",
            "eAppId":"DF6B0DA0-64D0-47A9-ABF2-B47D932AE8A38",
            "correlationId":"bab7a5a1-46e8-412e-b083-8a6a3493a881",
            "appSubstatus":"InProgress",
            "insuredstatus": "Approved",
            "productCode": "2016 SITERM80",
            "coverageAmount":"25000",
            "premiumAmount": "63.42",
            "paymentFreq": "Monthly",
            "paymentMethod": "",
            "gender": "Male",
            "state": "IL",
            "issueAge": "40",
            "policyNumber": "MC0248534",
            "policystatus": "InProgress",
            "addressLine1": "1443 COVE DR",
            "city": "PROSPECT HTS",
            "zip":"60070-1908",
            "email": "mister@gmail.com",
            "firstName": "Samson",
            "lastName": "Washington",
            "phone": "(239) 323-1212",
            "date0fBirth": "1984-10-14"
        },
        "sessionId": "6cd85e42-471b-4014-9d51-2b29691fa4a9",
        "lastFourSSN": "5335"
    }


```
<!-- CODESCAN_FILE_END -->

---

### 57. ‘DIxUI/src/components/atoms/EditCoverageModal/__test__/mockEditCoverageNoRider.json'

<!-- CODESCAN_FILE_START path="DIxuI/src/components/atoms/EditCoverageModal/__test__/mockEditCoverageNoRider.json" type=".json" size="11477" lines="281" chars="11473" startLine="10185" endLine="10469" -->
   'json

    "result": {
        "code": O,
        "message": "Success",
        "apiVer": "1.0.0",
        "c0rrelationId": "bab7a5a1-46e8-412e-b083-8a6a3493a881",
        "errors":[]
    },
    "payload": {
        "consumerId": null,
        "memberNumber": null,
        "insuranceAppVersion": 1,
        "complete": false,
        "submittedDate": null,
        "insuranceAppId":"DF6B0DA0-64D0-47A9-ABF2-B47D932AE8A3",
        "coreProduct": {
            "name": "TruStage? Simplified Issue Term",
            "version": 15,
            "category": "Trustage",
            "type": "Life",
            "subtype": "whole",
            "pr0ductTemplateId":"7F555142-BB71-4147-AB7D-75D832E9ADC8",
            "pr0ductId":"AA751FE8-C1CA-4912-A1FC-89C7F6337183",
            "tenantId":"F46C1637-5161-4FBA-A799-88C348A3DD25"
        },
        "insuranceForm": {
            "formId": "78367CFD-9134-4CEF-86C2-FEEC18F83A17",
"formName": "25-03-27:1724 TruStage TAWL 2.0 Insurance Form Template"
            "formVersion": 19,
            "formTemplateType": "DIX-DTC"
        },
        "recordstate": "In Progress",
        "createdDate": "2025-06-02T15:36:07.776Z",
        "lastUpdated": "2025-06-02T15:37:54.170Z",
        "forwardEnabled": false,
        "backEnabled": true,
        "segment": {
            "segmentCode": "SEGMENT-FINAL-RATE",
            "segmentTitle": "Final Rate",
            "navigationTitle": "Final Rate",
            "segmentSubTitle": "",
            "arialabel": "",
            "helpText": "",
            "progressItemCode": "PROGRESS-PERSONAL-INFO",
            "isComplete": false,
            "presentationorder": 6,
            "hidden": false,
            "required": false,
            "prefilled": false,
            "prefillsource": "",
            "exposition":[],
            "fieldGroups":[
                {
                    "groupCode": "GROUP-FINAL-RATE",
                     "groupTitle": "We've put together your best offer- check it out!",
                     "groupType": "basic",
                    "presentationorder": 1,
                    "hidden": false,
                    "required": false,
                    "exposition": [].
                    "dataFields":[]
                },
                {
                    "groupCode": "GROUP-SUBMIT-FINAL-RATE",
                     "groupTitle": "",
                     "groupSubTitle": "",
                    "grouptype": "progress",
                    "ariaLabel": "",
                    "helpText": "",
                    "isComplete": false,
                    "presentationorder": 2,
                    "hidden": false,
                    "disabled": false,
                    "required": false,
                    "dataFields":[
                        {
                             "fieldCode": "FIELD-SUBMIT-FINAL-RATE",
                             "fieldLabel": "",
                             "ariaLabel": "",
                             "helpText": "",
                             "placeholder": "",
                             "presentationorder": 1,
                             "hidden": false,
                             "usage": "progress",
                             "disabled": false,
                             "required": false,
                             "fieldType": "single-select",
                             "maxLength": 30,
                             "default":"",
                             "value": "",
                             "options":[
                                 {
                                     "order": 1,
                                     "label":"BACK",
                                     "value": "back",
                                     "hidden": false,
                                     "disabled": false
                                 },
                                 {
                                     "order": 2,
                                     "label": "CONTINUE",
                                     "value": "save",
                                     "hidden": false,
                                     "disabled": false
                                 }
                             ],
                             "exposition": []
                        }
                    ]
                }
            ],
            "fieldGroupCount": 2,
            "sectionNumber": 1,
            "segmentNumber": 6,
            "visited": true
        },
        "progress": {
            "sectionsCount": 3,
            "sectionsComplete": O,
            "sectionsRequired": 3,
            "segmentsCount": 13,
            "segmentsComplete": 5,
            "segmentsRequired": 3,
            "currentSection": 1,
            "currentSegment": 6,
            "currentSegmentCode": "SEGMENT-FINAL-RATE",
            "currentProgItemCode": "PROGRESS-PERSONAL-INFO",
            "progressItemList":[
                {
                    "progressItemTitle": "Personal Information",
                    "arialabel":"",
                    "progressItemCode": "PROGRESS-PERSONAL-INFO",
                    "isComplete": false,
                    "active": true,
                    "display": true,
                    "progressSegmentCount": 6,
                    "progressSegmentsComplete": 5,
                    "sectionNumber": 1,
                    "startTimestamp": "2025-06-02T15:36:07.687+00:00",
                    "segmentNumber": 1,
                    "segments":[
                        {
                             "segmentNumber": 1,
                             "navigationTitle": "Personal Information",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 2,
                             "navigationTitle": "Additional Information",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 3,
                             "navigationTitle": "Health Questions",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 4,
                             "navigationTitle": "Health Questions Continued",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 5,
                             "navigationTitle": "Name Beneficiaries",
                             "isComplete": true,
                             "active": false
                        },
                        {
                             "segmentNumber": 6,
                             "navigationTitle": "Final Rate",
                             "isComplete": false,
                             "active": true
                        }
                    ]
                },
                {
                     "progressItemTitle":"Payment",
                    "ariaLabel": "",
                    "progressItemCode": "PROGRESS-PAYMENT-INFO",
                    "isComplete": false,
                    "active": false,
                    "display": true,
                    "progressSegmentCount": 3,
                    "progressSegmentsComplete": 0,
                    "sectionNumber": 2,
                     "segments":[]
                },
                {
                    "progressItemTitle": "Review & Submit",
                    "ariaLabel": "",
                    "progressItemCode": "PROGRESS-REVIEW-AND-SUBMIT",
                    "isComplete": false,
                    "active": false,
                    "display": true,
                    "progressSegmentCount": 3,
                    "progressSegmentsComplete": 0,
                    "sectionNumber": 3,
                     "segments":[]
                }
            ]
        },
        "externalApp": {
            "appId":"7195c9a2-1269-423a-afb9-c20253d94503",
            "policyNumber": "Lc0248534",
            "appstatus":"InProgress",
            "appSubstatus":"InProgress",
            "underwritingstatus": "Approved",
            "billingStatus": "Incomplete",
            "insuredstatus": "Approved",
            "underwritingclassNotification": false,
            "underwritingClass": "Standard Non-Tobacco",
            "startAppUnderwritingClass": "Standard Non-Tobacco",
            "finalRatesSectionNumber": 1,
            "finalRatesSegmentNumber": 6,
            "coverageAmount": 25000,
            "productMaxCoverageAmount": 100000,
            "coverageMaximumAmount": 100000,
            "billingAmount": "$63.42",
            "billingFreq": "Monthly",
            "riders": [],
            "insuredFirstName": "Samson",
            "insuredLastName": "Washington",
            "insuredFullName": "Samson Washington",
            "productCode": "2016 SITERM80",
            "productName": "TruStage? Simplified Issue Term",
            "productType": "whole Life",
            "urlsuccessRedirect": "https://trustage.com",
            "urlDeclineRedirect":"https://trustage.com/cancel-application",
            "urlstartover": "https://www.trustage.com",
            "urlsource": "https://www.trustage.com",
            "urlCancel":"https://www.trustage.com/cancel-application",
            "urlPrescriptionDecline": "https://trustage.com/cancel-application",
            "phoneHeader": "833-374-1549",
            "phoneContact":"833-492-1398",
            "phoneConfirm":"833-492-1397",
            "phoneDecline": "833-492-1399",
            "beneficiaries":[
                {
                     "name": {
                         "firstName": "Doug",
                         "lastName": "Smith"
                    },
                     "relationship": "CHILD"
                }
            ],
             "banners":[]
        },
         "googleAnalyticsData": {
            "id":"7195c9a2-1269-423a-afb9-c20253d94503",
            "eAppId":"DF6B0DA0-64D0-47A9-ABF2-B47D932AE8A38",
            "correlationId": "bab7a5a1-46e8-412e-b083-8a6a3493a881",
            "appSubstatus": "InProgress",
            "insuredstatus": "Approved",
            "productCode": "2016 SITERM80",
            "coverageAmount": "25000",
            "premiumAmount": "63.42",
            "paymentFreq":"Monthly",
            "paymentMethod": "",
            "gender": "Male",
            "state": "IL",
            "issueAge": "40",
            "policyNumber":"MC0248534",
            "policystatus":"InProgress",
            "addressLine1": "1443 COVE DR",
            "city": "PROSPECT HTS",
            "zip":"60070-1908",
            "email": "mister@gmail.com",
            "firstName": "Samson",
            "lastName": "Washington",
            "phone": "(239) 323-1212",
            "date0fBirth": "1984-10-14"
        },
        "sessionId": "6cd85e42-471b-4014-9d51-2b29691fa4a9",
        "lastFourSSN": "5335"
    }