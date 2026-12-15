、、'markdown
# Insurance Application (IA)

[![Build Status] (https://dev.azure.com/cunamutual/CXU/_apis/build/status%2FFICuS%20eApp%2FInsuranceApp%20-%20Security%20and%20Quality?branchName=develop)](https://dev.azure.com/cunamutual/Cxu/_build/latest?definitionId=27055&branchName=develop&label=Security%20And%20Quality)[![Coverage](https://sonarcloud.io/api/project_badges/measure?project=cunamutual_InsuranceApp&metric=coverage&token=e024d39e63c4728a7deefe24c596ab07f41a1477)] -(https://sonarcloud.io/summary/new_code?id=cunamutual_InsuranceApp) [![Code Smells] (https://sonarcloud.io/api/project_badges/measure?project=cunamutual_InsuranceApp&metric=code_smells&token=e024d39e63c4728a7deefe24c596ab07f41a1477)](https://sonarcloud.io/summary/new_code?id=cunamutual_InsuranceApp) [![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=cunamutual_InsuranceApp&metric=alert_status&token=e024d39e63c4728a7deefe24c596ab07f41a1477)](https://sonarcloud.io/summary/new_code?id=cunamutual_InsuranceApp) [![Duplicated Lines (%)](https://sonarcloud.io/api/project_badges/measure?project=cunamutual_InsuranceApp&metric=duplicated_lines_density&token=e024d39e63c4728a7deefe24c596abo7f41a1477)](https://sonarcloud.io/summary/new_code?id=cunamutual_InsuranceApp)[![BoardStatusj(https://dev.azure.com/cunamutual/69c3faaa-601b-4ecb-827b-41c157c51ca1/397f0e03-26ad-457c-b1d5-4e9a215c41de/_apis/work/b0ardbadge/53459483-a63c-4a3b-83cf-5ea686a2ab9a?column0ptions=1&label=Team%20Chimera%20Backlog)J(https://dev.azure.com/cunamutual/69c3faaa-601b-4ecb-827b-41c157c51ca1/_boards/board/t/397f0e03-26ad-457c-b1d5-4e9a215c41de/Backlog%20items/)

## Release History

I Version I Release Notes

I 1.3.0 I Added 'agent' routes for managing insurance product applications.
I 1.2.0 I Added support for externally Starting and Insurance Application (returns a redirectURL to complete the application).
I 1.0.0  l Initial release of Insurance Application service. Provides basic service endpoints

## Overview

This micro-service orchestrates (manages) the data collection flow for insurance productapplication information from front-end web applications.

By default, 'agent' routes ('/v1/agent/...') require an Authorization header in the request withan Access token (JwT) created by the FIcus Token Management micro-service, used to identify theauthenticated agent. Typically the access token is acquired by the web application from a cookieincluded in the browser request redirected from a SAML 2.0 Acs request to the FIcus IdentityManagement micro-service.

For testing purposes, if the EXCLUDE_AGENT_ROUTES_FROM_AUTHORIZATION environment variable is setto true, Authorization header can be omitted and optional URl query parameters can be includedin the requests ('?agent=nnnnn&org=nnnnnnnn' to specify the agent ID (5-digit agent number) andthe partner organization contract number (8-character contract number, usually all numericdigits).

Note that the 'agent' routes cannot be used to access Direct-To-Consumer (DTc) applicationscreated directly by customers and requiring a "session" ID. Also, agents can only openapplications for the same partner organization contract number and must be licensed in the statethat the application was started in.

---

#### To Do

1o79 - reflexive questions
- error checking
database cleanup
- data field codes cleanup (in app and form)
- unit tests
- automation tests
- clean up event handling

## Switching the Demo release between Demo IPA and IPA Eo1

when queuing the [build and release pipelinel(./pipelines/buildAndRelease.yml), select **ReleaseDemo to IPA E01**
('releaseToEo1') to use the [Eo1 variable template](./pipelines/templates/variables/e01.yaml).The app still deploys
to **Ficus eApp Demo** and keeps the Demo APIM URL. The deploy and smoke-test stages are labeled'e01'.

The switch defaults to off, so automatic runs use Demo IPA. To switch back, queue a new run withthe option unchecked.
After deployment, call the Insurance App's '/ficusapi/insurance-app-service/v1/info' endpointand check that
'insuranceProviderAdapterService’ reports
'https://ficusdemo1aks.cunamutual.com/ficusapi/insurance-provider-adapter-eo1-service' for Eo1.

# Getting Started

This project requires a '.env' file. Here is the current contents of that file in the 'dev'environment:

'yaml
#
11o4 # To run a scaffolded ResT microservice in the local environment:
#
# 1) Copy or rename this file to .env
# 2) Edit the DB_USER and DB_PWD fields beloW.
# 3) Start the app using "npm run start"
#

# Operating Mode:
# [ mock,local, dev, qa, prod ]
NODE_ENV=local

# Enables or disables credit card payment options and iframe endpoint
CREDIT_CARD_PAYMENT_ENABLED=true

# Instrumentation key to send logs to Application Insights from the logging infrastructure
#
# AIS-CMFG-Do2-DLX-APP instance of Application Insights running int the dev environment
APPINSIGHTS_INSTRUMENTATIONKEY=32fa92c6-8c57-4864-b9d9-eb0fd71e9f1a

SERVICE_NAME=insurance-app


# Log Level
# [ debug, verbose, info, warn, error ]
LOG_LEVEL=debug

# Node.js server configuration
PORT=5000

# Route - base path used for routing service endpoints
BASE_PATH="/ficusapi/insurance-app-service"

# Database

DB_SERVER=sql-cmfg-do1-ficus.database.windows.net

DB_NAME=ficus_insurance_apps
DB_POOL_MIN=5
DB_P00L_MAX=10
DB_LOG=true


# DLX Product Mgmt Host name.
#
DLX_PRODUCT_MGMT_API_HOST="https://ficusdev1aks.cunamutual.com"
DLX_PRODUCT_MGMT_API_BASE_PATH="/ficusapi/product-management-service/v1"

# SN Tokenization Host name.
#
DLX_ENCRYPTION_API_HOST="https://ficusdev1aks.cunamutual.com"
DLX_ENCRYPTION_API_BASE_PATH="/ficusapi/tokenization-service/v1"

# DLX Tenant Host name.
# ===
DLX_TENANT_API_HOST="https://ficusdev1aks.cunamutual.com"
DLX_TENANT_API_BASE_PATH="/ficusapi/tenant-service/v1"


# Form Management (Loan Mgmt) Host name.
# ===
DLX_LOAN_MGMT_API_HOST="https://ficusdev1aks.cunamutual.com"
DLX_LOAN_MGMT_API_BASE_PATH="/ficusapi/loan-management-service/v1"

# DLX USPS Host name.

DLX_USPS_API_HoST="https://ficusdev1aks.cunamutual.com"
DLX_USPS_API_BASE_PATH="/ficusapi/usps-service/v1"

# FIcus Payments service configurations.
# ======
FICUS_PAYMENTS_API_HOST="https://ficusdev1aks.cunamutual.com"
FICUS_PAYMENTS_API_BASE_PATH="/ficusapi/payments-service/v1"
FICUS_BOOKING_EXAMPLE_CHASE_FORM_NAME="TruStage_FICUS_Booking_Example_1"

# Insurance Provider Adapter service
# ===:
IPA_API_HosT="https://ficusdev1aks.cunamutual.com"
IPA_API_BASE_PATH="/ficusapi/insurance-provider-adapter-service"
ENABLE_MOCK_IPA=false
M0CK_IPA_URL="http://localhost:3000"

# Agent License Integration
# ===
AGENT_TOKEN_API_HOST="https://dev-apimanager.trustage.com"
AGENT_TOKEN_API_BASE_PATH="/openid-connect-authorization/token/V1/as/token.oauth2"
AGENT_TOKEN_SERVICE_ACCOUNT="SA-FICUS-D"
AGENT_LIC_URL="https://dev-apimanager.trustage.com/LICRetrievalServiceREsT/V1/validatelicensing"

# Event Hub - Entity State

EH_ENTITY_STATE_ENDPOINT=eh-Cmfg-dO1-ficus.servicebus.windowS.net
EH_ENTITY_STATE_NAME=entity-state-eventhub

# Setting for Key Vault
#
KEY_VAULT_NAME="kV-Cmfg-dO1-ficus"


# Service bus settings

SERVICE_BUS_NAMESPACE = sb-cmfg-dO1-ficus
ENTITY_STATE_TOPIC_NAME="entity-state-topic"
ENTITY_STATE_SUBSCRIPTION_NAME="entitystate-insuranceapp"



NODE_TLS_REJECT_UNAUTHORIZED=0
INTERNAL_JWT_PUBLIC_KEY=-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9wOBAQEFAAOCAQ8AMIIBCgKCAQEAvPUgBssAa8xXfxZgA7x8\nPJHTu5XDE7c+iiaAbNwUokFsSuk3nOxBvZtULi1TDLEZDN24SAfoaK08FTLk0cI0\nvBYXII3TfBX991e92N9iNzEJAu2eZ0gV6P2GKoty9Vb0WwMzL2QUArT31AUzYvcgInqG5Jf774MF8ndBexhdg39sjqd+JVcmJ11vom5wg7bFabc2vPn4n065vrhZWw0KQwnu2fq1ynzwkGtY+Qqek+CT7toy+Z11JmzrDezMI85RKNirYT9l+oQMRkpIswtYpuAIni6JRTY1wqEshH7NhbMNtdKFf1ZglXZPLe76LanApjYw6RvL1tJgEd1XbeGHc7b7z\n8wIDAQAB\n-----END PUBLIC KEY-----\n

# Setting for Token Validation
# ===
# Uncomment the next line to disable cert validation if you do not have a NoDE_EXTRA_CA_CERTSenvironment var set
# to point to the cuNA public keys in a file cunaca.pem. Must be done in the shell, not this.env file.
# Get the latest cunaca.pem file from the /certs folder in the Tools repository.
# NODE_TLS_REJECT_UNAUTHORIZED=O
TOKEN_MANAGEMENT_SERVICE_URL=https://ficusdev1aks.cunamutual.com/ficusapi/token-management-service/v1
TOKEN_MANAGEMENT_ISSUER=https://ficusdev1aks.cunamutual.com/ficusapi/token-management-service/v1

#
REDIRECT_URL_BASE="http://localhost:3030/application"
REDIRECT_URL_MAX_USES=2
REDIRECT_URL_EXP_SECS=60
INACTIVITY_TIMEOUT_SECS=600

# environment-based settings for route/auth/start-app/agent behavior

AGENT_TOKEN_SERVICE_ACCOUNT="SA-FICUS-D"
# used to determine non-prod behavior for start app and agent context checks.
# supported non-prod values: LoCAL, DEV, DEMO
START_APP_ENV="LOCAL"
# when true, AA resume flow forces voice-signature segment handling/regeneration as needed
FORCE_VSIG_ON_AGENT_RESUME=true
# bypasses agent license validation for configured mock agent IDs when true.
ENABLE_MOCK_AGENT_LICENSE_BYPASS=false
# needed for the agent license service if enabled
AGENT_TOKEN_API_HOST="https: //dev-apimanager.trustage.com"
AGENT_TOKEN_API_BASE_PATH="/openid-connect-authorization/token/V1/as/token.oauth2"
AGENT_LIC_URL="https://dev-apimanager.trustage.com/LICRetrievalServiceREST/V1/validatelicensing"


# ReCAPTCHA settings for eApp Non-Prod

RECAPTCHA_PROJECT_NAME="projects/recaptcha-438715"
RECAPTCHA_SITE_KEY="6LdQjjsrAAAAAIaCo_8WaKA7y7yBhXUE2X_kTeET"
# Challenge thresholds are configured in Google Cloud.
# For local development or performance testing only. Never enable in production.
RECAPTCHA_BYPASS=false

# Co-branding exceptions as a comma separated list
# For co-branding, here is the logic in English:
#  If the partner's contract number exists, use the partner for co-branding.
#  Otherwise, use the credit union for co-branding.
# UNLEss the partner contract number exists in this list. Then we do this:
If the credit union's contract number exists, use the credit union for co-branding
#  otherwise, use the partner for co-branding.
USE_CREDIT_UNION_AS_COBRAND_UI_LIST="04814564,04814470"

API_HosT="https://apimanager.trustage.com"
APIM_SUBSCRIPTION_KEY="<set locally>"