### 1. `InsuranceApp/.vscode/launch.json`

<!-- CODESCAN_FILE_START path="InsuranceApp/.vscode/launch.json" type=".json" size="532" lines="18" chars="532" startLine="3" endLine="24" -->
```json
{
    // Use IntelliSense to learn about possible attributes.
    // Hover to view descriptions of existing attributes.
    // For more information, visit: https://go.microsoft.com/fwlink/?linkid=830387
    "version": "0.2.0",
    "configurations": [

        {
            "type": "node",
            "request": "launch",
            "name": "Launch Program",
            "skipFiles": [
                "<node_internals>/**"
            ],
            "program": "${workspaceFolder}llsrc\\App.ts"
        }
    ]
}
```
<!-- CODESCAN_FILE_END -->

---

2. 'InsuranceApp/api/dlx-insurance-app-service-api.yaml'

<!-- CODESCAN_FILE_START path="InsuranceApp/api/dlx-insurance-app-service-api.yaml" type=".yaml" size="178965" lines="4758" chars="178957" startLine="30" endLine="4791" -->
yaml
openapi: 3.0.2
info:
title: FICUS Insurance Application Service API
version: 1.5.0
description: |
Service Endpoint API to access FICUS Insurance Application information.

Base URL: $(ApiServicesV1Url)
Release Notes
       - **1.5.0** Unified app start under '/v1/ext/start-insurance-application' for both DTc andAA experiences.
        'appExperience' is now a required field (°DTC` I 'AA"). Removed deprecated
"/v1/agent/Start-insurance-application'          `      `     `           `
      - **1.4.2** Added two new agent routes for the credit card iframe
      - **1.4.1** Added reCAPTCHA validation to public read, summary, and submission routes
      - **1.4.0** Added reCAPTCHA validation to credit card payment iframe generation endpoint
      - **1.3.1** Added support for refreshing FICUS access tokens
      - **1.3.1** Added support for retrieving application status by External_Application_ID
      - **1.3.0** Added support for 'agent' routes to manage data collection for agent-assisted insurance product applications.
      - **1.2.3** Added support for Rider fields when starting an app.
      - **1.2.2** Added support for starting an agent app.
      - **1.2.0** Added support for externally Starting an Insurance Application.
      - **1.1.0** Added support for getting Quotes for insurance products.
      - **1.0.0** Initial Release, with support for managing Insurance Applications.

    ## overview
    The _Insurance Applications_ service is responsible for managing the sequences for collecting information for a Insurance Application,
    using a Insurance Form and Core Product to drive how that process progresses, and persistingdata and triggering events along the way.

    ### General Validation and response handling:
    - Non-existent records will return HTTP status 404 (Not Found).
    - Duplicate records will return HTTP status 409 (Conflict) with result code in body.
    - Internal service errors or connection failures will return HTTP status values 5xx.

servers:
  - url: $(BaseAppGateUrl)$(ApiServicesUrl)
    description: $(BaseAppGateUrl) server
  - url: http://localhost:5000/dlxapi/insurance-app-service/v1
    description: local server

tags:
  - name: External Application
    description: "service methods for partner/external-facing application management (authentication via bearer token)"
  - name: Agent-Assisted Insurance Application
    description: "service methods for managing agent-assisted Life Insurance product application
  - name: Insurance Product Quote
    description: "service methods for requesting a Life Product Quote"
  - name: Insurance Application
    description: "service methods for managing a Life Insurance product application experiences"
  - name: Partner Services
    description: "service methods for accessing Partner data"
  - name: Credit Card Payment
    description: "service methods for collecting card payment information"
  - name: Documents
    description: "service methods for accessing documents generated for a Life Product Application"
  - name: Voice Signature
    description: "service methods for voice signature callback and event status"
  - name: Support
    description: "service support methods"

paths:

  /v1/public/token/refresh:
    parameters:
      - $ref: "#/components/parameters/X-CORRELATION-ID"
    post:
      tags:
        - Support
      operationId: refreshToken
      summary: "Refresh FICUS access token using a valid refresh token when the access token has expired."
      description: 1
        This endpoint allows clients to refresh an expired FICUS access token by providing a valid refresh token. It returns a new access token and refresh token pair.

      requestBody:
        required: true
        content:
          "application/json":
            schema:
              type: object
              properties:
                refreshToken:
                  type: string
                  description: "The refresh token issued alongside the original access token."
              required:
                - refreshToken

      responses:
        *200`:
          description: Successfully refreshed the access token.
          content:
            application/json:
              schema:
                type: object
                properties:
                  accessToken:
                    type: string
                    description: "The new access token to be used for authenticated requests."
                  refreshToken:
                    type: string
                    description: "The new refresh token to be used for future token refreshes."
        *400`:
          description: Bad Request - The request was invalid, such as missing the refreshToken or providing an invalid one.
        *500`:
          description: Internal Server Error - An error occurred while processing the request.

  /v1/agent/started-insurance-applications/{redirectId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/redirectId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Agent-Assisted Insurance Application
      operationId: getAgentApp
      summary: "Resume an agent-assisted insurance product application that has been 'started'."
      description: I
        This service endpoint grabs the current segment of a previously created Agent-Assisted insurance application to resume the data collection for the application from the 'redirectId'.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agent

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returns a collection of insurance segments, based on the query parameters provided.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
                example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - redirectId parameter is required
              - ERR_APP_ID_WRONG_TYPE - redirectId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/agent/insurance-applications/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Agent-Assisted Insurance Application
      operationId: getAgentApp
      summary: "Read an agent-assisted insurance product application to continue data collection."
      description: 1
        This service endpoint grabs the current segment of a previously created Agent-Assisted insurance application with 'appId', to continue data collection.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returns a collection of insurance segments, based on the query parameters provided.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
                example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/agent/insurance-application-data/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    put:
      tags:
        - Agent-Assisted Insurance Application
      operationId: updateAgentApp
      summary: "Update an agent-assisted insurance product application with the data field values provided."
      description: I
        This is service endpoint updates the product application data for an agent-assisted product application with 'insuranceAppId', and return next segment for data collection.

        We also use this endpoint to navigate through the Insurance Application.

        Navigation Actions:
         - Forward: Will move the consumer to the next segment if possible.
         - Back: Will move the consumer to the previous segment if possible.
         - SeekToEnd: This is used when updating the application. Depending on the provided dataValues, it will save those values and progress the consumer to the next segment.
         - JumpTo: Will move you to the requested section/segment when you provide requestedSection and requestedSegment in the payload.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      requestBody:
        required: true
        content:
          "application/json":
            schema:
              $ref: "#/components/schemas/newInsuranceAppData"
            example:
              action: "Forward"
              mode: "Edit"
              currentSegment: 1
              currentSection: 2
              dataValues:
                - fieldCode: "FIELD-SUBMIT-PERSONAL-INFO"
                  value: "save"
                - fieldCode: "FIELD-FIRST-NAME"
                  value: "Brock"
                - fieldCode: "FIELD-LAST-NAME"
                  value: "Lee"
                - fieldCode: "FIELD-DATE-OF-BIRTH"
                  value: "01/15/1990"
                - fieldCode: "FIELD-SSN"
                  value: "123-12-1234"
                - fieldCode: "FIELD-CITIZENSHIP"
                  value: "US_CITIZEN"
                - fieldCode: "FIELD-HOME-PHONE"
                  value: "(555)867-5309"
                - fieldCode: "FIELD-EMAIL-ADDRESS"
                  value: "bock.lee@gmail.com"
                - fieldCode: "FIELD-PREFERRED-CONTACT-METHOD"
                  value: "PHONE"

      responses:
        "200":
          description: I
            Returns the next segment of the Insurance Application, or all segments if the application is complete. Includes previously completed segments of the Insurance Application
            if the ?include=completed query parameter is appended to the URL.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_APP_NOT_EDITABLE - The Insurance Application specified cannot be edited

              - ERR_CURR_ADDR_PO_BOX - The current address cannot be a PO Box

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/agent/insurance-application-quote/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Agent-Assisted Insurance Application
      operationId: getAgentAppQuote
      summary: "Read the quote attached to an agent-assisted insurance product application."
      description: 1
        This service endpoint reads the quote attached to an agent-assisted product application with 'insuranceAppId'.
        The response also includes the Maximum and/or Minimum Coverage amount(s) for the application, if they have been set, so that quoted coverages can be limited to that range if needed.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: 1
            Returns the product quote attached to a specific application and the min/max coverage amounts for the application, if set.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApplicationQuoteResponse"
              example:
                result:
                  code:0.
                  message: "Success"
                  apiVer: "1.0.0"
                  correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                  errors: []
                payload:
                  appId: "6c713e57-cebc-4c5e-a333-7fed342a7aOd"
                  maximumApplicationCoverage: 100000
                  minimumApplicationCoverage: 10000
                  quote: {
                    productCode: "2017 SITERM BRIDGED",
                    displayName: "SITB2",
                    productType: "Term",
                    productCategory: "Simplified Issue Term",
                    lineOfBusiness: "Life",
                    productDescription: "SI Term Band 2 to Age 80",
                    isApplyOnline: true,
                    errors: [].
                    billingMethods: [
                      "ACH/PAC",
                      "Credit Card".
                      "Direct Bill"
                    ],
                    billingFrequencies: [
                      "Annual",
                      "Monthly",
                      "Quarterly",
                      "Semiannual"
                    ],
                    "coverageOptions": [
                      {
                        productCode: "2016 SITERM80",
                        coverage: 5000,
                        premium:[
                          {
                            amount: 54,
                            frequency: "Annual"
                          },
                          {
                            amount: 4.5,
                            frequency: "Monthly"
                          },
                          {
                            amount: 13.5,
                            frequency: "Quarterly"
                          },
                          {
                            amount: 27.
                            frequency: "Semiannual"
                          }
                        ]
                      },
                      {
                        productCode: "2016 SITERM80",
                        coverage: 10000,
                        premium:[
                          {
                            amount: 78,
                            frequency: "Annual"
                          },
                          {
                            amount: 6.5.
                            frequency: "Monthly"
                          },
                          {
                            amount: 19.5,
                            frequency: "Quarterly"
                          },
                          {
                            amount: 39,
                            frequency: "Semiannual"
                          }
                        ]
                      }
                    ]
                  }

        "400":
          description: 1
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/agent/applications/{insuranceAppId}/documents/{documentId}/content:
    get:
      summary: Read the content of a document attached to an agent-assisted insurance product application.
      tags:
        - Agent-Assisted Insurance Application
      operationId: getAgentAppDocument
      description: I
        Read the content of Document(s) with 'documentId' attached to an agent-assisted product application with 'appId'.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      parameters:
        - $ref: "#/components/parameters/insuranceAppId"
        - $ref: '#/components/parameters/documentId'
        - $ref: "#/components/parameters/agent"
        - $ref: "#/components/parameters/org"
        - $ref: "#/components/parameters/X-API-KEY"
        - $ref: '#/components/parameters/X-CORRELATION-ID'
        - $ref: '#/components/parameters/X-TENANT-ID'

      responses:
        *200`:
          description: Returned if the request was successfully processed.
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified document for the Insurance Application was not found.

  /v1/agent/insurance-application-submissions/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/documentId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-CAPTCHA-TOKEN"

    post:
      tags:
        - Agent-Assisted Insurance Application
      operationId: submitAgentApp
      summary: "Request that an agent-assisted insurance product application be submitted for processing."
      description: 1
        Submit an agent-assisted insurance product application with 'insuranceAppId' to CASv2 for decisioning and processing.
        The Insurance Application specified must be marked complete (data/answers provided of all required segments and fields).

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returned if the 'completed' Insurance Application is successfully submitted.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationSubmit"
              example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_APP_INCOMPLETE - The Insurance Application specified is not marked complete
              - ERR_APP_CANNOT_SUBMIT - The Insurance Application specified is not in a 'In Progress' state, allowing it to be submitted

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "appId"
                      code: "ERR_APP_INCOMPLETE"
                      message: "The Insurance Application specified is not marked complete"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/agent/insurance-application-cancel/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - name: reason
        in: query
        description: "Optional reason user canceled application ['No-Consent', 'No-Rx-Permission', 'User-Voided', 'User-Canceled' (default)]."
        required: false
        schema:
          type: string

    post:
      tags:
        - Agent-Assisted Insurance Application
      operationId: cancelAgentApp
      summary: "Request that an agent-assisted insurance product application be canceled."
      description: I
        Cancel an in-progress (not submitted) agent-assisted insurance product application with 'insuranceAppId'.  The insurance application specified must be either 'Started' or 'In Progress'.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returned if the Insurance Application is successfully canceled.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationCancel"
              example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
                payload:
                  applicationId: ""
                  appResult:
                    code: 130
                    redirect: true
                    redirectUrl: "trustage.com/cancel-application"

        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_EXPIRED_APP - App has expired due to inactivity
              - ERR_APPLICATION_CANNOT_CANCEL - The Insurance Application specified is not in a 'In Progress' state, allowing it to be canceled


          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "appId"
                      code: "ERR_APPLICATION_CANNOT_CANCEL"
                      message: "The Insurance Application specified is not in a 'In Progress' state, allowing it to be canceled"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/agent/insurance-application-summaries/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Agent-Assisted Insurance Application
      operationId: getAgentAppSummary
      summary: "Read summary information about an agent-assisted insurance product application."
      description: 1
        Read the "summary" information for an agent-assisted insurance product application with 'insuranceAppId'.

        It requires an FICUS access token (in PROD environments) to identify the agent assistingwith the application. In non-prod environments.
        it may accept optional ?agent=nnnn&org=nnnnnn query parameters representing the agentID/Number and organization/partner contract number.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returns summary information about a specific insurance application.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseAppSummary"
                example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
                  payload: {
                    appId: "72bc7a02-3616-b5c1-a9b2-d5f2a9243b38"
                  }
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_INSURANCE_APP_NOT_EDITABLE - The Insurance Application specified cannot be edited. Insurance State: [state]

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/agent/card-payment-url/{insuranceAppId}:
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Credit Card Payment
      operationId: generateAgentCreditCardIframe
      summary: "Generate a credit card payment iframe for an agent-assisted application."
      description: 1
        Used to generate a credit card payment iframe for an agent-assisted insurance product application.
        Unlike the public equivalent, this endpoint does not require a reCAPTCHA token and is not gated
        by the CREDIT_CARD_PAYMENT_ENABLED environment flag. Requires a valid FICUS access token(in PROD
        environments) to identify the agent assisting with the application.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: Returned if the request was successfully processed.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/CreateIframeResponse"
              example:
                result:
                  code:0,
                  message: "Success"
                  apiVer: "1.0.0"
                  correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                  errors: []
                payload: "https: /www.chase-payment-hosted-pay-var.com/hpf/1_1?uID=916EB26E83EED38A8BD9F23276C2E830&sessionId=111-11-111"
        "400":
          description: I
            Bad Request - The X-TENANT-ID header was invalid or not found, or the underlying payment service returned a 400/429.
        "401":
          description: "Unauthorized - Agent is not known or the authentication token is missing."
        "403":
          description: "Forbidden - The specified Insurance Application is not an agent-assisted application, or the agent does not have authorization to access it."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/agent/card-payment-metadata/{insuranceAppId}/{uID}:
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/uID"
      - $ref: "#/components/parameters/agent"
      - $ref: "#/components/parameters/org"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Credit Card Payment
      operationId: getAgentCreditCardPaymentDetails
      summary: "Read the details of a processed credit card configuration for an agent-assisted application."
      description: I
        Retrieves the payment details for a processed credit card configuration for an agent-assisted
        insurance product application, after a user has entered their information within a credit card
        payment iframe. Requires a valid FIcus access token (in PROD environments) to identify the agent
        assisting with the application.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returns payment details for a processed credit card payment configuration.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/GetCreditCardPaymentResponse"
                example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The X-TENANT-ID header was invalid or not found.
        "401":
          description: "Unauthorized - Agent is not known or the authentication token is missing."
        "403":
          description: "Forbidden - The specified Insurance Application is not an agent-assisted application, or the agent does not have authorization to access it."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.



  /v1/public/generate-quote:
    parameters:
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    post:
      tags:
        - Insurance Product Quote
      operationId: generateQuote
      summary: Generate a quote for Insurance coverage.
      description:
        This service endpoint generates a quote for Insurance coverage consisting of a list of coverage options available and the premium cost for each coverage level based
        on the Sex, Date of Birth, and State of residence for the covered individual.
      requestBody:
        content:
          "application/json":
            schema:
              $ref: "#/components/schemas/LifeQuoteRequest"
            examples:
              Using Insurance Product Code:
                >>]>>;
                  productCode: "2017 SITERM BRIDGED"
                  stateAbbr: "WI"
                  sexAtBirth: "F"
                  date0fBirth: "1992-12-20"
                  contractNumber: "04502863"
                  tobaccoUse: false
                  coverageInterval: 10000
                  minCoverage: 10000
                  maxCoverage: 300000
              Age Out Of Range for Product:
                >>]>>;
                  productCode: "2017 SITERM BRIDGED"
                  stateAbbr: "AL"
                  sexAtBirth: "M"
                  dateOfBirth: "2015-12-20"
                  contractNumber: "04502863"
                  tobaccoUse: false
              Product Not Available In State:
                >>]>>;
                  productCode: "2017 SITERM BRIDGED"
                  stateAbbr: "MT"
                  sexAtBirth: "F"
                  date0fBirth: "1992-12-20"
                  contractNumber: "04502863"
                  tobaccoUse: false
              Using Core Product Form ID:
                >>]>>;
                  coreProductFormId: "<form-UUID>"
                  stateAbbr: "AL"
                  sexAtBirth: "Female"
                  date0fBirth: "12/30/1970"
                  tobaccoUse: true
              Using Core Product ID:
                >>]>>;
                  coreProductId: "<product-UUID>"
                  stateAbbr: "VT"
                  sexAtBirth: "Male"
                  date0fBirth: "12/30/1970"
                  tobaccoUse: false
      responses:
        "200":
          description: 1
            Returned if the request was successfully processed, however, note that the quote returned may contain
            one or more 'error' conditions if the data provided does not meet the coverage requirements of the specified product.

            Possible Coverage Errors
            - QUOO01 - No valid products are available for the contract number [Contract number].
            - QUOO02 - Product code [Product Code] is not endorsed for the contract number: [Contract number].
            - QUO003 - Postal code [Postal Code] is invalid.
            - QUO004 - IssueAge [Request Age] is not within the eligible issue age range
            - QUOO05 - Product [Product Code] is not available for the given state [Request statel
            - QUOO06 - Product [Product Code] is not Quotable
            - QUOO07 - Coverage details not available for the product [Product Code] for given billing method code or frequency
            - QUOO08 - Minimum coverage [Request Minimum Coverage] and maximum coverage [RequestMaximum Coveragel provided are above the valid  Coverage Amount Range
            - QUOO09 - Minimum coverage [Request Minimum Coverage] and maximum coverage [RequestMaximum Coveragel provided are below the valid Coverage Amount Range
            - QUOO10 - Valid quote not available for the product [Product Code]
            - QUO011 - Insurance product [Product Code] not available
            - QUOO13 - Requested product is [Request Product Code], but eligible product for theuser is [Response Product Code]
            - QUO014 - Minimum Coverage [Request Minimum Coverage] is less than the default value [Default Minimum Coverage] for the configured System [Request system]
            - QUOO15 - Maximum Coverage [Request Maximum Coverage] is greater than the default value [Default Minimum Coverage] for the configured System [Request system]
            - QUOO17 - Contract Number is mandatory to get Quote for the product [Product Code]
            - QUO100 - An error was caught during execution of one or more dependent services

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/LifeQuoteResponse"
              example:
                result:
                  code:0.
                  message: "Success"
                  apiVer: "1.0.0"
                  correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                  errors: []
                payload:
                  quotes:[
                    {
                      productCode: "2017 SITERM BRIDGED",
                      displayName: "SITB2".
                      productType: "Term",
                      productCategory: "Simplified Issue Term",
                      lineOfBusiness: "Life",
                      productDescription: "SI Term Band 2 to Age 80",
                      isApplyOnline: true,
                      errors: [],
                      billingMethods: [
                        "ACH/PAC",
                        "Credit Card".
                        "Direct Bill"
                      ],
                      billingFrequencies: [
                        "Annual",
                        "Monthly".
                        "Quarterly",
                        "Semiannual"
                      ],
                      "coverageOptions": [
                        {
                          productCode: "2016 SITERM80",
                          coverage: 5000,
                          premium:[
                            {
                              amount: 54,
                              frequency: "Annual"
                            },
                            {
                              amount: 4.5,
                              frequency: "Monthly"
                            },
                            {
                              amount: 13.5.
                              frequency: "Quarterly"
                            },
                            {
                              amount: 27,
                              frequency: "Semiannual"
                            }
                          ]
                        },
                        {
                          productCode: "2016 SITERM80",
                          coverage: 10000.
                          premium:[
                            {
                              amount: 78,
                              frequency: "Annual"
                            },
                            {
                              amount: 6.5,
                              frequency: "Monthly"
                            },
                            {
                              amount: 19.5.
                              frequency: "Quarterly"
                            },
                            {
                              amount: 39,
                              frequency: "Semiannual"
                            }
                          ]
                        }
                      ]
                    }
                  ]

        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - MISSING_REQUEST_BODY - No data found in body of the request.
              - INVALID_CONTRACT_NUMBER - Invalid Contract Number. Must be 8 characters.
              - MISSING_PRODUCT_CODE - A Product Code is required to request a quote.
              - INVALID_STATE_ABBR - Invalid State Abbreviation.
              - MISSING_STATE_ABBR_OR_ZIP - Missing State Abbreviation or Zip Code.
              - ERR_STATE_NOT_FOUND - The state could not be found for the Zip Code specified.
              - INVALID_ZIP_CODE - Invalid Zip Code. Must be 5 digits.
              - MISSING_SEX_AT_BIRTH - The sex at birth of the applicant must be specified to request a quote.
              - MISSING_DATE_OF_BIRTH - The date of birth of the applicant is required to request a quote.
              - INVALID_DATE_OF_BIRTH - A valid date of birth in the past is required to requesta quote.

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "1.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                      code: "MISSING_PRODUCT_CODE"
                      message: "A Product Code is required to request a quote."
                      timestamp: "2024-07-01T10:55:11Z"
        "500":
          description: "System Error - An internal error occurred while processing the request."


  /v1/ext/start-insurance-application:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: '#/components/parameters/Authorization'
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    post:
      tags:
        - External Application
      summary: "Start an Insurance Application for either a Direct-To-Consumer (DTC) or Agent-Assisted (AA) experience."
      description: I
        Used to 'Start' an Insurance Application. POSTing this request creates an instance of a Insurance Application record
        and all the Insurance Segments that make up the application, based on the 'Product Code' specified in the body.

        The 'appExperience` field in the request body is **required** and determines the type ofexperience:
          - *"DTC"' - Direct-To-Consumer: a session token is generated and required for all subsequent requests.
          - '"AA"` - Agent-Assisted: no session token is generated; agent identity is verified via JWT.

        NOTE: This service endpoint is intended to be backward compatible with the **CASv1** (Consumer Application service)
        'POST /v1/applications' endpoint. It replaces the deprecated '/v1/agent/start-insurance-application' and
        "/v1/public/start-insurance-application' endpoints.

        This service end-point will return the ID of the Insurance Application and a 'redirect' URL which the user's
        browser can be redirected to in order to complete the application.

      security:
        - bearerAuth: []

      requestBody:
        content:
          "application/json":
            schema:
              $ref: "#/components/schemas/StartAppRequest"
            examples:
              Minimal Values:
                >>]>>;
                  productCode: "2016 SITERM80"
                  coverageAmount: 50000
                  applicant: {
                      state: "IL",
                      date0fBirth: "1960-01-15",
                      gender: "Male"
                    }
              Applicant with Beneficiaries:
                >>]>>;
                  productCode: "2017 SITERM80 B2"
                  coverageAmount: 150000
                  createDocuments: true
                  applicant: {
                    firstName: "Robert",
                    middleName: "Mathew",
                    lastName: "Barkley",
                    suffix: "JR",
                    address1: "5910 Mineral Point Rd",
                    city: "Madison",
                    state: "WI",
                    postalCode: "53705",
                    gender: "Male",
                    date0fBirth: "1960-01-15",
                    age:"64",
                    phoneNumber: "6085561666",
                    emailAddress: "rmb@nomail.com"
                    }
                  beneficiaries: [
                      {
                          firstName: "Albert",
                          middleName: "Robert",
                          lastName: "Barkley",
                          relationship: "Child",
                          suffix: "I",
                          type: "Person",
                          designation: "Primary"
                      },
                      {
                          firstName: "Emily",
                          middleName: "Anne".
                          lastName: "Barkley",
                          relationship: "Child"
                      }
                  ]

      responses:
        "200":
          description: 1
            Returns the ID of the CAS Insurance Application and a 'redirect' URL which the
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationStart"
              example:
                applicationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                url: "https://dev2dix.cmgdlx.com/application?rid=4bb7d578-6a89-433a-a26e-f534d2194b71"

        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID

              - ERR_INVALID_PRODUCT_CODE - Missing or Invalid productCode.
              - ERR_INVALID_CONTRACT_NUMBER - Invalid Contract Number. Must be 8 characters.
              - ERR_MISSING_STATE_ABBR_OR_ZIP - Missing State Abbreviation or Postal Code.
              - ERR_MISSING_ZIP_CODE - Missing Postal Code for AA app experience.
              - ERR_INVALID_STATE_ABBR - Invalid State Abbreviation.
              - ERR_INVALID_ZIP_CODE - Invalid Postal Code. Must be 5 digits.
              - ERR_MISSING_SEX_AT_BIRTH - The sex at birth of the insured must be specified.
              - ERR_UNSUPPORTED_SEX_AT_BIRTH - An unsupported value for Sex at Birth was specified.
              - ERR_MISSING_DATE_OF_BIRTH - The date of birth of the applicant is required for the insured.
              - ERR_INVALID_DATE_OF_BIRTH - A valid date of birth in the past is required for the insured.
              - ERR_INVALID_COVERAGE - Missing or Invalid coverage amount. Must be an integer >>]>>-

              - ERR_INVALID_SSN - Invalid SSN, not 9 digits, starts with a 9, sequential digits 1-9, Area segment 666, Area segment 000, Group segment 00, Serial segment 0000, single repeatingdigit.
              - ERR_INVALID_APPLICANT_ADDRESS_FIRST_LINE - First Line of address requires at least 1 alphabetic character and 1 numeric character.
              - ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS - Address Line may only contain alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens.
              - ERR_INVALID_APPLICANT_PHONE - Phone Number contains invalid characters
              - ERR_INVALID_EMAIL_ADDRESS - Invalid Email Address
              - ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_FIRST_LINE- First Line of address requires at least 1 alphabetic character and 1 numeric character.
              - ERR_INVALID_SECONDARY_ADDRESSEE_ADDRESS_CHARACTERS - Address Line may only contain alpha, digits, spaces, apostrophes, pound signs, forward slashes, periods, or hyphens.
              - ERR_INVALID_SECONDARY_ADDRESSEE_PHONE - Phone Number contains invalid characters

              - ERR_INVALID_RIDER_PRODUCT_CODE - Missing or Invalid rider 'productCode'.
              - ERR_INVALID_RIDER_NAME - Missing rider 'name' for '[productCode]'.
              - ERR_INVALID_RIDER_COVERAGE - Missing or Invalid rider 'coverage' amount of $[nnnn] for '[productCode]'. Must be an integer value.
              - ERR_RIDER_COVERAGE_NEGATIVE - Rider 'coverage' of $[nnnn] for '[productCOde]' must a positive integer value.
              - ERR_RIDER_COVERAGE_BELOWw_MINIMUM - Rider 'coverage' Of $[nnn] for '[productcode]' must be at least $[nnn].
              - ERR_RIDER_COVERAGE_ABOVE_MAXIMUM - Rider 'coverage' of $[nnn] for '[productCode]' must no be above $[nnn].
              - ERR_INELIGIBLE_RIDER_PRODUCT_CODE - Ineligible rider '[productCode]'.

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "applicant.address1"
                      code: "ERR_INVALID_APPLICANT_ADDRESS_CHARACTERS"
                      message: "Address Line contains invalid characters"
                      timestamp: "2019-09-29T14:23:32.948-00:00"


  /v1/ext/external-insurance-applications/{externalAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - name: externalAppId
        in: path
        description: 1
          [REQUIRED] - External Application ID (CAS ID) identifying the Insurance Application.
        required: true
        schema:
          type: string
        example: "cas-ext-id-001"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: '#/components/parameters/Authorization'
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - External Application
      operationId: getApplicationStatusByExternalld
      summary: "Get application status and redirect URL by External_Application_ID (single)"
      description: I
        This endpoint retrieves the redirect URL for a given External_Application_ID (CAS ID).
        A fresh redirect ID is generated on each call, providing a single-use URL for accessing the application.

        This is locked down under the '/ext' path and requires bearer token authentication via APIM gateway.
        Does NOT require X-SESSION-ID header.

      security:
        - bearerAuth: []

      responses:
        "200":
          description: I
            Returns the External Application ID and a fresh 'redirect' URL which can be used to resume the application.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationStart"
              example:
                applicationId: "cas-ext-id-001"
                url: "https://dev2dix.cmgd1x.com/application?rid=4bb7d578-6a89-433a-a26e-f534d2194b71&pid=PARTNER123"

        "404":
          description: I
            Not Found - The specified External Application ID was not found, does not exist for the Tenant,
            or the application is in a retired/cancelled state.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"

        "500":
          description: "System Error - An internal error occurred while processing the request."

  /v1/ext/external-insurance-applications:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: '#/components/parameters/Authorization'
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    post:
      tags:
        - External Application
      operationId: getApplicationStatusesByExternalIds
      summary: "Get application statuses and redirect URLs by External_Application_IDs (batch)"
      description: I
        This endpoint retrieves the redirect URLs for multiple External_Application_IDs (CAS IDs) in a single request.
        Fresh redirect IDs are generated for each application, providing single-use URLs for accessing the applications.

        Returns a list of results, even if only one application is found. This is locked down under the '/ext` path
        and requires bearer token authentication via APIM gateway.

      security:
        - bearerAuth: []

      requestBody:
        required: true
        content:
          "application/json":
            schema:
              type: object
              properties:
                applicationIds:
                  type: array
                  items:
                    type: string
                  description: "Array of External Application IDs (CAS IDs) to retrieve"
                  example: ["cas-batch-id-1", "cas-batch-id-2"]
              required:
                - applicationIds
            example:
              applicationIds: ["cas-ext-id-001", "cas-ext-id-002"]

      responses:
        "200":
          description: I
            Returns an array of External Application IDs and their corresponding 'redirect' URLs.
            Applications that fail redirect refresh are excluded from the response.
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/responseInsuranceApplicationStart"
              example:
                - applicationId: "cas-ext-id-001"
                  url: "https://dev2dix.cmgdlx.com/application?rid=4bb7d578-6a89-433a-a26e-f534d2194b71&pid=PARTNER123"
                - applicationId: "cas-ext-id-002"
                  url: "https://dev2dix.cmgdlx.com/application?rid=5cc8e678-7b90-544b-b37f-g645e3305c82"

        "400":
          description: I
            Bad Request - The data included in the request was invalid. Possible Errors:
              - INVALID_INPUT - applicationIds must be a non-empty array
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"

        "500":
          description: "System Error - An internal error occurred while processing the request."

  /v1/public/insurance-applications/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Insurance Application
      operationId: readNewInsuranceApplication
      summary: "Read an Insurance Application."
      description: I
        This service endpoint grabs the current segment the consumer is on.

      responses:
        "200":
          description: I
            Returns a collection of insurance segments, based on the query parameters provided.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
                example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: 1
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/public/insurance-application-quote/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Insurance Application
      operationId: getInsuranceAppQuote
      summary: "Read the quote for an Insurance Application."
      description: I
        This service endpoint reads the product quote attached to the specified application.
        The response also includes the Maximum and/or Minimum Coverage amount(s) for the application, if they have been set, so that quoted coverages can be limited to that range if needed.

      responses:
        "200":
          description: I
            Returns the product quote attached to a specific application and the min/max coverage amounts for the application, if set.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/ApplicationQuoteResponse"
              example:
                result:
                  code:0.
                  message: "Success"
                  apiVer: "1.0.0"
                  correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                  errors: []
                payload:
                  appId: "6c713e57-cebc-4c5e-a333-7fed342a7aOd"
                  maximumApplicationCoverage: 100000
                  minimumApplicationCoverage: 10000
                  quote: {
                    productCode: "2017 SITERM BRIDGED",
                    displayName: "SITB2",
                    productType: "Term",
                    productCategory: "Simplified Issue Term",
                    lineOfBusiness: "Life",
                    productDescription: "SI Term Band 2 to Age 80",
                    isApplyOnline: true,
                    errors: [].
                    billingMethods: [
                      "ACH/PAC",
                      "Credit Card".
                      "Direct Bill"
                    ],
                    billingFrequencies: [
                      "Annual",
                      "Monthly",
                      "Quarterly",
                      "Semiannual"
                    ],
                    "coverageOptions": [
                      {
                        productCode: "2016 SITERM80",
                        coverage: 5000,
                        premium:[
                          {
                            amount: 54,
                            frequency: "Annual"
                          },
                          {
                            amount: 4.5,
                            frequency: "Monthly"
                          },
                          {
                            amount: 13.5,
                            frequency: "Quarterly"
                          },
                          {
                            amount: 27.
                            frequency: "Semiannual"
                          }
                        ]
                      },
                      {
                        productCode: "2016 SITERM80",
                        coverage: 10000.
                        premium: [
                          {
                            amount: 78,
                            frequency: "Annual"
                          },
                          {
                            amount: 6.5.
                            frequency: "Monthly"
                          },
                          {
                            amount: 19.5,
                            frequency: "Quarterly"
                          },
                          {
                            amount: 39,
                            frequency: "Semiannual"
                          }
                        ]
                      }
                    ]
                  }

        "400":
          description: 1
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/public/insurance-application-data/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    put:
      tags:
        - Insurance Application
      operationId: updateNewInsuranceApplicationSegmentData
      summary: "Update an Insurance Application with the Data Field values provided."
      description: 1
        This is service endpoint updates the application and returns the current segment the consumer is on.

        We also use this endpoint to navigate through the Insurance Application.

        Navigation Actions:
         - Forward: Will move the consumer to the next segment if possible.
         - Back: Will move the consumer to the previous segment if possible.
         - SeekToEnd: This is used when updating the application. Depending on the provided dataValues, it will save those values and progress the consumer to the next segment.
         - JumpTo: Will move you to the requested section/segment when you provide requestedSection and requestedSegment in the payload.

      requestBody:
        required: true
        content:
          "application/json":
            schema:
              $ref: "#/components/schemas/newInsuranceAppData"
            example:
              action: "Forward"
              mode: "Edit"
              currentSegment: 1
              currentSection: 2
              dataValues:
                - fieldCode: "FIELD-SUBMIT-PERSONAL-INFO"
                  value: "save"
                - fieldCode: "FIELD-FIRST-NAME"
                  value: "Brock"
                - fieldCode: "FIELD-LAST-NAME"
                  value: "Lee"
                - fieldCode: "FIELD-DATE-OF-BIRTH"
                  value: "01/15/1990"
                - fieldCode: "FIELD-SSN"
                  value: "123-12-1234"
                - fieldCode: "FIELD-CITIZENSHIP"
                  value: "US_CITIZEN"
                - fieldCode: "FIELD-HOME-PHONE"
                  value: "(555)867-5309"
                - fieldCode: "FIELD-EMAIL-ADDRESS"
                  value: "bock.lee@gmail.com"
                - fieldCode: "FIELD-PREFERRED-CONTACT-METHOD"
                  value: "PHONE"

      responses:
        "200":
          description: I
            Returns the next segment of the Insurance Application, or all segments if the application is complete. Includes previously completed segments of the Insurance Application
            if the ?include=completed query parameter is appended to the URL.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_APP_NOT_EDITABLE - The Insurance Application specified cannot be edited

              - ERR_CURR_ADDR_PO_BOX - The current address cannot be a PO Box

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/public/started-insurance-applications/{redirectId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/redirectId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-CAPTCHA-TOKEN"

    get:
      tags:
        - Insurance Application
      operationId: getInsuranceAppCurrentState
      summary: "Read an Insurance Application that has been 'started'."
      description: I
        This service endpoint grabs the current segment the consumer is on.
        Requires a reCAPTCHA token generated with the read action unless validation is bypassed.

      responses:
        "200":
          description: I
            Returns a collection of insurance segments, based on the query parameters provided.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseNewInsuranceApplication"
                example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - redirectId parameter is required
              - ERR_APP_ID_WRONG_TYPE - redirectId parameter must be a UUID

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/public/insurance-application-summaries/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"

    get:
      tags:
        - Insurance Application
      operationId: getInsuranceAppSummary
      summary: "Read summary information about an Insurance Application."
      description: I
        This service endpoint returns summary information about a specific insurance application.

      responses:
        "200":
          description: 1
            Returns summary information about a specific insurance application.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseAppSummary"
                example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
                  payload: {
                    appId: "72bc7a02-3616-b5c1-a9b2-d5f2a9243b38"
                  }
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_TENANT_ID_REQUIRED - X-TENANT-ID header with valid tenant ID is required
              - ERR_TENANT_ID_WRONG_TYPE - X-TENANT-ID header must be a UUID
              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_INSURANCE_APP_NOT_EDITABLE - The Insurance Application specified cannot be edited. Insurance State: [state]

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "X-TENANT-ID"
                      code: "ERR_TENANT_ID_REQUIRED"
                      message: "X-TENANT-ID header with valid Tenant ID is required"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: 1
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.


  /v1/public/insurance-application-submissions/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-CAPTCHA-TOKEN"

    post:
      tags:
        - Insurance Application
      operationId: submitInsuranceApplication
      summary: "Request that an Insurance Application be submitted for processing."
      description: I
        This service endpoint is POSTed to trigger the actual submission of a Insurance Application.  The Insurance Application specified must be for the Tenant
        specified, and marked complete (data/answers provided of all required segments and fields).

      responses:
        "200":
          description: I
            Returned if the 'completed' Insurance Application is successfully submitted.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationSubmit"
              example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_APP_INCOMPLETE - The Insurance Application specified is not marked complete
              - ERR_APP_CANNOT_SUBMIT - The Insurance Application specified is not in a 'In Progress' state, allowing it to be submitted

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "appId"
                      code: "ERR_APP_INCOMPLETE"
                      message: "The Insurance Application specified is not marked complete"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/public/insurance-application-cancel/{insuranceAppId}:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/insuranceAppId"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-SESSION-ID"
      - $ref: "#/components/parameters/X-TENANT-ID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - name: reason
        in: query
        description: "Optional reason user canceled application ['No-Consent', 'No-Rx-Permission', 'User-Voided', 'User-Canceled' (default)]."
        required: false
        schema:
          type: string

    post:
      tags:
        - Insurance Application
      operationId: cancelInsuranceApplication
      summary: "Request that an Insurance Application be canceled."
      description: I
        This service endpoint is POSTed to trigger the cancellation of a Insurance Application by the user.  The Insurance Application specified must be for the Tenant
        specified, and either 'Started' or 'In Progress'.

      responses:
        "200":
          description: I
            Returned if the Insurance Application is successfully canceled.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseInsuranceApplicationCancel"
              example:
                result:
                  code:0
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
                payload:
                  applicationId: ""
                  appResult:
                    code: 130
                    redirect: true
                    redirectUrl: "trustage.com/cancel-application"

        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_APP_ID_REQUIRED - appId parameter is required
              - ERR_APP_ID_WRONG_TYPE - appId parameter must be a UUID
              - ERR_EXPIRED_APP - App has expired due to inactivity
              - ERR_APPLICATION_CANNOT_CANCEL - The Insurance Application specified is not in a 'In Progress' state, allowing it to be canceled


          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code:-2
                  message: "Invalid/Missing Input"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                    - source: "appId"
                      code: "ERR_APPLICATION_CANNOT_CANCEL"
                      message: "The Insurance Application specified is not in a 'In Progress' state, allowing it to be canceled"
                      timestamp: "2019-09-29T14:23:32.948-00:00"
        "401":
          description: "Unauthorized - This service endpoint requires that an authentication token be included in the request."
        "403":
          description: "Forbidden - The included authentication token is either invalid, or does not include the necessary permissions to access this resource."
        "404":
          description: I
            Not Found - The specified Insurance Application was not found for the Tenant specified.

  /v1/public/carriers:
    parameters:
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-API-KEY"
      - name: contains
        in: query
        description: "The search query to find a subset of insurance carriers."
        required: true
        schema:
          type: string

    get:
      tags:
        - Partner Services
      operationId: getInsuranceCarriers
      summary: Get a list of insurance carriers.
      description:
        This service endpoint is used to retrieve a list of insurance carriers.
      responses:
        "200":
          description: Returned if the request was successfully processed.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/InsuranceCarriersResponse'
        "500":
          description: "System Error - An internal error occurred while processing the request."

  /v1/public/financial-institutions/{routingNumber}:
    parameters:
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-API-KEY"
      - name: routingNumber
        in: path
        description: "a 9-digit banking routing number that identifies a specific financial institution."
        required: true
        schema:
          type: string

    get:
      tags:
        - Partner Services
      operationId: getRoutingNumberFIInfo
      summary: Get financial institution information for a routing number.
      description:
        This service endpoint is used to read the financial institution information identified by a specified routing number. Information includes the Name, Address, and Phone number of the institution.
      responses:
        "200":
          description: Returned if the request was successfully processed.
          content:
            application/json:
              examples:
                Financial Institution Found:
                  >>]>>;
                    result:
                      code:0.
                      message: "Success"
                      apiVer: "1.0.0"
                      correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                      errors: []
                    payload:
                      name: "JPMORGAN CHASE BANK, NA"
                      addressLine1: "10430 HIGHLAND MANOR DRIVE"
                      city: "TAMPA"
                      state: "FL"
                      postalCode: "33610000"
                      phoneNumber: "8006777477"
                Routing Number Not Found:
                  >>]>>;
                    result:
                      code:0.
                      message: "Success"
                      apiVer: "1.0.0"
                      correlationId: "1413ebdd-127b-4e6a-bbc0-77bc83aadd19"
                      errors: []
                    payload:
                      type: "https://api.trustage.com/docs/errors/types#RoutingNumberNotFound"
                      title: "The supplied routing number is not associated with a banking institution."
                      status: 404
                      detail: "Routing number '251481615' was not found."
                      instance: "urn: cmfg:partneraPi:OHN5D6ERJ2AQc:0000002"
                Invalid Routing Number:
                  >>]>>;
                    result:
                      code:0.
                      message: "Success"
                      apiVer: "1.0.0"
                      correlationId: "1413ebdd-127b-4e6a-bbc0-77bc83aadd19"
                      errors: []
                    payload:
                      type: "https://api.trustage.com/docs/errors/types#ValidationError"
                      title: "Request validation failed"
                      status: 400
                      instance: "urn: cmfg:partneraPi:OHN5D7H9JGP86:0000002"
                      validationErrors: [
                          {
                              type: "https://api.trustage.com/docs/errors/validation-types#FormatError",
                              title: "The field is an incorrect type or not in the required format.",
                              detail: "Routing number must be 9 digits.",
                              propertyName: "routingNumber"
                          }
                      ]

        "500":
          description: "System Error - An internal error occurred while processing the request."

  /v1/public/partner-info/{contractNumber}:
    parameters:
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-API-KEY"
      - name: contractNumber
        in: path
        description: "g-digit TruStage contract number that identifies a specific partner."
        required: true
        schema:
          type: string

    get:
      tags:
        - Partner Services
      operationId: getPartnerInfo
      summary: Get information about a specific TruStage partner.
      description:
        This service endpoint is used to read partner information identified by a specified contract number. Information includes the Name, Display Name, web site URL, Logo URL, and phone numbers.
      responses:
        "200":
          description: Returned if the request was successfully processed.
          content:
            application/json:
              examples:
                Contract Number 02011592:
                  >>]>>;
                    result:
                      code:0.
                      message: "Success"
                      apiVer: "1.0.0"
                      correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                      errors: []
                    payload:
                      name: "Liberty Mutual Insurance - Life"
                      displayName: "Liberty Mutual"
                      websiteUrl: "http://www.libertymutual.com"
                      logoUrl: "https://trustageimages.azureedge.net/logo/02011592.png"
                      phoneNumbers: {
                        header: "5558675309".
                        contact: "5558675309"
                      }
                Contract Number 04502863:
                  >>]>>;
                    result:
                      code:0.
                      message: "Success"
                      apiVer: "1.0.0"
                      correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                      errors: []
                    payload:
                      name: "Chartway Federal Credit Union"
                      displayName: "Chartway Credit Union"
                      websiteUrl: "http://www.chartway.com"
                      logoUrl: "https://trustageimages.azureedge.net/logo/04502863.png"
                      phoneNumbers: {
                        header: "7575521000".
                        contact: "7575521000"
                      }
        "400":
          description: I
            Bad Request - The data included in the request contained missing or invalid fields.See the response object for specific error messages.  Possible Errors:

              - ERR_MISSING_CONTRACT_NUMBER - contractNumber' is a required parameter

          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseBasic"
              example:
                result:
                  code: -2
                  message: "Invalid/Missing Input"
                  apiVer: "1.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors:
                      code: "ERR_MISSING_CONTRACT_NUMBER"
                      message: "'contractNumber' is a required parameter"
                      timestamp: "2024-07-01T10:55:11Z"

        "404":
          $ref: '#/components/responses/404*
        "500":
          description: "System Error - An internal error occurred while processing the request."

  /v1/public/applications/{insuranceAppId}/documents/{documentId}/content:
    get:
      summary: Gets content of a document.
      description: Gets content of a document.
      operationId: getDocumentContents
      parameters:
        - $ref: "#/components/parameters/insuranceAppId"
        - $ref: "#/components/parameters/X-API-KEY"
        - $ref: "#/components/parameters/X-SESSION-ID"
        - $ref: '#/components/parameters/X-CORRELATION-ID'
        - $ref: '#/components/parameters/X-TENANT-ID'
        - $ref: '#/components/parameters/documentId'
      responses:
        `200`:
          description: Returned if the request was successfully processed.
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        *404':
          $ref: '#/components/responses/404*
        *500`:
          $ref: '#/components/responses/500*
      tags:
        - Documents

  /v1/ext/voice:
    post:
      tags:
        - Voice Signature
      operationId: updateVoiceCallback
      summary: "Receive a voice signature session callback event."
      description: I
        Receives a callback from the voice signature provider with session event
        updates (e.g., DocumentSignaturesComplete, VoiceRecordingStarted).
        Updates the corresponding insurance application with the new voice
        session callback status.
      parameters:
        - $ref: '#/components/parameters/X-CORRELATION-ID'
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/UpdateVoiceSessionCallbackRequest'
      responses:
        *200`:
          description: I
            Voice session callback processed successfully. Returns the voice
            session metadata with the correlation ID appended.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/UpdateVoiceCallbackSuccessResponse'
        *400`:
          description: I
            Bad Request - The request body is missing or invalid, or the
            upstream Insurance Provider Adapter reported a 400.
        *401':
          $ref: '#/components/responses/401*
        *500`:
          $ref: '#/components/responses/500*

  /v1/agent/voice/{insuranceAppId}:
    get:
      tags:
        - Voice Signature
      operationId: getCurrentVoiceEvent
      summary: "Get the current voice signature event status for an application."
      description: I
        Retrieves the current voice signature session status for the specified
        insurance application, including the voice session ID, phone number.
        access code, and event status.
      parameters:
        - $ref: '#/components/parameters/insuranceAppId'
        - $ref: '#/components/parameters/X-CORRELATION-ID'
      responses:
        `200`:
          description: I
            Returns the current voice signature event status for the
            specified insurance application.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/GetCurrentVoiceEventStatusResponse'
        *400`:
          description: I
            Bad Request - The insuranceAppId parameter is missing, or voice
            signature data is not yet available for this application.
        *401':
          $ref: '#/components/responses/401*
        *500`:
          $ref: '#/components/responses/500*

  /v1/info:
    # parameters shared across all operation requests to this endpoint path
    parameters:
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
    get:
      tags:
        - Support
      operationId: getServiceInfo
      summary: "Get Service Information."
      description: I
        All FIcus services provide a /info endpoint to allow querying for the current service information.
      responses:
        "200":
          description: I
            Returns information about the service which can be used to verify the currently running version of the application/function and the startup timestamp for the application, if applicable. The response should also include the name of the host machine the service is runningon, if applicable.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/responseServiceInfo"
              example:
                result:
                  code:０
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
                payload:
                  name: "cmfg.dlx.insurance-app-service"
                  version: "2.0.0"
                  hostName: "W1DW10751035"
                  startTimestamp: "2020-01-05T01:56:05.445Z"

  /v1/live:
    get:
      tags:
        - Support
      operationId: getServiceLiveStatus
      summary: "Get service Live status."
      description: 1
        Provides a /live endpoint to allow querying if the service is operational.
      responses:
        "200":
          description: 1
            Returns the string 'Healthy' if the service is up and running.
          content:
            text/html:
              example: |
                Healthy

  /v1/health:
    get:
      tags:
        - Support
      operationId: getServiceHealthStatus
      summary: "Get service Health status."
      description: I
        Provides a /health endpoint to allow querying if the service is operational and dependent resources are accessible (SQL Server Database).
      responses:
        "200":
          description: I
            Returns the string 'Healthy' if the service is up and running and database can be connected to and accessed.
          content:
            text/html:
              example: |
                Healthy

  /v1/public/card-payment-url/{appId}:
    parameters:
      - $ref: "#/components/parameters/appId"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-API-KEY"
      - $ref: "#/components/parameters/X-CAPTCHA-TOKEN"

    get:
      tags:
        - Credit Card Payment
      operationId: generateCreditCardIframe
      summary: Generate a credit card payment iframe.
      description:
        Used to generate a credit card payment iframe. Requires a valid reCAPTCHA token.

      responses:
        `200`:
          description: Returned if the request was successfully processed.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/CreateIframeResponse"
              example:
                result:
                  code:0.
                  message: "Success"
                  apiVer: "1.0.0"
                  correlationId: "efcObf7b-05f5-43d3-99b6-df207d7d46dd"
                  errors: []
                payload: "https: /www.chase-payment-hosted-pay-var.com/hpf/1_1?uID=916EB26E83EED38A8BD9F23276C2E830&sessionId=111-11-111"

        "400":
          description: 1
            Bad Request - The reCAPTCHA token is missing or validation failed, or the underlyingpayment service returned a 400/429.

        "404":
          description: 1
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

  /v1/public/card-payment-metadata/{appId}/{uID}:
    parameters:
      - $ref: "#/components/parameters/appId"
      - $ref: "#/components/parameters/uID"
      - $ref: "#/components/parameters/X-CORRELATION-ID"
      - $ref: "#/components/parameters/X-API-KEY"

    get:
      parameters:
        - name: uID
          in: query
          description: The processed payment token for the credit card configuration
          required: true
          schema:
            type: string
      tags:
        - Credit Card Payment
      operationId: getCreditCardProcessedPayment
      summary: "Read the details of a processed credit card configuration."
      description: I
        This service endpoint retrieves the payment details for a processed credit card configuration, after a user has entered their information within a credit card payment iframe.

      responses:
        "200":
          description: 1
            Returns payment details for a processed credit card payment configuration.
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/GetCreditCardPaymentResponse"
                example:
                result:
                  code:○
                  message: "Success"
                  apiVer: "2.0.0"
                  correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"
                  errors: []
        "404":
          description: 1
            Not Found - The specified Insurance Application was not found for the Tenant specified, or the specific segment specified of the Insurance Application does not exist.

components:
  parameters:
    appId:
      name: appId
      in: path
      description: I
        [REQUIRED] - Internal FICUS reference ID (UUID) for the Insurance Application.
      required: true
      schema:
        type: string
        format: uuid
      example: ""
    insuranceAppId:
      name: insuranceAppId
      in: path
      description: I
        [REQUIRED] - Internal FICUS reference ID (UUID) for the Insurance Application.
      required: true
      schema:
        type: string
        format: uuid
      example: ""
    documentId:
      name: documentId
      in: path
      description: I
        [REQUIRED] - Consumer Application Service (CAS) document ID.
      required: true
      schema:
        type: string
        format: uuid
      example: ""

    redirectId:
      name: redirectId
      in: path
      description: I
        [REQUIRED] - Internal FICUS redirect reference (UUID) for an Insurance Application.
      required: true
      schema:
        type: string
        format: uuid
      example: ""

    agent:
      name: agent
      in: query
      description: I
        [OPTIONAL] - TruStage 5-digit agent number/id identifying the agent assisting the customer.
      required: false
      schema:
        type: string
        format: nnnnn
      example: "28718"

    org:
      name: org
      in: query
      description: I
        [OPTIONAL] - TruStage 8-character contract number identifying the partner organization of the agent assisting the customer.
      required: false
      schema:
        type: string
        format: xxxxxxx
      example: "04814470"

    X-TENANT-ID:
      name: X-TENANT-ID
      in: header
      required: false
      description: I
        [OPTIONAL] - Internal FICUS reference ID (UUID) for the tenant (used to determine database schema, if needed).
      schema:
        type: string
        format: uuid
      example: "f46c1637-5161-4fba-a799-88c348a3dd25"

    X-INSURANCE-FORM-ID:
      name: X-INSURANCE-FORM-ID
      in: header
      required: true
      description: I
        [REQUIRED] - Internal FICUS reference ID (UUID) for the Insurance Form, used to determine the form and product applied for.
      schema:
        type: string
        format: uuid
      example: "

    X-CORRELATION-ID:
      name: X-CORRELATION-ID
      in: header
      required: false
      description: "[OPTIONAL] - Client generated correlation string. If provided, can be used to track requests/transactions through the FICUS system."
      schema:
        type: string
      example: "1000-100"

    X-API-KEY:
      name: X-API-KEY
      in: header
      required: true
      description: I
        [REQUIRED] - Client API Key string required by gateway.
      schema:
        type: string
      example: "ae662039bc0841908e981456203ccc26"

    X-SESSION-ID:
      name: X-SESSION-ID
      in: header
      required: true
      description: I
        [REQUIRED] - Session ID specific to the application ID specified.
      schema:
        type: string
      example: "8c851a21-fd7a-4976-a048-f27954a8b89e"

    X-CAPTCHA-TOKEN:
      name: X-CAPTCHA-TOKEN
      in: header
      required: false
      description: I
        A reCAPTCHA Enterprise token generated by the client. Required for direct-to-consumer
        redirect, credit card payment URL, and application submission requests unless bypassed.
      schema:
        type: string
      example: "03AGdBq24..."

    Authorization:
      name: Authorization
      in: header
      required: true
      description: I
        [REQUIRED] - Ping Bearer Token
      schema:
        type: string
      example: "Bearer eyJhbGcioiJIUZI1NiIsInR5cCI6Ikpx2CJ9.eyJzdWIioiIXjMONTY30DkwIiwibmFtzSI6IkpvaG4gRG91liwiawFOIjoxNTE2MjM5MDIyfQ.Sf1KxwRJSMeKKF2QT4fwpMeJf36POk6yJV_adQssw5c*


    >[);
      name: uID
      in: path
      description: 1
        [REQUIRED] - Credit card payment process ID.
      required: true
      schema:
        type: string
        format: uuid
      example: "
  responses:
    *401':
      description: >
        Unauthorized - This service endpoint requires that an authentication
        token be included in the request.
    '404':
      description: Not found
    *500`:
      description: Internal server error
      content:
        application/json:
          schema:
            type: object
            properties:
              result:
                $ref: '#/components/schemas/ApiResponseResult*
          example:
            result:
              code: -1
              message: Internal Server Error
              apiVer: 1.0.0
              correlationId: 02a094d7-7ac3-4960-88c3-1be9879135a3
              errors: []
  schemas:
    serviceInfo:
      type: object
      required:
        - serviceName
        - serviceVersion
      properties:
        >>>>;
          type: string
          description: "Textual name of the service."
        version:
          type: string
          description: "Current semantic version number of the service application/function."
        hostName:
          type: string
          description: "Name of the host machine the responding service application/function is deployed to."
        startTimestamp:
          type: string
          format: date-time
          description: "Timestamp of when the service was started. Not applicable for serverless function implementations"
      example:
        name: "cmfg.dlx.insurance-app-service"
        version: "2.0.0"
        hostName: "W1DW10751035"
        startTimestamp: "2020-01-05T01:56:05.445Z"

    insuranceApplicationSummary:
      type: object
      required:
        - insuranceAppId
        - consumer
        - coreProduct
        - insuranceForm
        - recordState
        - insuranceAppVersion
        - complete
        - sectionsCount
        - sectionsComplete
        - sectionsRequired
        - submittedDate
        - createdDate
        - lastUpdatedDate
        - insuranceAppFirstName
        - insuranceAppLastName
        - insuranceAppLastFourSSN
        - dataValues
        - progress
        ode
        - message
        - apiVer
      properties:
        insuranceAppId:
          type: string
          description: "FICUS internal reference ID for Insurance Application"
        consumer:
          $ref: "#/components/schemas/consumerInfo"
          description: "[READ-ONLY] Consumer info retrieved from consumer profile service for Insurance Application"
        coreProduct:
          $ref: "#/components/schemas/productInfo"
          description: "[READ-ONLY]"
        insuranceForm:
          $ref: "#/components/schemas/insuranceFormInfo"
          description: "[READ-ONLY] Subset of Insurance Form data, used to include Insurance Form information within Insurance Application information."
        recordState:
          type: string
          description: "[READ-ONLY] Record state for the Insurance Application. 'In Progress'.'Abandoned', 'Pending Decision', etc"
        insuranceAppVersion:
          type: number
          description: "[READ-ONLY] Version of Insurance Application JSON"
        complete:
          type: boolean
          description: "[READ-ONLY] Indicator if all segments of application are complete"
        sectionsCount:
          type: number
          description: "[READ-ONLY] Count of Sections in Application"
        sectionsComplete:
          type: number
          description: "[READ-ONLY] Count of Sections filled in by applicant"
        sectionsRequired:
          type: number
          description: "[READ-ONLY] Count of Sections required to be filled in"
        segmentsCount:
          type: number
          description: "[READ-ONLY] Count of Segments in Application"
        segmentsComplete:
          type: number
          description: "[READ-ONLY] Count of Segments filled in by applicant"
        segmentsRequired:
          type: number
          description: "[READ-ONLY] Count of Segments required to be filled in"
        submittedDate:
          type: string
          nullable: true
          description: "[READ-ONLY] Timestamp of when the Application was Submitted, if ever"
        createdDate:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was first started"
        lastUpdatedDate:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was last updated"
        insuranceAppFirstName:
          type: string
        insuranceAppLastName:
          type: string
        insuranceAppLastFourSSN:
          type: string
          nullable: true
          description: "decrypted last four of SSN from InsuranceAppEncryptedLastFour"
        correlationId:
          type: string
          description: I
            A client generated correlation string which can be used to track requests/transactions through the FICUS system. This value will match the value specified in theX-CORRELATION-ID header in the request, if one was provided (otherwise it is system generated).
        dataValues:
          type: array
          items:
            $ref: "#/components/schemas/dataFieldValue"
          description: "collection of insurance app data values"
        progress:
          $ref: "#/components/schemas/progress"
          description: "insurance progress JSON object"
        primaryGroupValue:
          type: string
          nullable: true
          description: I
            The primary group value for the insurance app record.
        secondaryGroupValue:
          type: string
          nullable: true
          description: 1
            The secondary group value for the insurance app record.

    applicationQuoteResponse:
      type: object
      required:
        - appId
      properties:
        appId:
          type: string
        maximumApplicationCoverage:
          type: number
        minimumApplicationCoverage:
          type: number
        quote:
          $ref: "#/components/schemas/LifeQuoteProduct"

    insuranceAppSummary:
      type: object
      required:
        - appId
      properties:
        appId:
          type: string
          description: "FICUS application ID"
        coreProductId:
          type: string
        coreProductName:
          type: string
        coreProductType:
          type: string
        coreProductSubType:
          type: string
        coreProductImageUrl:
          type: string
        coreProductSpecificationJSON:
          type: string
        formTemplateType:
          type: string
        sessionId:
          type: string
        recordState:
          type: string
          description: "[READ-ONLY] Record state for the Insurance Application ['Started', 'In Progress','Submitted', 'Success','Pending','Declined','Halted','Abandoned']."
        resultCode:
          type: number
        externalApp:
          type: object
          properties:
            appId:
              type: string
              description: "CAS application ID"
            appStatus:
              type: string
              description: "[ InProgress, Pending, Approved, Declined, Abandoned, Closed ]"
            appSubStatus:
              type: string
              description: "[ InProgress, ProductQuoteInfoFailed, Pending, Approved, RxDecline, AppInfoDecline, RxAndappInfoDecline, HpiqDecline, HpiqAndAppInfoDecline, Abandoned.SuspectedFraud, IdVerification, CoverageMaxedOut, PriorApplication, ApplicantNotInsured, InvalidAchOrCreditCard, OutsideAgeLimits, InvalidageForCoverageLimit, InvalidOwner, Submitted J"
            underwritingStatus:
              type: string
              description: "[ Incomplete, Pending, Approved, Declined, Closed J"
            billingStatus:
              type: string
              description: "[ Incomplete, Verified, Rejected J"
            insuredStatus:
              type: string
              description: "[ Incomplete, Approved, SuspectedFraudBadActor, SuspectedFraudIdentityVerification, MaxCoverageReached, RequestedCoverageOverMax J"
            coverageAmount:
              type: string
            coverageMaximumAmount:
              type: string
            coverageMinimumAmount:
              type: string
            billingAmount:
              type: string
            billingFreq:
              type: string
            insuredFirstName:
              type: string
            insuredLastName:
              type: string
            insuredFullName:
              type: string
            isFirstMonthPaymentOneDollar:
              type: boolean
            productCode:
              type: string
            productType:
              type: string
            urlSuccessRedirect:
              type: string
            urlDeclineRedirect:
              type: string
            urlStartOver:
              type: string
            urlSource:
              type: string
            urlPrescriptionDecline:
              type: string
            phoneHeader:
              type: string
            phoneContact:
              type: string
            phoneConfirm:
              type: string
            phoneDecline:
              type: string
            emailAddress:
              type: string
            phoneNumber:
              type: string
        googleAnalyticsData:
          type: object
          properties:
            id:
              type: string
              description: "CAS application ID"
            externalTrackingId:
              type: string
            eAppId:
              type: string
            addressLine1:
              type: string
            city:
              type: string
            >>>)];
              type: string
            firstName:
              type: string
            lastName:
              type: string
            phone:
              type: string
            dateOfBirth:
              type: string
            zip:
              type: string
            correlationId:
              type: string
            insuredStatus:
              type: string
            productCode:
              type: string
            coverageAmount:
              type: string
            premiumAmount:
              type: string
            paymentFreq:
              type: string
            paymentMethod:
              type: string
            appSubStatus:
              type: string
            channel:
              type: string
            contNumber:
              type: string
            orgName:
              type: string
            orgNumber:
              type: string
            gender:
              type: string
            state:
              type: string
            issueAge:
              type: string
            policyNumber:
              type: string
            policyStatus:
              type: string
            offerNumber:
              type: string
            offerQuoteId:
              type: string

    newInsuranceApplication:
      type: object
      required:
        - insuranceAppId
        - forwardEnabled
        - backEnabled
        - consumer
        - coreProduct
        - insuranceForm
        - recordState
        - insuranceAppVersion
        - complete
        - submittedDate
        - createdDate
        - progress
        - segment
        - insuranceAppLastFourSSN
        - lastUpdated
        ode
        - message
        - apiVer
      properties:
        insuranceAppId:
          type: string
          description: "FICUS internal reference ID for Insurance Application"
        forwardEnabled:
          type: boolean
          description: "[READ-ONLY] If forward navigation is enabled"
        backEnabled:
          type: boolean
          description: "[READ-ONLY] If back navigation is enabled"
        consumer:
          $ref: "#/components/schemas/consumerInfo"
          description: "[READ-ONLY] Consumer info retrieved from consumer profile service for Insurance Application"
        coreProduct:
          $ref: "#/components/schemas/productInfo"
          description: "[READ-ONLY]"
        insuranceForm:
          $ref: "#/components/schemas/insuranceFormInfo"
          description: "[READ-ONLY] Subset of Insurance Form data, used to include Insurance Form information within Insurance Application information."
        recordState:
          type: string
          description: "[READ-ONLY] Record state for the Insurance Application. 'In Progress'.'Abandoned', 'Pending Decision', etc"
        insuranceAppVersion:
          type: number
          description: "[READ-ONLY] Version of Insurance Application JSON"
        complete:
          type: boolean
          description: "[READ-ONLY] Indicator if all segments of application are complete"
        submittedDate:
          type: string
          nullable: true
          description: "[READ-ONLY] Timestamp of when the Application was Submitted, if ever"
        createdDate:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was first started"
        progress:
          $ref: "#/components/schemas/progress"
          description: "[READ-ONLY] insurance progress JSON object"
        segment:
          $ref: "#/components/schemas/insuranceAppSegment"
          description: "A insurance segments"
        insuranceAppLastFourSSN:
          type: string
          nullable: true
          description: "decrypted last four of SSN from InsuranceAppEncryptedLastFour"
        lastUpdated:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was last updated"
        correlationId:
          type: string
          description: I
            A client generated correlation string which can be used to track requests/transactions through the FICUS system. This value will match the value specified in theX-CORRELATION-ID header in the request, if one was provided (otherwise it is system generated).
      example:
        code:○
        message: Success
        apiVer: "2.0.0"
        correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"

    insuranceApplication:
      type: object
      required:
        - insuranceAppId
        - consumer
        - coreProduct
        - insuranceForm
        - recordState
        - insuranceAppVersion
        - complete
        - submittedDate
        - createdDate
        - progress
        - segments
        - insuranceAppLastFourSSN
        - lastUpdated
        ode
        - message
        - apiVer
      properties:
        insuranceAppId:
          type: string
          description: "FICUS internal reference ID for Insurance Application"
        consumer:
          $ref: "#/components/schemas/consumerInfo"
          description: "[READ-ONLY] Consumer info retrieved from consumer profile service for Insurance Application"
        coreProduct:
          $ref: "#/components/schemas/productInfo"
          description: "[READ-ONLY]"
        insuranceForm:
          $ref: "#/components/schemas/insuranceFormInfo"
          description: "[READ-ONLY] Subset of Insurance Form data, used to include Insurance Form information within Insurance Application information."
        recordState:
          type: string
          description: "[READ-ONLY] Record state for the Insurance Application. 'In Progress'.'Abandoned', 'Pending Decision', etc"
        insuranceAppVersion:
          type: number
          description: "[READ-ONLY] Version of Insurance Application JSON"
        complete:
          type: boolean
          description: "[READ-ONLY] Indicator if all segments of application are complete"
        submittedDate:
          type: string
          nullable: true
          description: "[READ-ONLY] Timestamp of when the Application was Submitted, if ever"
        createdDate:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was first started"
        progress:
          $ref: "#/components/schemas/progress"
          description: "[READ-ONLY] insurance progress JSON object"
        segments:
          type: array
          items:
            $ref: "#/components/schemas/insuranceAppSegment"
          description: "collection of insurance segments"
        insuranceAppLastFourSSN:
          type: string
          nullable: true
          description: "decrypted last four of SSN from InsuranceAppEncryptedLastFour"
        lastUpdated:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was last updated"
        correlationId:
          type: string
          description: I
            A client generated correlation string which can be used to track requests/transactions through the FICUS system. This value will match the value specified in theX-CORRELATION-ID header in the request, if one was provided (otherwise it is system generated).
      example:
        code:○
        message: Success
        apiVer: "2.0.0"
        correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"

    insuranceApplicationCancel:
      type: object
      required:
        - insuranceAppId
      properties:
        insuranceAppId:
          type: string
          description: "FICUS internal reference ID for Insurance Application"

    insuranceApplicationSubmit:
      type: object
      required:
        - insuranceAppId
        - consumer
        - coreProduct
        - insuranceForm
        - recordState
        - insuranceAppVersion
        - complete
        - submittedDate
        - createdDate
        - progress
        - segments
        - insuranceAppLastFourSSN
        - lastUpdated
        ode
        - message
        - apiVer
      properties:
        insuranceAppId:
          type: string
          description: "FICUS internal reference ID for Insurance Application"
        consumer:
          $ref: "#/components/schemas/consumerInfo"
          description: "[READ-ONLY] Consumer info retrieved from consumer profile service for Insurance Application"
        coreProduct:
          $ref: "#/components/schemas/productInfo"
          description: "[READ-ONLY]"
        insuranceForm:
          $ref: "#/components/schemas/insuranceFormInfo"
          description: "[READ-ONLY] Subset of Insurance Form data, used to include Insurance Form information within Insurance Application information."
        recordState:
          type: string
          description: "[READ-ONLY] Record state for the Insurance Application. 'In Progress'.'Abandoned', 'Pending Decision', etc"
        insuranceAppVersion:
          type: number
          description: "[READ-ONLY] Version of Insurance Application JSON"
        complete:
          type: boolean
          description: "[READ-ONLY] Indicator if all segments of application are complete"
        submittedDate:
          type: string
          nullable: true
          description: "[READ-ONLY] Timestamp of when the Application was Submitted, if ever"
        createdDate:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was first started"
        insuranceAppLastFourSSN:
          type: string
          nullable: true
          description: "decrypted last four of SSN from InsuranceAppEncryptedLastFour"
        lastUpdated:
          type: string
          description: "[READ-ONLY] Timestamp of when the Application was last updated"
        correlationId:
          type: string
          description: 1
            A client generated correlation string which can be used to track requests/transactions through the FICUS system. This value will match the value specified in theX-CORRELATION-ID header in the request, if one was provided (otherwise it is system generated).
      example:
        node:○
        message: Success
        apiVer: "2.0.0"
        correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"

    consumerInfo:
      type: object
      required:
        - consumerId
        - memberNumber
        - email
        - firstName
        - lastName
        - userId
      properties:
        consumerId:
          type: string
        memberNumber:
          type: string
          nullable: true
        >>>)];
          type: string
        firstName:
          type: string
        lastName:
          type: string
        userId:
          type: string

    productInfo:
      type: object
      required:
        - productId
        ` >>>>
        - version
        - category
        - type
        - subtype
        - tenantId
      properties:
        productId:
          type: string
        >>>>;
          type: string
          nullable: true
        version:
          type: number
          nullable: true
        category:
          type: string
          nullable: true
        type:
          type: string
          nullable: true
        subtype:
          type: string
          nullable: true
        tenantId:
          type: string

    progress:
      type: object
      required:
        - sectionsCount
        - sectionsComplete
        - sectionsRequired
        - segmentsCount
        - segmentsComplete
        - segmentsRequired
        - currentSection
        - currentSegment
        - currentSegmentCode
        - currentProgItemCode
        - progressItemList
      properties:
        sectionsCount:
          type: number
        sectionsComplete:
          type: number
        sectionsRequired:
          type: number
        segmentsCount:
          type: number
        segmentsComplete:
          type: number
        segmentsRequired:
          type: number
        currentSection:
          type: number
        currentSegment:
          type: number
        currentSegmentCode:
          type: string
          nullable: true
        currentProgItemCode:
          type: string
          nullable: true
        progressItemList:
          type: array
          items:
            $ref: "#/components/schemas/progressItem"

    progressItem:
      type: object
      required:
        - progressItemTitle
        - arialabel
        - progressItemCode
        - isComplete
        - active
        - display
        - startTimestamp
        - completeTimestamp
        - progressSegmentCount
        - progressSegmentsComplete
      properties:
        progressItemTitle:
          type: string
        ariaLabel:
          type: string
        progressItemCode:
          type: string
        isComplete:
          type: boolean
        active:
          type: boolean
        display:
          type: boolean
        startTimestamp:
          type: string
          nullable: true
        completeTimestamp:
          type: string
          nullable: true
        progressSegmentCount:
          type: number
        progressSegmentsComplete:
          type: number
        sectionNumber:
          type: number
        segments:
          type: array
          items:
            $ref: "#/components/schemas/progressItemSegment"

    progressItemSegment:
      type: object
      required:
        - segmentNumber
        - navigationTitle
        - isComplete
        - active
      properties:
          segmentNumber:
            type: number
          navigationTitle:
            type: string
          isComplete:
            type: boolean
          active:
            type: boolean


    insuranceFormInfo:
      type: object
      required:
        - formId
        - formName
        - formVersion
      properties:
        formId:
          type: string
        formName:
          type: string
        formVersion:
          type: string

    phoneNumber:
      type: object
      required:
        - number
        - typeId
        - typeName
        - isPrimary
      properties:
        number:
          type: string
        typeId:
          type: number
        typeName:
          type: string
        isPrimary:
          type: boolean

    insuranceFieldsDataField:
      type: object
      required:
        - Name
        - Value
      properties:
        Name:
          type: string
          description: "Code for the Data Field the value is for."
        Value:
          type: string
          description: "String value of the data field."

    dataFieldValue:
      type: object
      required:
        - fieldCode
        - value
      properties:
        fieldCode:
          type: string
          description: "Code for the Data Field the value is for."
        >>]>>;
          type: string
          nullable: true
          description: "String value of the data field."

    insuranceAppSegment:
      type: object
      required:
        - segmentId
        - segmentTitle
        - insuranceAppId
        - exposition
        - sectionNumber
        - segmentNumber
        - segmentCode
        - progressItemCode
        - presentationOrder
        - hidden
        - required
        - completed
        - visited
        - prefilled
        - prefillSources
        - segmentJSON
        - confirmationExpositionJSON
        - lastUpdated
        - createdBy
        - updatedBy
        - fieldGroupCount
        - fieldGroups
        - captchaRequired
      properties:
        segmentId:
          type: string
        segmentTitle:
          type: string
        insuranceAppId:
          type: string
        sectionNumber:
          type: number
        segmentNumber:
          type: number
        segmentCode:
          type: string
        progressItemCode:
          type: string
          nullable: true
        presentationOrder:
          type: number
        hidden:
          type: boolean
        required:
          type: boolean
        completed:
          type: boolean
        visited:
          type: boolean
        prefilled:
          type: boolean
        exposition:
          type: array
          items:
            $ref: "#/components/schemas/exposition"
        prefillSources:
          type: string
          nullable: true
        segmentJSON:
          type: string
        confirmationExpositionJSON:
          type: string
          nullable: true
        lastUpdated:
          type: string
        createdBy:
          type: string
          nullable: true
        updatedBy:
          type: string
          nullable: true
        fieldGroupCount:
          type: number
        fieldGroups:
          type: array
          items:
            $ref: "#/components/schemas/fieldGroup"
        captchaRequired:
          type: boolean
          description: "[READ-ONLY] If captcha is required when updating the segment"

    insuranceSegmentJsonObj:
      type: object
      required:
        - segmentId
        - segmentTitle
        - insuranceAppId
        - sectionNumber
        - segmentNumber
        - segmentCode
        - progressItemCode
        - hidden
        - required
        - isComplete
        - visited
        - prefilled
        - prefillSources
        - segmentJSON
        - confirmationExpositionJSON
        - lastUpdated
        - createdBy
        - updatedBy
        - exposition
        - postExposition
        - progressTo
        - fieldGroups
      properties:
        segmentId:
          type: string
        segmentTitle:
          type: string
        insuranceAppId:
          type: string
        sectionNumber:
          type: number
        segmentNumber:
          type: number
        segmentCode:
          type: string
        progressItemCode:
          type: string
        hidden:
          type: boolean
        required:
          type: boolean
        isComplete:
          type: boolean
        visited:
          type: boolean
        prefilled:
          type: boolean
        prefillSources:
          type: string
          nullable: true
        segmentJSON:
          type: string
        confirmationExpositionJSON:
          type: string
          nullable: true
        lastUpdated:
          type: string
        createdBy:
          type: string
          nullable: true
        updatedBy:
          type: string
          nullable: true
        exposition:
          type: array
          items:
            $ref: "#/components/schemas/exposition"
        postExposition:
          type: array
          items:
            $ref: "#/components/schemas/postExposition"
        progressTo:
          type: array
          items:
            $ref: "#/components/schemas/progressTo"
        fieldGroups:
          type: array
          items:
            $ref: "#/components/schemas/fieldGroup"

    exposition:
      type: object
      required:
        - order
        - content
      properties:
        order:
          type: number
        content:
          type: string

    destination:
      type: object
      required:
        - destination
        - rules
      properties:
        destination:
          type: string
        >>]>>;
          type: array
          items:
            $ref: "#/components/schemas/rule"

    >>]>;
      type: object
      required:
        - field
        - value
      properties:
        field:
          type: string
        >>]>>;
          type: string
        evaluate:
          type: string

    postExposition:
      type: object
      required:
        - order
        - content
      properties:
        order:
          type: number
        content:
          type: string
        destinations:
          type: array
          items:
            $ref: "#/components/schemas/destination"

    progressTo:
      type: object
      required:
        - destination
        - rules
      properties:
        destination:
          type: string
        >>]>>;
          type: array
          items:
            $ref: "#/components/schemas/rule"

    fieldGroup:
      type: object
      required:
        - groupCode
        - groupTitle
        - groupSubTitle
        - groupType
        - arialabel
        - helpText
        - isComplete
        - presentationOrder
        - hidden
        - disabled
        - required
        - dataFields
      properties:
        groupCode:
          type: string
        groupTitle:
          type: string
        groupSubTitle:
          type: string
        groupType:
          type: string
        arialabel:
          type: string
        helpText:
          type: string
        isComplete:
          type: boolean
        presentationOrder:
          type: number
        hidden:
          type: boolean
        disabled:
          type: boolean
        required:
          type: boolean
        dataFields:
          type: array
          items:
            $ref: "#/components/schemas/dataField"
        exposition:
          type: array
          items:
            $ref: "#/components/schemas/exposition"
        presentationRules:
          type: array
          items:
            $ref: "#/components/schemas/presentationRule"

    dataField:
      type: object
      required:
        - fieldCode
        - fieldLabel
        - helpText
        - placeholder
        - presentationOrder
        - hidden
        - usage
        - disabled
        - required
        - fieldType
        - maxLength
        - default
        - value
      properties:
        fieldCode:
          type: string
        fieldLabel:
          type: string
        label:
          type: string
        helpText:
          type: string
        placeholder:
          type: string
        presentationOrder:
          type: number
        hidden:
          type: boolean
        usage:
          type: string
        disabled:
          type: boolean
        required:
          type: boolean
        fieldType:
          type: string
        regex:
          type: string
        maxLength:
          type: number
        default:
          type: string
        >>]>>;
          type: string
        options:
          type: array
          items:
            $ref: "#/components/schemas/dataFieldOption"
        exposition:
          type: array
          items:
            $ref: "#/components/schemas/dataFieldExposition"
        presentationRules:
          type: array
          items:
            $ref: "#/components/schemas/presentationRule"
        sectionNumber:
          type: number
        segmentNumber:
          type: number
        dataFieldSize:
          type: number

    dataFieldOption:
      type: object
      required:
        - order
        - label
        - hidden
        - disabled
      properties:
        key:
          type: string
        order:
          type: number
        label:
          type: string
        hidden:
          type: boolean
        disabled:
          type: boolean
        >>]>>;
          type: string
        optionType:
          type: string
        values:
          type: object
        placeholder:
          type: string

    dataFieldExposition:
      type: object
      required:
        - order
        - content
      properties:
        order:
          type: number
        content:
          type: string

    presentationRule:
      type: object
      required:
        - field
        - value
        - hidden
        - required
      properties:
        field:
          type: string
        >>]>>;
          type: string
        hidden:
          type: boolean
        required:
          type: boolean
        disabled:
          type: boolean

    insuranceAppData:
      type: array
      items:
        $ref: "#/components/schemas/dataFieldValue"
        required: true
      description: "[REQUIRED] Collection of the Data Field values."

    newInsuranceAppData:
      type: object
      required:
        - action
        - mode
        - currentSection
        - currentSegment
        - dataValues
      properties:
        action:
          type: string
          description: "[REQUIRED] Action to take(Forward, Back, JumpTo, SeekToEnd)"
        mode:
          type: string
          description: "[REQUIRED] Current application mode(Edit or Save)"
        currentSection:
          type: number
          description: "[REQUIRED] Current section number"
        currentSegment:
          type: number
          description: "[REQUIRED] Current segment number"
        requestedSection:
          type: number
          description: "Section to to JumpTo"
        requestedSegment:
          type: number
          description: "Segment to JumpTo"
        dataValues:
          type: array
          items:
            $ref: "#/components/schemas/dataFieldValue"
            required: true
          description: "[REQUIRED] Collection of the Data Field values."

    LifeQuoteProduct:
      type: object
      properties:
        productCode:
          type: string
          description: "Name of the product quoted."
          example: "2016 SITERM80"
        displayName:
          type: string
          description: "Display name of product."
          example: "SIT"
        productType:
          type: string
          example: "Term"
        productCategory:
          type: string
          example: "Simplified Issue Term"
        lineOfBusiness:
          type: string
          example: "Life"
        productDescription:
          type: string
          example: "SI Term to Age 80"
        isApplyOnline:
          type: boolean
          example: true
        perLifeMaxCoverage:
          type: string
          example: "1000000"
        productCategoryMaxCoverage:
          type: string
          example: "1000000"
        errors:
          type: array
          items:
            type: object
            properties:
              code:
                type: string
              description:
                type: string
        billingMethods:
          type: array
          items:
            type: string
            example: "ACH, AutomaticWithdraw, CheckFree, CouponBilling, CreditCard, DirectBill, FamilyGroup, GovernmentAllotment, ListBill, NotBilled, PAC, StatementByMail"
        billingFrequencies:
          type: array
          items:
            type: string
            example: "Monthly, Quarterly, Semiannual, Annual"
        coverageOptions:
          type: array
          items:
            $ref: "#/components/schemas/LifeQuoteCoverageOption"

    LifeQuoteCoverageOption:
      type: object
      properties:
        productCode:
          type: string
          description: "Name of the product this specific coverage is for."
          example: "2016 SITERM80"
        coverage:
          type: number
          description: "Coverage amount this quote is for."
        premium:
          type: array
          items:
            type: object
            properties:
              amount:
                type: number
                description: "Cost of coverage when paying at this frequency."
              frequency:
                type: string
                description: "Billing frequency for this cost."

    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃
    ## Request Schemas
    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃

    LifeQuoteRequest:
      type: object
      required:
        - stateAbbr
        - sexAtBirth
        - dateOfBirth
      properties:
        productCode:
          type: string
          description: I
            optional, Life Insurance Product Code for quote. If not provided, either a coreProductId or coreProductFormId must be provided.
          example: "2017 SITERM BRIDGED"
        coreProductId:
          type: string
          description: I
            optional, coreProductId for quote. If provided, Life Insurance Product Code configured in core product is used to request the quote.
            If not provided, and Life Insurance Product Code is not provided, coreProductFormId must be provided to find the core product to use
            to read the configured Life Insurance Product Code to use for the quote.
        coreProductFormId:
          type: string
          description: I
            optional, coreProductFormId for quote. If provided, Life Insurance Product Code
            If not provided, and neither Life Insurance Product Code or Core Product ID is provided, and error will be returned.
          example: "85C81F31-D266-4858-ABF1-C7A71C77C7D0"
        contractNumber:
          type: string
          description: I
            optional, 8 character contract number of the credit union the applicant was referredby.
          example: "04502863"
        stateAbbr:
          type: string
          description: I
            Required, two character abbreviation for the state of residence of the applicant.
          example: "WI"
        sexAtBirth:
          type: string
          description: I
            Required, 'Male' or 'Female' to indicate the sex of the applicant at birth. Lower orupper case 'M' or 'F' also accepted.
          example: "M"
        dateOfBirth:
          type: string
          format: YYYY-MM-DD
          description: I
            Required, date of birth of the applicant in a YY-MM-DD format. MM/DD/Y format also accepted.
          example: "1990-12-31"
        tobaccoUse:
          type: boolean
          description: I
            Optional, Boolean indicator if applicant uses tobacco products.
          example: false
        coverageInterval:
          type: number
          description: I
            optional, Interval between coverage amounts to include in quote. Defaults to 1000 dollars.
          example: 10000
        minCoverage:
          type: number
          description: I
            Optional, Minimum coverage amount to include in quote.
          example: 10000
        maxCoverage:
          type: number
          description: I
            Optional, Maximum coverage amount to include in quote.
          example: 300000

    LifeCreateAppRequest:
      type: object
      required:
        - productCode
        - coverage
        - stateAbbr
        - sexAtBirth
        - dateOfBirth
      properties:
        productCode:
          type: string
          description: I
            Required, Life Insurance Product Code for the coverage provided.
          example: "2016 SITERM80"
        contractNumber:
          type: string
          description: 1
            optional, 8 character contract number of the credit union the applicant was referredby.
          example: "04502863"
        stateAbbr:
          type: string
          description: 1
            Required, two character abbreviation for the state of residence of the applicant.
          example:"WI"
        sexAtBirth:
          type: string
          description: 1
            Required, 'Male' or 'Female' to indicate the sex of the applicant at birth. Lower orupper case 'M' or 'F' also accepted.
          example: "M"
        dateOfBirth:
          type: string
          format: YY-MM-DD
          description: 1
            Required, date of birth of the applicant in a YY-MM-DD format. MM/DD/Y format also accepted.
          example: "1990-12-31"
        tobaccoUse:
          type: boolean
          description: I
            Optional, Boolean indicator if applicant uses tobacco products.
          example: false
        billingMethods:
          type: string
          description: I
            Optional, [ACH, CreditCard] are the only options currently supported.
          example: "ACH"
        billingFrequency:
          type: string
          description: I
            Optional, [Monthly, Quarterly, Semiannual, Annual] frequencies supported.
          example: "Monthly"
        coverage:
          type: number
          description: I
            Required, Coverage amount selected.
          example: 50000
        captchaRequired:
          type: boolean
          description: I
            optional, defaults to true, indicates if a captcha should be required for the application.


    StartAppRequest:
      type: object
      required:
        - productCode
        - coverageAmount
        - applicant
        - appExperience
      properties:
        productCode:
          type: string
          description: I
            Required, Life Insurance Product Code for the coverage provided.
          example: "2016 SITERM80"
        coverageAmount:
          type: number
          description: I
            Required, Coverage amount selected.
          example: 50000
        riders:
          type: array
          items:
            $ref: "#/components/schemas/StartAppRequestRiders"
          description: I
            optional, Collection of up to 10 riders the applicant desires along with the primaryinsurance.
        applicant:
          $ref: "#/components/schemas/StartAppRequestApplicant"
        beneficiaries:
          type: array
          items:
            $ref: "#/components/schemas/StartAppRequestBeneficiaries"
          description: I
            Optional, Collection of up to 4 beneficiaries to be included in the application.
        contractNumber:
          type: string
          description: I
            optional, 8 character contract number of the credit union the applicant was referred
          example: "04502863"
        tobaccoUse:
          type: boolean
          description: I
            Optional, Boolean indicator if applicant uses tobacco products.
          example: false
        channel:
          type: string
          description: I
            Optional, [Web, Phone] are the only options currently supported.
          example: "Web"
        bestTimeToCall:
          type: string
          description: I
            Optional, [ Morning, Afternoon, Evening, AM, PM ] currently not used.
          example: "PM"
        underwritingClass:
          type: string
          description: 1
            optional, [ Preferred Non-Tobacco, Preferred Tobacco, Standard Non-Tobacco, StandardTobacco 」
            Underwriting class to start the application with.
            Defaults to Standard Non-Tobacco or Standard Tobacco depending on the tobacco use setting.
          example: "Standard"
        agentId:
          type: string
          description: 1
            Optional, ID of the agent.
          example: "20401"
        offerAgentId:
          type: string
          description: 1
            Optional, currently not used.
          example: "20401"
        externalTrackingId:
          type: string
          description: 1
            Optional, external identifier for the application.
          example: "TRM-1293-19837"
        appSource:
          type: string
          description: 1
            Optional, identifies the source of the application.
          example: "ConsumerApplicationService"
        billingMethod:
          type: string
          description: I
            Optional, [ACH] is the only option currently supported.
          example: "ACH"
        billingFrequency:
          type: string
          description: I
            Optional, [Monthly, Quarterly, Semiannual, Annual] frequencies supported.
          example: "Monthly"
        createDocuments:
          type: boolean
          description: I
            Optional, defaults to true, ask CAS to generate the application documents
        appExperience:
          type: string
          >>>>;
            - "DTC"
            - "AA"
          description: 1
            Required, controls which type of application experience is started.
              - 'DTC' - Direct-To-Consumer: a session token is generated and required for all subsequent requests.
              - 'AA' - Agent-Assisted: no session token is generated; agent identity is verifiedvia JWT.
          example: "DTC"
        agentSite:
          type: string
          description: I
            Optional, currently not used.
        marketingSequenceNumber:
          type: string
          description: I
            Optional, currently not used.
        replacementIndicator:
          type: boolean
        captchaRequired:
          type: boolean
          description: I
            optional, defaults to true, indicates if a captcha should be required for the application.
        >>]>;
          type: object
          properties:
            successRedirectUrl:
              type: string
              description: I
                Optional, URL of the web page to redirect user to upon successful application.
            declineRedirectUrl:
              type: string
              description: I
                Optional, URL of the web page to redirect user to if the application is declined.
            startOverUrl:
              type: string
              description: 1
                Optional, URL of the web page to redirect user to if they need to start over with a new application.
            sourceUrl:
              type: string
              description: 1
                Optional, URL of the web the partner or credit union site the user originally came from.
            prescriptionDeclineRedirectUrl:
              type: string
              description: I
                Optional, URL of the web page to redirect user to if underwriting of the application is declined.
        phoneNumbers:
          type: object
          properties:
            headerPhoneNumber:
              type: string
              description: I
                Optional, Phone number to display in the header of the web site.
            contactPhoneNumber:
              type: string
              description: I
                Optional, Contact Phone number to display on web pages.
            confirmationPhoneNumber:
              type: string
              description: 1
                Optional, Phone number to display on the Summary page of successful applications.
            declinePhoneNumber:
              type: string
              description: 1
                Optional, Phone number to display on the Summary page of declined applications.
        partner:
          type: object
          properties:
            partnerCode:
              type: string
              description: 1
                Optional, Name of partner organization application originated from.
            contractNumber:
              type: string
              description: 1
                Optional, TruStage 8-Digit contract number for the partner organization application originated from.
            organizationNumber:
              type: string
              description: 1
                Optional, TruStage organization number for the partner organization application originated from.
        creditUnion:
          type: object
          properties:
            partnerCode:
              type: string
              description: I
                Optional, Name of the Credit Union the application originated from.
            contractNumber:
              type: string
              description: I
                Optional, TruStage 8-Digit contract number for the Credit Union the application originated from.
            organizationNumber:
              type: string
              description: I
                Optional, TruStage organization number for the Credit Union the application originated from.
        >>>;
          type: object
          properties:
            quoteId:
              type: string
              description: I
                Optional, currently not used.
        web:
          type: object
          properties:
            userId:
              type: string
              description: I
                Optional, currently not used.
            sessionId:
              type: string
              description: I
                Optional, currently not used.
            abTestingParameter:
              type: string
              description: I
                Optional, currently not used.
            deviceId:
              type: string
              description: I
                Optional, currently not used.
        analytics:
          type: object
          properties:
            source:
              type: string
              description: I
                Optional, currently not used.
            media:
              type: string
              description: I
                Optional, currently not used.
            campaign:
              type: string
              description: I
                Optional, currently not used.
            content:
              type: string
              description: I
                Optional, currently not used.
            keyword:
              type: string
              description: I
                Optional, currently not used.


    StartAppRequestApplicant:
      type: object
      required:
        - gender
        - dateOfBirth
        - state
        - postalCode
      properties:
        personId:
          type: string
          description: I
            Optional, External Identifier for the applicant.
        firstName:
          type: string
          description: I
            Optional to start an application, First name of the the applicant.
        middleName:
          type: string
          description: I
            Optional, Middle name of the the applicant.
        lastName:
          type: string
          description: I
            optional to start an application, Last name (family name, surname) of the the applicant.
        suffix:
          type: string
          description: I
            Optional suffix for the applicants name.
        address1:
          type: string
          description: I
            optional to start an application, First line of the applicant's residential address.
        address2:
          type: string
          description: I
            Optional, Second line of the applicant's residential address.
        address3:
          type: string
          description: I
            Optional, Third line of the applicant's residential address.
        city:
          type: string
          description: I
            Optional to start an application, City where the applicant resides.
        state:
          type: string
          description: I
            Required unless a Postal Code is provided, two character abbreviation for the state of residence of the applicant.
          example:"WI"
        postalCode:
          type: string
          description: I
            Required unless a State of residence is provided, 5 digit postal code for the residence of the applicant.
          example: "53705"
        gender:
          type: string
          description: I
            Required, 'Male' or 'Female' to indicate the sex of the applicant at birth. Lower orupper case 'M' or 'F' also accepted.
          example: "M"
        dateOfBirth:
          type: string
          format: YY-MM-DD
          description: 1
            Required, date of birth of the applicant in a YY-MM-DD format. MM/DD/Y format
          example: "1990-12-31"
        age:
          type: integer
          description: I
            Optional, Current age of the applicant in years, positive integer value.
        phoneNumber:
          type: string
          description: 1
            Optional, Contact phone number of the applicant.
        emailAddress:
          type: string
          description: 1
            Optional, Contact email address of the applicant.
        socialSecurityNumber:
          type: string
          description: 1
            optional, Social Security Number (SSN), or Tax Identification Number (TIN), of the applicant.

    StartAppRequestBeneficiaries:
      type: object
      required:
        - firstName
        - lastName
        - relationship
      properties:
        firstName:
          type: string
          description: I
            Optional to start an application. First name of the the applicant.
        middleName:
          type: string
          description: I
            Optional. Middle name of the the applicant.
        lastName:
          type: string
          description: I
            optional to start an application. Last name (family name, surname) of the the applicant.
        suffix:
          type: string
          description: I
            Optional. Suffix for the applicants name.
        relationship:
          type: string
          description: 1
            Required. One of the following values: Spouse, Child, Friend, Grandchild, Parent, Partner, Sibling, Grandparent, Relative, Stepchild, Stepparent, Charity, Church, College, Organization, School, Trust, Estate.
        type:
          type: string
          description: 1
            optional. Defaults to 'Person' if not provided. One of the following values: Person, Organization, Trust, Estate.
        designation:
          type: string
          description: 1
            Optional. Defaults to 'Primary' if not provided. One of the following values: Primary, Contingent.
        allocationPercentage:
          type: integer
          description: 1
            Optional. currently not used.

    StartAppRequestRiders:
      type: object
      required:
        ` >>>>
        - productCode
        - coverage
      properties:
        >>>>;
          type: string
          description: I
            Required. Name of the rider, as shown to the applicant.
        productCode:
          type: string
          description: I
            Required. Internal Product Code of the rider, used to reference the specific product.
        coverage:
          type: integer
          description: 1
            Required. Coverage amount (in dollars) desired by the applicant for this specific rider.


    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃
    ## Response Schemas
    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃

    LifeQuoteResponse:
      type: array
      items:
        $ref: "#/components/schemas/LifeQuoteProduct"

    ApplicationQuoteResponse:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/applicationquoteResponse"

    responseBasic:
      type: object
      required:
        - result
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"

    responseAppSummary:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/insuranceAppSummary"

    responseInsuranceApplication:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/insuranceApplication"

    responseNewInsuranceApplication:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/newInsuranceApplication"


    responseInsuranceApplicationSubmit:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/insuranceApplicationSubmit"

    responseInsuranceApplicationCancel:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/insuranceApplicationCancel"

    responseInsuranceApplicationStart:
      type: object
      properties:
        applicationId:
          type: string
          description: I
            A unique ID string that identifies the application.  Included in all Success responses.
        >>];
          type: string
          description: 1
            A URL which the user's browser can be redirected to in order to complete the application.


    responseServiceInfo:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: "#/components/schemas/resultInfo"
        payload:
          $ref: "#/components/schemas/serviceInfo"

    InsuranceCarriersResponse:
      type: array
      items:
        type: string
      description: An array of insurance carriers.

    CreateIframeResponse:
      type: string
      description: "The URL to be referenced within the iframe component in the web app"
      example: "https: /www.chase-payment-hosted-pay-var.com/hpf/1_1?uID=46388DCB40269CDE2301D97BDCAA47CO&sessionId=111-11-1111"


    GetCreditCardPaymentResponse:
      type: object
      properties:
        FIELD-PAYMENT-CC-FIRST-NAME:
          type: string
          description: "First name of credit card owner"
          example: "Sam"
        FIELD-PAYMENT-CC-LAST-NAME:
          type: string
          description: "Last name of credit card owner"
          example: "Smith"
        FIELD-PAYMENT-CC-CUSTOMER-REF-NUMBER:
          type: string
          description: "Customer profile ID for the payment"
          example: "257073894"
        FIELD-PAYMENT-CC-MASKED-NUMBER:
          type: string
          description: "The masked credit card number, only showing the last four digits unmasked"
          example: "xxxxxxxxx6557"
        FIELD-PAYMENT-CC-CARD-TYPE:
          type: string
          description: "The type of credit card"
          example: "Discover"
        FIELD-PAYMENT-CC-EXPIRATION-DATE:
          type: string
          description: "The expiration date of the credit card, in format MMY"
          example:"0125"
        FIELD-PAYMENT-CC-UID:
          type: string
          description: "The credit card payment process token"
          example: "BC54F548A3212FDA4C7497D4870FB4BC"

＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃
    ## SubComponent Schemas
    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃

    >>>>>;
      type: object
      required:
        ode
        - message
        - timestamp
      properties:
        code:
          type: string
          description: 1
            A unique error code string generally in all capital letters consisting of 2 to 4 abbreviations separated by underscores that identify the specific type of error. These should beeasily human readable.
        message:
          type: string
          description: 1
            Textual error message describing the error that occurred.
        timestamp:
          type: string
          format: dateTime
          description: 1
            timestamp of when the error was detected so that multiple errors might be ordered.

    resultInfo:
      type: object
      required:
        node
        - message
        - apiVer
      properties:
        code:
          type: integer
          format: int32
          description: 1
            Numeric result code, zero (O) for SUCCESS, non-zero on FAILURE.  Generally indicatesthe class of error:
              - 100 - Missing Data
              - 200 - Invalid Data
              - 300 - Inconsistent Data (Invalid state, etc.)
              - 400 - Unexpected State
        message:
          type: string
          description: I
            A user readable message indicating the error that occurred, or the text 'SUCCESS'.
        errors:
          type: array
          items:
            $ref: "#/components/schemas/error"
        itemTotal:
          type: integer
          description: 1
            Total number of items matching any query criteria specified in the request.
            Included only in list responses.
        page:
          type: integer
          description: 1
            Page number for the items listed, assuming the specified pageSize, starting at 1.
            Included only in list responses for requests that support pagination.
        pageSize:
          type: integer
          description: 1
            Number of items listed per page. Defaults to 25.
            Included only in list responses for requests that support pagination.
        pageTotal:
          type: integer
          description: I
            Total number of pages for the items listed, assuming the specified pageSize.
            Included only in list responses for requests that support pagination.
        nextPageUrl:
          type: string
          description: I
            URL for the next page, if any.
            Included only in list responses for requests that support pagination.
        prevPageUrl:
          type: string
          description: I
            URL for the previous page, if any.
            Included only in list responses for requests that support pagination.
        apiVer:
          type: string
          description: I
            Semantic version of the API. Provided to determine any release specific changes to the API within the same API Version Number
        correlationId:
          type: string
          description: 1
            A client generated correlation string which can be used to track requests/transactions
            through the FICUS system. This value will match the value specified in the X-CORRELATION-ID
            header in the request, if one was provided (otherwise it is system generated).
      example:
        code:○
        message: Success
        apiVer: "2.0.0"
        correlationId: "4f5df502-3e26-4f21-a738-b91ca9243b1f"

    ApiError:
      type: object
      required:
        ode
        - message
        - timestamp
      properties:
        source:
          type: string
          description: property name that triggered the validation error.
        code:
          type: string
          description: >-
            Code for validation error. Can be used for application logic or
            i18n.
        message:
          type: number
          description: Description for the validation error.
        timestamp:
          type: string
          description: ISO timestamp in GMT when the error happened.

    ApiResponseResult:
      type: object
      properties:
        code:
          type: number
        message:
          type: string
        apiVer:
          type: string
        correlationId:
          type: string
        errors:
          type: array
          items:
            $ref: '#/components/schemas/ApiError*
        itemTotal:
          type: number
        page:
          type: number
        pageSize:
          type: number
        pageTotal:
          type: number

    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃
    ## Voice Signature Schemas
    ＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃＃

    VoiceSessionEventType:
      type: string
      description: 1
        The type of voice signature session event.
      >>>>;
        - SignedDocumentFilesAvailable
        - VoiceRecordingFileAvailable
        - DocumentSignaturesComplete
        - SignatureSessionCanceled
        - VoiceRecordingStarted
        - VoiceRecordingComplete
        - SignatureSessionArchived
        - VoiceRecordingCanceled
        - SignatureSessionInvalidated

    VoiceSessionMetadata:
      type: object
      required:
        - policyNumber
        - applicationId
        - productCode
        - issueState
      properties:
        policyNumber:
          type: string
          description: I
            The policy number associated with the voice signature session.
        applicationId:
          type: string
          description: I
            The insurance application ID associated with the session.
        productCode:
          type: string
          description: I
            The product code for the insurance product.
        issueState:
          type: string
          description: I
            The state in which the policy is being issued.
        correlationId:
          type: string
          description: I
            Optional correlation ID appended to the metadata on success.

    UpdateVoiceSessionCallbackRequest:
      type: object
      required:
        - specVersion
        - type
        - source
        - subject
        - id
        - time
        - dataContentType
        - dataSchema
        - data
      properties:
        specVersion:
          type: string
          description: I
            The version of the CloudEvents specification used by the event.
        type:
          $ref: '#/components/schemas/VoiceSessionEventType'
        source:
          type: string
          description: I
            The source system that generated the event.
        subject:
          type: string
          description: I
            The subject of the event.
        id:
          type: string
          description: I
            Unique identifier for the event.
        time:
          type: string
          format: date-time
          description: I
            ISO 8601 timestamp of when the event occurred.
        dataContentType:
          type: string
          description: I
            The content type of the data payload (e.g., application/json).
        dataSchema:
          type: string
          description: 1
            URI of the schema that the data payload adheres to.
        data:
          type: object
          required:
            - providerCallld
            - signatureSessionId
            - metadata
          properties:
            providerCallId:
              type: string
              description: 1
                The provider's unique call identifier.
            signatureSessionId:
              type: integer
              description: 1
                The unique identifier for the voice signature session.
            metadata:
              $ref: '#/components/schemas/VoiceSessionMetadata'

    UpdateVoiceCallbackSuccessResponse:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: '#/components/schemas/resultInfo*
        payload:
          $ref: '#/components/schemas/VoiceSessionMetadata'

    GetCurrentVoiceEventStatus:
      type: object
      required:
        - id
        - phoneNumber
        - accessCode
        - eventStatus
      properties:
        id:
          type: integer
          description: I
            The voice signature session ID.
        phoneNumber:
          type: string
          description: I
            The phone number to call for the voice signature session.
        accessCode:
          type: string
          description: I
            The access code for the voice signature session.
        eventStatus:
          $ref: '#/components/schemas/VoiceSessionEventType'

    GetCurrentVoiceEventStatusResponse:
      type: object
      required:
        - result
        - payload
      properties:
        result:
          $ref: '#/components/schemas/resultInfo*
        payload:
          $ref: '#/components/schemas/GetCurrentVoiceEventStatus'

```
<!-- CODESCAN_FILE_END -->

---

### 3. `InsuranceApp/api/README.txt`

<!-- CODESCAN_FILE_START path="InsuranceApp/api/README.txt" type=".txt" size="985" lines="21" chars="985" startLine="4797" endLine="4821" -->
```txt
The OpenAPI specifications are written using yaml, and should be edited and viewed
by using Visual Studio Code, with the Swagger Viewer extension, by Arjun G (or other
Swagger viewer extensions if desired).  Once the .yaml file has been opened in
Visual Studio Code you can use the following command to open the Swagger Viewer for
the file:

    'Shift' + 'Alt' + 'p'


These OpenAPI specification files can also be viewed and edited in the Swagger Editor,
which can be downloaded from https://swagger.io, or it is possible to use the online
version of the editor and upload the file to there
(see https://swagger.io/tools/swagger-editor/ and click the "Live Demo" button).

The swagger editor is a bit nicer in that if there are any formatting errors with the
yaml, it will display an error box(es) at the top of the preview panel indicating where
in the file the error(s) are located.  The Visual Studion Code plugin currently does not
provide that functionality.



```
<!-- CODESCAN_FILE_END -->

---

### 4. `InsuranceApp/database/adhoc/3329056_InsertRX.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/adhoc/3329056_InsertRX.sql" type=".sql" size="11711" lines="78" chars="11711" startLine="4827" endLine="4908" -->
```sql
----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLALB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product State App Language tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLALB*
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      ***,
      00
      + CHAR(10) + CHAR(10) +
      e?
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing businessduties as delegated or contracted for by the Company related to my application. This informationmay be subject to further disclosure as required by law and may no longer be protected by the rules applicable to this authorization.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

-- -- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLANB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLANB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

```
<!-- CODESCAN_FILE_END -->

---

### 5. `InsuranceApp/database/adhoc/3376257_UpdateRX.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/adhoc/3376257_UpdateRX.sql" type=".sql" size="16939" lines="108" chars="16939" startLine="4914" endLine="5025" -->
```sql
DECLARE @NOW DATETIME = GETUTCDATE():

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Update the language for 'RX-AUTHORIZATION' for '2016 SITERM80'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION*
AND Product_Code = '2016 SITERM80*
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
    AND States_List - 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
        AND States_List =   *CA,CT,DC,DE,ND,SD';

 -- Default +*+--
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text ='## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2016 SITERM80*
        AND States_List = ***



-- Update the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'RX-AUTHORIZATION*
AND Product_Code = '2017 SITERM80 B2'
)
-- VT --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List - 'VT';

-- CA,CT,DC,DE,ND,SD --
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text = '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List -   'CA,CT,DC,DE,ND,SD';

 -- Default ***--
  UPDATE dbo.Product_State_App_Language_tb
    SET App Language Text ='## PreScription record authorization' + CHAR(10) + CHAR(10) + 'If
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'RX-AUTHORIZATION*
        AND Product_Code = '2017 SITERM80 B2'
        AND States_List = ***


----------------------------------------------------------
-- T&C-FRAUD-STATEMENT
----------------------------------------------------------

-- Update the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80*

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
AND Product_Code = '2016 SITERM80*
)

-- Default +**--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = '',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
        AND Product_Code = '2016 SITERM80'
        AND States_List = ***


-- Update the language for 'T&C-FRAUD-STATEMENT` for '2016 GA Whole Life'

IF EXISTS (
SELECT * FROM Product_State_App_Language_tb
WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT`
AND Product_Code = '2016 GA Whole Life'
)

-- Default **+--
  UPDATE dbo.Product_State_App_Language_tb
        SET App_Language_Text = '',
        Last_Updated_Date = @Now
        WHERE App_Usage_Code = 'T&C-FRAUD-STATEMENT*
        AND Product_Code = '2016 GA Whole Life'
        AND States_List = ***

```
<!-- CODESCAN_FILE_END -->

---

### 6. `InsuranceApp/database/adhoc/3506870_TAWL2_CA_AA_Rx.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/adhoc/3506870_TAWL2_CA_AA_Rx.sql" type=".sql" size="3655" lines="41" chars="3655" startLine="5031" endLine="5075" -->
```sql
-- California agent-assisted prescription authorization for TAWL 2.0,
-- Do not run until the target environment is available and the text has been approved.
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = °2024 MSIWLALB'
      AND States_List NOT IN ('CA', ***)
      AND ',' + REPLACE(UPPER(States_List), ' ', *") + ',' LIKE *%,CA,%*
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

DECLARE @Language NVARCHAR(MAX) =
    N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
    N'Dial the authorization line (665-8214) using conference feature to start the recording.' +NCHAR(10) + NCHAR(10) +
    N'Next we will gain your consent to review your records within the RX database. I appreciateyour patience while this is read ..' + NCHAR(10) + NCHAR(10) +
    N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
    s
    N'I agree this authorization is valid for 24 months or such time limit as permitted in the
    N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.';

IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
)
    UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = @Language,
        Last_Updated_Date = SYSUTCDATETIME().
        Updated_By = 'System'
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA';
}(([
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES ('AGENT-RX-AUTHORIZATION', '2024 MSIWLALB', 'CA', @Language, 'System'):
GO

```
<!-- CODESCAN_FILE_END -->

---

### 7. `InsuranceApp/database/adhoc/3618006_TAWL2_NonCA_AA_Rx.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/adhoc/3618006_TAWL2_NonCA_AA_Rx.sql" type=".sql" size="3535" lines="40" chars="3535" startLine="5081" endLine="5124" -->
```sql
-- Non-California agent-assisted prescription authorization for TAWL 2.O.
-- Deploy this record before the application change.
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App Usage COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = °2024 MSIWLALB'
      AND States_List NOT IN ('CA', '*')
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language.', 1;

DECLARE @Language NVARCHAR(MAX) =
    N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
    N'Dial the authorization line (665-8214) using conference feature to start the recording.' +NCHAR(10) + NCHAR(10) +
    N'Next we will gain your consent to review your records within the RX database. I appreciateyour patience while this is read ..' + NCHAR(10) + NCHAR(10) +
    N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
    2
    N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
    N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocation of this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.';

IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = ***
)
    UPDATE dbo.Product_State_App_Language_tb
    SET App_Language_Text = @Language,
        Last_Updated_Date = SYSUTCDATETIME().
        Updated_By = 'System'
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = ***;
}(([
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES ('AGENT-RX-AUTHORIZATION', '2024 MSIWLALB', ***, @Language, 'System');
GO

```
<!-- CODESCAN_FILE_END -->

---

### 8. `InsuranceApp/database/1000_create.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/1000_create.sql" type=".sql" size="2470" lines="33" chars="2470" startLine="5130" endLine="5166" -->
```sql
-- Create the system tables for the Insurance Applications Database
-- Create the system tables for the Insurance Applications Database
``
USE ficus_insurance_apps;
GO


-----------------------------------------------------------------------------------
-- Create table for storing Product & State specific application language, by usage/intent
``
apphatiaeisusedtomaintaindifferent appicationtext displayedtothe user withinan
-- based on what the use of the language is for, and the Product & State for the specific application.
stateiclessfnvarhidsaeanderituct codethere would beadefautrecordused for all
-- The default records simply contain *** for the States_List column.
-- If a few states use language/text different from the default, then a record for the language used by those states would be created and
-- the States_List column would contain a comma separated list of the uppercase state abbreviations to use that language for (e.g 'CA,CT,DC,DE,ND,SD,VT')
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Product_State_App_Language_tb' and xtype='U')
  CREATE TABLE dbo.Product_State_App_Language_tb (
    App_Usage_Code                      NVARCHAR(100)     NOT NULL, -- Usage of the application language ['RX-AUTHORIZATION']
    Product_Code                        NVARCHAR(100)     NOT NULL, -- Life Systems product codethe application language is for
    States_List                         NVARCHAR(200)     NOT NULL, -- List of comma separated State Abbreviations this language is for, or **' if default used for all states unless a specific override is provided
    App_Language_Text                   NVARCHAR(MAX)     NOT NULL, -- Application Language (this text may include markdown & html)

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Product_State_App_Language PRIMARY KEY NONCLUSTERED (App_Usage_Code, Product_Code, States_List) -- unique by usage, product, and state
  );

```
<!-- CODESCAN_FILE_END -->

---

### 9. `InsuranceApp/database/1000_create_db.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/1000_create_db.sql" type=".sql" size="226" lines="10" chars="226" startLine="5172" endLine="5185" -->
```sql
``
-- Create the Insurance Applications database
-- if it does not exist
``

IF NOT EXISTS (SELECT name FROM master.dbo.sysdatabases WHERE name = N'ficus_insurance_apps')
    CREATE DATABASE ficus_insurance_apps;
GO


```
<!-- CODESCAN_FILE_END -->

---

### 10. `InsuranceApp/database/1000_drop.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/1000_drop.sql" type=".sql" size="87" lines="4" chars="87" startLine="5191" endLine="5198" -->
```sql
USE ficus_insurance_apps;

DROP TABLE IF EXISTS  dbo.Product_State_App_Language_tb;

```
<!-- CODESCAN_FILE_END -->

---

### 11. `InsuranceApp/database/1000_drop_db.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/1000_drop_db.sql" type=".sql" size="151" lines="6" chars="151" startLine="5204" endLine="5213" -->
```sql
``
-- Drop the insurance apps database if it exists
-- use extreme caution running this script
``
DROP DATABASE IF EXISTS ficus_insurance_apps;
GO
```
<!-- CODESCAN_FILE_END -->

---

### 12. `InsuranceApp/database/1000_update.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/1000_update.sql" type=".sql" size="46861" lines="473" chars="46861" startLine="5219" endLine="5695" -->
```sql
USE ficus_insurance_apps;
GO

-- old tables no longer used
DROP TABLE IF EXISTS  dbo.Consumer_Reference_tb;
DROP TABLE IF EXISTS  dbo.Product_Reference_tb;
DROP TABLE IF EXISTS  dbo.LOS_Tenant_Schema_Reference_tb
DROP TABLE IF EXISTS  dbo.Marital_Property_States_tb;
DROP TABLE IF EXISTS  dbo.FICUS_Data_Lineage;
DROP TABLE IF EXISTS  dbo.FICUS_Data_Dictionary:
DROP VIEW IF EXISTS   dbo.Tenant_Reference_vw;
DROP TABLE IF EXISTS  dbo.Tenant_Reference_tb;


IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='Product_State_App_Language_tb' and xtype='U')
  CREATE TABLE dbo.Product_State_App_Language_tb (
    App_Usage_Code                      NVARCHAR(100)     NOT NULL, -- Usage of the application language ['RX-AUTHORIZATION']
    Product_Code                        NVARCHAR(100)     NOT NULL, -- Life Systems product codethe application language is for
    States_List                         NVARCHAR(200)     NOT NULL, -- List of comma separated State Abbreviations this language is for, or **' if default used for all states unless a specific override is provided
    App_Language_Text                   NVARCHAR(MAX)     NOT NULL, -- Application Language (this text may include markdown & html)

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Product_State_App_Language_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Product_State_App_Language PRIMARY KEY NONCLUSTERED (App_Usage_Code, Product_Code, States_List) -- unique by usage, product, and state
  );
GO

-- California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', **)
      AND ',' + REPLACE(UPPER(States_List), · ', '") + ',' LIKE *%,CA,%*
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        'CA',
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition.substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDS or ARC.prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to MEMBERS Life InsuranceCompany or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however, state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocationof this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        'System'
    );
GO

-- Non-California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', **)
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = ***
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        ***,
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition, substance or alcohol use, STD''s, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to MEMBERS Life Insurance
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocationof this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        'System'
    );
GO

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2016 SITERM80'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = °2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      ***,
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to the Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      'CA,CT,DC,DE,ND,SD',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      'VT',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    );
GO

-- Add the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2017 SITERM80 B2`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
     VALUES (
      'RX-AUTHORIZATION'.
      '2017 SITERM80 B2'.
      ***,
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2017 SITERM80 B2'.
      'CA,CT,DC,DE,ND,SD',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2017 SITERM80 B2'.
      'VT',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    );
GO

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLALB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLALB*
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2021 SIWLALB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

-- -- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLANB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLANB*
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'Y'、
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

----------------------------------------------------------
-- T&C-FRAUD-STATEMENT Language
----------------------------------------------------------

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80' (SIT)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = °2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      'DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2017 SITERM80 B2' (SITB2)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2017 SITERM80 B2`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      *2017 SITERM80 B2'.
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 GA Whole Life' (GAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2016 GA Whole Life'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2020 MSIWLALB' (TAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2020 MSIWLALB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2024 MSIWLALB' (TAWL 2.0)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2024 MSIWLALB'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLALB' (SIWL) (At Last birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLALB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLANB' (SIWL) (At Next Birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLANB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO
```
<!-- CODESCAN_FILE_END -->

---
    13. `InsuranceApp/database/2000_seed_data.sql`
### 13. `InsuranceApp/database/2000_seed_data.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/2000_seed_data.sql" type=".sql" size="45064" lines="447" chars="45064" startLine="5701" endLine="6151" -->
```sql
USE ficus_insurance_apps;
GO

-- California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', **)
      AND ',' + REPLACE(UPPER(States_List), · ', '") + ',' LIKE '%,CA,%*
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language for California.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = 'CA'
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        'CA',
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition, substance or alcohol use, STD''s (not including HIV), diagnosis or treatment of AIDS or ARC.prescription drug records, financial status, employment status, or other relevant information
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocationof this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        'System'
    );
GO

-- Non-California agent-assisted prescription authorization for TAWL 2.0
IF EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List NOT IN ('CA', ***)
)
    THROW 50001, 'Conflicting TAWL 2.0 agent RX authorization language.', 1;

IF NOT EXISTS (
    SELECT 1 FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'AGENT-RX-AUTHORIZATION'
      AND Product_Code = '2024 MSIWLALB'
      AND States_List = +**
)
    INSERT INTO dbo.Product_State_App_Language_tb
        (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By)
    VALUES (
        'AGENT-RX-AUTHORIZATION',
        '2024 MSIWLALB',
        ***,
        N'## Prescription record authorization' + NCHAR(10) + NCHAR(10) +
        N'Dial the authorization line (665-8214) using conference feature to start the recording.' + NCHAR(10) + NCHAR(10) +
        N'Next we will gain your consent to review your records within the RX database. I appreciate your patience while this is read ..' + NCHAR(10) + NCHAR(10) +
        N'### Prescription drug record authorization' + NCHAR(10) + NCHAR(10) +
        N'I authorize any health care providers, pharmacy benefit manager/ pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer with information about my physical or mental health condition, substance or alcohol use, STD''s, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to MEMBERS Life InsuranceCompany or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health information shared for these purposes is not subject to federal health information privacy laws; however, state privacy laws do apply.' + NCHAR(10) + NCHAR(10) +
        N'I agree this authorization is valid for 24 months or such time limit as permitted in the state where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon Authorized Request. For purposes of collectinginformation in connection with a claim for benefits, this Authorization is valid for the duration of the claim.' + NCHAR(10) + NCHAR(10) +
        N'I understand that: (1) I can revoke this authorization at any time by Authorized Request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization, and (3) failure to sign, or revocationof this authorization may impair the Company's ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
        'System'
    );
GO

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2016 SITERM80'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = °2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      ***,
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions or need any assistance, please contact us.' + CHAR(10) + CHAR(10) + 'By clicking "Continue" below, you acknowledge that you can access, read, and print the following terms and conditions.' + CHAR(10) + CHAR(10) + 'Prescription Drug Record Authorization I authorize any health care providers, pharmacy benefit manager/pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to the Company or its reinsurers to determine eligibility for insurance or benefits. Such information will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and insurance-related functions, as permitted or required by law, or as I further authorize. Health
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      'CA,CT,DC,DE,ND,SD',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2016 SITERM80',
      'VT',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    );
GO

-- Add the language for 'RX-AUTHORIZATION' for '2017 SITERM80 B2'
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'RX-AUTHORIZATION'
    AND [Product_Code] = '2017 SITERM80 B2`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES (
      'RX-AUTHORIZATION'.
      '2017 SITERM80 B2'.
      ***,
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2017 SITERM80 B2'.
      'CA,CT,DC,DE,ND,SD',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    ),(
      'RX-AUTHORIZATION'.
      *2017 SITERM80 B2'.
      "vt',
      '## Prescription record authorization' + CHAR(10) + CHAR(10) + 'If you have any questions
      'System'
    );
GO

----------------------------------------------------------
-- RX-AUTHORIZATION Language
----------------------------------------------------------

-- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLALB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLALB*
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLALB',
      "NY",
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing business
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

-- -- Add the language for 'RX-AUTHORIZATION' for '2021 SIWLANB'

IF NOT EXISTS (
    SELECT *
    FROM dbo.Product_State_App_Language_tb
    WHERE App_Usage_COde = 'RX-AUTHORIZATION*
    AND Product_Code = '2021 SIWLANB*
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
   VALUES(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      ***,
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of Human Immunodeficiency Virus (HIV), prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits.Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for these purposes is not subject to federal health information privacy laws; however state privacy laws do apply.*
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'CA,DC,DE,ND,SD',
      N'I authorize any health care providers, pharmacy benefit manager or other pharmaceutical firm, insurance companies, consumer reporting agency, the Department of Motor Vehicles, financial institution, or employer having information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of AIDS or ARC, prescription drug records, financial status, employment status, or other relevant information about me, to give all information (except psychiatric treatment notes) to CMFG Life Insurance Company or its reinsurers to determine eligibility for insurance or benefits. Information obtained will be released only to reinsurers, persons performing business duties as delegated or contracted for by the Company related to my application and subsequent insurance-related functions, as permitted or required by law, or as I further authorize. The health information shared for thesepurposes is not subject to federal health information privacy laws; however state privacy laws do apply.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months or such time limit as permitted in thestate where the policy is delivered, a copy is as valid as the original, and I or my authorized representative can receive a copy upon request. For purposes of collecting information in connection with a claim for benefits, this Authorization is valid for the duration of the claim.I understand that: (1) I can revoke this authorization at any time by written request to the Company: (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company''s ability to evaluate claims or process applications and may be a basis for denying this application or a claim for benefits.',
      'System'
    ),(
      'RX-AUTHORIZATION'.
      '2021 SIWLANB',
      'Y'、
      N'I authorize any health care provider or pharmacy benefit manager or pharmaceutical firm with information about my physical or mental health condition, substance or alcohol use, STDs, diagnosis or treatment of HIV or AIDS, or my prescription drug records to give all information (except psychotherapy treatment notes) to CMFG Life Insurance Company to determine eligibility for insurance or benefits. Such information will be released only to persons performing businessduties as delegated or contracted for by the Company related to my application. This informationmay be subject to further disclosure as required by law and may no longer be protected by the rules applicable to this authorization.'
      + CHAR(10) + CHAR(10) +
      N'I agree this authorization is valid for 24 months, a copy is as valid as the original.and I or my authorized representative can receive a copy upon request. I understand that: (1) I can revoke this authorization at any time by written request to the Company; (2) revocation of this authorization will not affect any prior action taken by the Company in reliance upon this authorization; and (3) failure to sign, or revocation of this authorization may impair the Company Company''s ability to process applications and may be a basis for denying this application.'.
      'System'
    );
GO

----------------------------------------------------------
-- T&C-FRAUD-STATEMENT Language
----------------------------------------------------------

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 SITERM80' (SIT)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2016 SITERM80`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 SITERM80',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2017 SITERM80 B2' (SITB2)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2017 SITERM80 B2'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      *2017 SITERM80 B2'.
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2017 SITERM80 B2'.
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      *2017 SITERM80 B2'.
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2016 GA Whole Life' (GAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2016 GA Whole Life'
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      ***,
      ` ` ,
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `()`,
      'For your protection California law requires the following to appear on this form. Any
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      'DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2016 GA Whole Life',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2020 MSIWLALB' (TAWL)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2020 MSIWLALB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2020 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2024 MSIWLALB' (TAWL 2.0)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2024 MSIWLALB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2024 MSIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLALB' (SIWL) (At Last birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLALB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      'DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLALB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

-- Add the language for 'T&C-FRAUD-STATEMENT' for '2021 SIWLANB' (SIWL) (At Next Birthday)
IF NOT EXISTS (
    SELECT * FROM dbo.Product_State_App_Language_tb
    WHERE [App_Usage_Code] = 'T&C-FRAUD-STATEMENT`
    AND [Product_Code] = '2021 SIWLANB`
    )
  INSERT INTO dbo.Product_State_App_Language_tb
    (App_Usage_Code, Product_Code, States_List, App_Language_Text, Created_By )
    VALUES (
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      ***,
      'Any person who knowingly presents a false statement in an application for insurance may be guilty of a criminal offense and subject to penalties under state law.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `()`,
      'For your protection California law requires the following to appear on this form. Any person who knowingly presents false or fraudulent information to obtain or amend insurance coverage or to make a claim for the payment of a loss is guilty of a crime and may be subject to fines and confinement in state prison.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      "DC',
      "WARNING: It is a crime to provide false or misleading information to an insurer for the purpose of defrauding the insurer or any other person. Penalties include imprisonment and/or fines. In addition, an insurer may deny insurance benefits, if false information materially related to a claim was provided by the applicant.',
      'System'
    ),(
      'T&C-FRAUD-STATEMENT',
      '2021 SIWLANB',
      `}(`,
      'Any person who knowingly and with intent to injure, defraud, or deceive any insurer files a statement of claim or an application containing any false, incomplete, or misleading information is guilty of a felony of the third degree.'.
      'System'
    );
GO

```
<!-- CODESCAN_FILE_END -->

---

### 14. `InsuranceApp/database/5000_create.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/5000_create.sql" type=".sql" size="19696" lines="293" chars="19696" startLine="6157" endLine="6453" -->
```sql
USE ficus_insurance_apps;


IF NOT EXISTS (
    ([([()  schema_name
    FROM    information_schema.schemata
    WHERE   schema_name = 'SCHEMAREPLACEMENTTOKEN' )

BEGIN
    EXEC sp_executesq1 N'CREATE SCHEMA SCHEMAREPLACEMENTTOKEN'
END


-----------------------------------------------------------------------------------
-- Create Product Reference table
``
-- This table is maintained by monitoring CoreProduct Entity State events and used to
-- manage foreign key references to a Core Product from within the  database.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Product_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (
    Product_ID                          UNIQUEIDENTIFIER  NOT NULL,
    Tenant_ID                           UNIQUEIDENTIFIER  NOT NULL,
    Product_Record_State                NVARCHAR(20)      NOT NULL.
    Product_Template_ID                 UNIQUEIDENTIFIER  NOT NULL,  -- Core Product Template this Product was created from

    Product_Name                        NVARCHAR(50)      NULL.  -- Human readable name describing product template
    Product_Description                 NVARCHAR(2000)    NULL.
    Product_Category                    NVARCHAR(50)      NULL.  -- 'Lending'
    Product_Type                        NVARCHAR(50)      NULL.  -- 'Auto'
    Product_SubType                     NVARCHAR(50)      NULL.  -- can be set to value to limitusage, for example only for 'New', 'Used', or 'Refinance' products
    Product_Version                     SMALLINT          NULL CONSTRAINT DF_Core_Product_Version DEFAULT 1,
    Product_Version_Description         NVARCHAR(2000)    NULL.
    Product_App_Idle_Duration           INT,                     -- defaults to NULL
    Product_App_Expiry_Duration         INT,                     -- defaults to NULL
    Previous_Version_Product_ID         UNIQUEIDENTIFIER,

    CONSTRAINT PK_Product_Reference_tb PRIMARY KEY NONCLUSTERED (Product_ID)
  );

-----------------------------------------------------------------------------------
-- Create Insurance Form Reference table
``
-- This table is maintained by monitoring InsuranceForm Entity State events and used to
-- manage foreign key references to a Insurance Form from within the database.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Form_Reference_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (
    Insurance_Form_ID                        UNIQUEIDENTIFIER  NOT NULL.
    Tenant_ID                           UNIQUEIDENTIFIER  NOT NULL,
    Insurance_Form_Record_State              NVARCHAR(20)      NOT NULL.

    Form_Name                           NVARCHAR(100).      -- Human readable name describing insurance form
    Form_Description                    NVARCHAR(2000),
    Form_Template_Type                  NVARCHAR(50)        NULL、
    Form_Version                        SMALLINT,
    Form_Version_Description            NVARCHAR(2000),
    Form_Core_Product_ID                UNIQUEIDENTIFIER,  -- Core Product this Insurance Form is for

    CONSTRAINT PK_Insurance_Form_Reference_tb PRIMARY KEY NONCLUSTERED (Insurance_Form_ID)
  );


-----------------------------------------------------------------------------------
-- Create Insurance Applications table
``
-- This table is used to maintain Insurance Application information for consumers.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (
    Insurance_App_ID                    UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_ID DEFAULT NEWID().

    Consumer_ID                         NVARCHAR(100)     NULL, -- optional, FICUS platform ID for the consumer
    Consumer_Member_Number              NVARCHAR(100)     NULL, -- optional, the consumers Tenant CU member number

    Core_Product_ID                     UNIQUEIDENTIFIER  NOT NULL.
    Insurance_Form_ID                   UNIQUEIDENTIFIER  NOT NULL,

    Product_Code                        NVARCHAR(100)     NULL, -- optional, product code of thecoverage applied for
    CoBrand_Contract_Number             NVARCHAR(50)      NULL, -- optional, contract number of the partner initiating the application. If it is from the digital store front, it will be the credit union.
    CoBrand_Display_Name                NVARCHAR(50)      NULL, -- optional, Short/Display name of the partner initiating the application. If it is from the digital store front, it will be thecredit union.
    CU_Contract_Number                  NVARCHAR(50)      NULL, -- optional, contract number of the Credit Union initiating the application
    App_Source                            NVARCHAR(50)      NULL, -- optional
    App_Session_Token                   NVARCHAR(50)      NULL, -- optional, created when App resumed, or app session started.  Used to limit App Reads, and Updates to requests with correct X-FICUS-SESSION-ID.
    Encrypted_IP_Address                NVARCHAR(100)     NULL, -- optional, encrypted ip address of applicant or agent

    Insurance_App_RecordState           NVARCHAR(30)      NOT NULL CONSTRAINT DF_Insurance_App_State DEFAULT 'In Progress', -- 'Started', 'In Progress', 'Submitted', 'Success', 'Pending','Declined','Halted','Abandoned'
      Result_Code                         SMALLINT          NULL, -- optional, Result Code number of application, used for exception flow paths

    External_System                     NVARCHAR(50)      NULL.
    External_Application_ID             NVARCHAR(50)      NULL.
    External_App_Status                 NVARCHAR(50)      NULL.
    External_App_SubStatus              NVARCHAR(50)      NULL.
    External_Billing_Status             NVARCHAR(50)      NULL.
    External_Insured_Status             NVARCHAR(50)      NULL.
    External_Underwriting_Status        NVARCHAR(50)      NULL.

    Insurance_App_Version               SMALLINT          NOT NULL CONSTRAINT DF_Insurance_App_Version DEFAULT 1,
    Insurance_App_Data_Values           NVARCHAR(MAX)     NOT NULL,
    Quote_JSON                          NVARCHAR(MAX)     NULL, -- optional, coverage quotes originally displayed to the consumer
    Health_Questions_JSON               NVARCHAR(MAX)     NULL, -- optional, health questions displayed to the consumer
    Core_Product_Specification_JSON     NVARCHAR(MAX)     NULL, -- contains JSON formatted string specifying product configuration
    Encrypted_Health_Fields_JSON        NVARCHAR(MAX)     NULL, -- optional, encrypted health question fields

    Indicator_Complete                  BIT               NOT NULL CONSTRAINT DF_Insurance_App_Completed DEFAULT 0,
    Progress_JSON                       NVARCHAR(MAX)     NOT NULL,
    Sections_Count                      TINYINT           NOT NULL.
    Sections_Complete                   TINYINT           NOT NULL,
    Sections_Required                   TINYINT           NOT NULL,
    Segments_Count                      TINYINT           NOT NULL,
    Segments_Complete                   TINYINT           NOT NULL,
    Segments_Required                   TINYINT           NOT NULL,

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Create_Date DEFAULT SYSUTCDATETIME().
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    Submit_Count                        INT               NOT NULL CONSTRAINT DF_Insurance_App_Submit_Count DEFAULT 0,
    Submitted_Date                      DATETIME2(3),     -- defaults to NULL

    Insurance_App_First_Name            NVARCHAR(50),     -- Extracted from Insurance_App_Data_Values when it gets inserted or updated
    Insurance_App_Last_Name             NVARCHAR(50),     -- Extracted from Insurance_App_Data_Values when it gets inserted or updated
    Insurance_App_Hash_Last_Four_SSN    NVARCHAR(200).
    Insurance_App_Encrypted_Last_Four_SSN  NVARCHAR(200),
    Insurance_App_Encrypted_SSN               NVARCHAR(200),

    Traversal_Sequence                          NVARCHAR(MAX),
    Progress_Rule_Results                       NVARCHAR(MAX),
    Primary_Group_Value                 NVARCHAR(50),
    Secondary_Group_Value               NVARCHAR(50),

    Redirect_ID                         NVARCHAR(200)     NULL, -- optional, a UUID string used to identify the application when attempting to resume a previously started application, if application was started by a 'client' system
    Redirect_Partner_ID                 NVARCHAR(200)     NULL, -- ID to identify the 'client' system that started the application for the consumer user
    Redirect_Use_Cnt                    INT               NOT NULL CONSTRAINT DF_Insurance_App_client_Resume_Count DEFAULT O, -- number of times the Redirect ID has been usedto access this application
    Redirect_Use_Limit                  INT               NOT NULL CONSTRAINT DF_Insurance_App_client_Resume_Limit DEFAULT 1, -- maximum number of times the Redirect ID can be used to resume an application
    Last_Activity_Date                  DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Last_Activity_Date DEFAULT SYSUTCDATETIME(), -- Timestamp application was last updated by user
    CoBrand_Tracking_ID                 NVARCHAR(500)     NULL, -- optional, ID used by the 'client' system to track the application
    CoBrand_Info_JSON                   NVARCHAR(MAX)     NULL, -- optional, URLs, Phone Numbers, Logos, to display for partner

    CONSTRAINT PK_Insurance_App PRIMARY KEY NONCLUSTERED (Insurance_App_ID).
    CONSTRAINT FK_Insurance_App_Core_Product FOREIGN KEY (Core_Product_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Product_Reference_tb] (Product_ID) ON DELETE NO ACTION,
    CONSTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ON DELETE NO ACTION
  );



-----------------------------------------------------------------------------------
-- Create Insurance Application Segments table
``
-- This table is used to maintain the individual 'segments' of a Insurance Application
-- as the information is gathered.
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_tb] (
    Segment_ID                          UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Segment_ID DEFAULT NEWID(),
    Insurance_App_ID                         UNIQUEIDENTIFIER  NOT NULL.
    Section_Number                      TINYINT           NOT NULL.
    Segment_Number                      TINYINT           NOT NULL,
    Segment_Code                        NVARCHAR(100)     NOT NULL,
    Progress_Item_Code                  NVARCHAR(100).

    Indicator_Hidden                    BIT               NOT NULL CONSTRAINT DF_Segment_Hidden DEFAULT O,     -- set if segment should NOT be displayed to the consumer user
    Indicator_Required                  BIT               NOT NULL CONSTRAINT DF_Segment_Required DEFAULT O,   -- set if segment is required to be complete for application tobe complete
    Indicator_Completed                 BIT               NOT NULL CONSTRAINT DF_Segment_Completed DEFAULT 0,  -- set if all required data fields in segment have values
    Indicator_Visited                   BIT               CONSTRAINT DF_Segment_Visited DEFAULT 、              -- set after segment has been displayed to the user

    Indicator_Prefilled                 BIT               NOT NULL CONSTRAINT DF_Segment_Prefilled DEFAULT 0,
    Prefill_Sources                     NVARCHAR(1000),

    Segment_JSON                        NVARCHAR(MAX)     NOT NULL.
    Confirmation_Exposition_JSON        NVARCHAR(MAX).

    Segment_Hash                        NVARCHAR(100).

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment PRIMARY KEY NONCLUSTERED (Segment_ID),

    CONSTRAINT UQ_Insurance_Section_Segment UNIQUE (Insurance_App_ID, Section_Number, Segment_Number),
    CONSTRAINT UQ_Insurance_Segment_Code UNIQUE (Insurance_App_ID, Segment_Code).

    CONSTRAINT FK_Segment_Insurance_App_ID FOREIGN KEY (Insurance_App_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_tb] (Insurance_App_ID) ON
  );


-----------------------------------------------------------------------------------
-- Create Insurance Applications Template table
``
-- This table is used to maintain Insurance Application Template information for insurance form.
-----------------------------------------------------------------------------------
IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (
    Insurance_App_Template_ID                UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Template_ID DEFAULT NEWID().

    Insurance_Form_ID                        UNIQUEIDENTIFIER  NOT NULL.
    Insurance_Form_Metadata__JSON            NVARCHAR(MAX),    -- defaults to NULL, contains JsoN formatted string specifying any optional additional metadata about the insurance form
    Insurance_Form_Business_Rules__JSoN      NVARCHAR(MAX),    -- defaults to NULL, contains JsoN formatted string specifying business rules for customizing insurance forms created using this template
    Insurance_Form_Specification_JSON        NVARCHAR(MAX)     NOT NULL.  -- contains JSON formatted string specifying insurance Form

    Insurance_App_Data_Values                NVARCHAR(MAX)     NOT NULL.

    Progress_JSON                       NVARCHAR(MAX)     NOT NULL,
    Sections_Count                      TINYINT           NOT NULL,
    Sections_Required                   TINYINT           NOT NULL,
    Segments_Count                      TINYINT           NOT NULL,
    Segments_Required                   TINYINT           NOT NULL,

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Template_Create_Date DEFAULT SYSUTCDATETIME(),
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Insurance_App_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_App_Template PRIMARY KEY NONCLUSTERED (Insurance_App_Template_ID),
    CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb] (Insurance_Form_ID) ON DELETE NO ACTION,
  );


-----------------------------------------------------------------------------------
-- Create Insurance Application Segments Template table
``
-- This table is used to maintain the individual 'segments' of a Insurance Application Template
-- and acts like a source for Insurance Application Segments  table
-----------------------------------------------------------------------------------

IF NOT EXISTS (SELECT 1
                FROM sys.tables t
                JOIN sys.schemas s ON t.schema_id = s.schema_id
               WHERE s.[name] = N'SCHEMAREPLACEMENTTOKEN'
                 AND t.name = N'Insurance_Application_Segment_Template_tb'
                 AND t.type = 'U')
  CREATE TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Segment_Template_tb] (
    Segment_ID                          UNIQUEIDENTIFIER  NOT NULL CONSTRAINT DF_Insurance_App_Segment_Template_ID DEFAULT NEWID(),
    Insurance_App_Template_ID           UNIQUEIDENTIFIER  NOT NULL,
    Section_Number                      TINYINT           NOT NULL.
    Segment_Number                      TINYINT           NOT NULL,
    Segment_Code                        NVARCHAR(100)     NOT NULL,
    Progress_Item_Code                  NVARCHAR(100).

    Indicator_Hidden                    BIT               NOT NULL CONSTRAINT DF_Segment_Template_Hidden DEFAULT 0,
    Indicator_Required                  BIT               NOT NULL CONSTRAINT DF_Segment_Template_Required DEFAULT O,
    Indicator_Completed                 BIT               NOT NULL CONSTRAINT DF_Segment_Template_Completed DEFAULT 0,

    Segment_JSON                        NVARCHAR(MAX)     NOT NULL,
    Confirmation_Exposition_JSON        NVARCHAR(MAX).

    Create_Date                         DATETIME2(3)      NOT NULL CONSTRAINT
    Last_Updated_Date                   DATETIME2(3)      NOT NULL CONSTRAINT DF_Segment_Template_Last_Updated_Date DEFAULT SYSUTCDATETIME(),
    Created_By                          NVARCHAR(50),     -- defaults to NULL
    Updated_By                          NVARCHAR(50),     -- defaults to NULL

    CONSTRAINT PK_Insurance_Application_Segment_Template PRIMARY KEY NONCLUSTERED (Segment_ID),

    CONSTRAINT UQ_Template_Insurance_Section_Segment UNIQUE (Insurance_App_Template_ID, Section_Number, Segment_Number),
    CONSTRAINT UQ_Template_Insurance_Segment_Code UNIQUE (Insurance_App_Template_ID, Segment_Code).

    CONSTRAINT FK_Segment_Template_Insurance_App_Template_ID FOREIGN KEY (Insurance_App_Template_ID)
      REFERENCES [SCHEMAREPLACEMENTTOKEN].[Insurance_Application_Template_tb] (Insurance_App_Template_ID) ON DELETE CASCADE  -- delete segments if insurance application is deleted
  );

```
<!-- CODESCAN_FILE_END -->

---

### 15. `InsuranceApp/database/5000_update.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/5000_update.sql" type=".sql" size="1918" lines="50" chars="1918" startLine="6459" endLine="6512" -->
```sql
USE ficus_insurance_apps;

IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb')
    AND [NAME] = 'Encrypted_IP_Address'】
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN] [Insurance_Application_tb]
        ADD Encrypted_IP_Address NVARCHAR(100) NULL
END


IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb')
    AND [NAME] = 'Result_Code'】
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN] [Insurance_Application_tb]
        ADD Result_Code SMALLINT NULL
END


IF NOT EXISTS (SELECT
    * FROM sys.columns
    WHERE object_id = OBJECT_ID(N'SCHEMAREPLACEMENTTOKEN.Insurance_Form_Reference_tb')
    AND [NAME] = 'Form_Template_Type'】
BEGIN
    ALTER TABLE [SCHEMAREPLACEMENTTOKEN].[Insurance_Form_Reference_tb]
        ADD Form_Template_Type NVARCHAR(50) NULL
END

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Contract_Number') ISNOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKENI.Insurance_Application_tb.Partner_Contract_Number',
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Display_Name') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb.Partner_Display_Name', 'CoBrand_Display_Name','COLUMN';
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Tracking_ID') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb.Partner_Tracking_ID', 'CoBrand_Tracking_ID','COLUMN';
END;

IF COL_LENGTH('[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb', 'Partner_Info_JSON') IS NOT NULL
BEGIN;
  EXEC sp_rename '[SCHEMAREPLACEMENTTOKEN].Insurance_Application_tb.Partner_Info_JSON', 'CoBrand_Info_JSON','COLUMN';
END;
```
<!-- CODESCAN_FILE_END -->

---

### 16. `InsuranceApp/database/800O_Commands-to-Clear-Database.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/800O_Commands-to-Clear-Database.sql" type=".sql" size="1486" lines="36" chars="1486" startLine="6518" endLine="6557" -->
```sql
USE ficus_insurance_apps;

BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    DROP CONSTRAINT FK_Insurance_App_Template_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_Template_tb
    ADD CONSTRAINT FK_Insurance_App_Template_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
        REFERENCES [SCHEMAREPLACEMENTTOKENJ.Insurance_Form_Reference_tb (Insurance_Form_ID) ON
    TE CASCADE
COMMIT


BEGIN TRAN

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    DROP CONSTRAINT FK_Insurance_App_InsuranceForm;

    ALTER TABLE SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb
    ADD CONSTRAINT FK_Insurance_App_InsuranceForm FOREIGN KEY (Insurance_Form_ID)
        REFERENCES [SCHEMAREPLACEMENTTOKENJ.Insurance_Form_Reference_tb (Insurance_Form_ID) ON DELETE CASCADE

COMMIT




-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Application_tb;      -- delete all Insurance Applications and associated records (Segments, Integration Events)

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Insurance_Form_Reference_tb;    -- delete all Insurance Form references and associated Insurance Application Template records for the form

-- DELETE FROM dbo.LOS_Tenant_Schema_Reference_tb;              -- delete all mapping from external LOS insurance application IDs to tenant schemas

-- DELETE FROM SCHEMAREPLACEMENTTOKEN.Product_Reference_tb;     -- delete all Product references

```
<!-- CODESCAN_FILE_END -->

---

### 17. `InsuranceApp/database/900O_test_data.sql`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/900O_test_data.sql" type=".sql" size="27" lines="2" chars="27" startLine="6563" endLine="6568" -->
```sql
USE ficus_insurance_apps;

```
<!-- CODESCAN_FILE_END -->

---

### 18. `InsuranceApp/database/README.txt`

<!-- CODESCAN_FILE_START path="InsuranceApp/database/README.txt" type=".txt" size="107" lines="4" chars="107" startLine="6574" endLine="6581" -->
```txt
This folder contains the SQLServer scripts for creating the Product database, loading seed data, etc.



```
<!-- CODESCAN_FILE_END -->

---

### 19. `InsuranceApp/pipelines/kubernetes/kube-configmap.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/kubernetes/kube-configmap.yml" type=".yml" size="2851" lines="64" chars="2851" startLine="6587" endLine="6654" -->
    ="2851" lines="64" chars="2851" startLine="6587" endLine="6654" -->
    >>]
kind: ConfigMap
metadata:
  name: insurance-app-config
  namespace: default
  labels:
    app: insurance-app
    environment: "$(AZENV_LOWERCASE)"
data:
  SERVICE_NAME: "insurance-app"
  SERVICE_VERSION: "$(BUILD_BUILDNUMBER)"
  PORT: "5000"
  LOG_LEVEL: "info"
  BASE_PATH: "$(ApiServicesUrl)"
  API_HOST: "$(ApimBaseUrl)"
  DB_SERVER: "$(DbServerShortName)"
  DB_NAME: "$(DbNameInsuranceApp)"
  DB_POOL_MIN:"5"
  DB_P00L_MAX: "10"
  DB_LOG: "false"
  DLX_PRODUCT_MGMT_API_HOST: "http://product-mgmt-service"
  DLX_PRODUCT_MGMT_API_BASE_PATH: "$(ApiServicesProductMgmtV1Ur1)"
  DLX_ENCRYPTION_API_HOST: "http://tokenization-service"
  DLX_ENCRYPTION_API_BASE_PATH: "$(ApiServicesTokenizationV1Url)"
  DLX_TENANT_API_HOST: "http://tenantmgmt-service"
  DLX_TENANT_API_BASE_PATH: "$(ApiServicesTenantV1Ur1)"
  EH_ENTITY_STATE_ENDPOINT: "$(EventHubEndpoint)"
  EH_ENTITY_STATE_NAME: "$(EventHubNameEntityState)"
  KEY_VAULT_NAME: "$(KeyVaultName)"
  APPINSIGHTS_INSTRUMENTATIONKEY: "$(AppInsightsInstrumentationKeyAks)"
  IPA_API_HOST: "http://insurance-provider-adapter-service"
  IPA_API_BASE_PATH: "$(ApiServicesInsuranceProviderAdapterUrl)"
  AGENT_LIC_URL: "$(LicensingServiceValidateUrl)"
  AGENT_TOKEN_API_HOST: "$(EntApimHost)"
  AGENT_TOKEN_API_BASE_PATH: "$(EntApimOidcTokenBasePath)"
  AGENT_TOKEN_SERVICE_ACCOUNT: "$(EntApimFicusServiceAccount)"
  SERVICE_BUS_NAMESPACE: "$(ServiceBusNamespace)"
  DLX_LOAN_MGMT_API_HOST: "http://loan-management-service"
  DLX_LOAN_MGMT_API_BASE_PATH: "$(ApiServicesLoanMgmtV1Ur1)"
  DLX_USPS_API_HOST: "http://usps-service"
  DLX_USPS_API_BASE_PATH: "$(ApiServicesUspsV1Ur1)"
  FICUS_PAYMENTS_API_HOST: "$(ApimBaseUr1)"
  FICUS_PAYMENTS_API_BASE_PATH: "$(ApiServicesPaymentsV1Ur1)"
  ENTITY_STATE_TOPIC_NAME: "$(ServiceBusTopicEntityState)"
  ENTITY_STATE_SUBSCRIPTION_NAME: "entitystate-insuranceapp"
  EXCLUDE_AGENT_ROUTES_FROM_AUTHORIZATION: "$(ExcludeAgentRoutesFromAuthorization)"
  START_APP_ENV: "$(StartAppEnv)"
  FORCE_VSIG_ON_AGENT_RESUME: "$(ForceVsigOnAgentResume)"
  ENABLE_MOCK_AGENT_LICENSE_BYPASS: "$(EnableMockAgentLicenseBypass)"
  CREDIT_CARD_PAYMENT_ENABLED: "$(CreditCardPaymentEnabled)"
  TOKEN_MANAGEMENT_SERVICE_URL: "$(TokenManagementServiceUr1)"
  TOKEN_MANAGEMENT_ISSUER: "$(ISSUER)"
  REDIRECT_URL_BASE: "$(FICUSeAppRedirectUr1Base)"
  REDIRECT_URL_MAX_USES: "2"
  REDIRECT_URL_EXP_SECS: "60"
  INACTIVITY_TIMEOUT_SECS: "600"
  RECAPTCHA_PROJECT_NAME: "$(RecaptchaProjectName)"
  RECAPTCHA_SITE_KEY: "$(RecaptchaSiteKey)"
  RECAPTCHA_BYPASS: "$(RecaptchaBypass)"
  USE_CREDIT_UNION_AS_COBRAND_UI_LIST: "$(UseCreditUnionAsCobrandForPartnerList)"
  APP_EXPIRE_TIME_MINUTES:"60"
  USE_AZURE_CREDENTIAL_TYPE: "workload-identity"
  AZURE_CLIENT_ID: "$(MI_CLIENT_ID)"
  AZURE_TENANT_ID: "$(MI_TENANT_ID)"
```
<!-- CODESCAN_FILE_END -->

---

### 20. `InsuranceApp/pipelines/kubernetes/kube-deployment.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/kubernetes/kube-deployment.yml" type=".yml" size="1563" lines="51" chars="1563" startLine="6660" endLine="6714" -->
```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
    name: insurance-app
    namespace: default
spec:
  replicas: $(InsuranceAppReplicas)
  selector:
    matchLabels:
      app: insurance-app
  template:
    metadata:
      labels:
        app: insurance-app
        role: api
        azure.workload.identity/use: 'true'
    spec:
      serviceAccountName: $(AksServiceAccountName)
      containers:
        - name: insurance-app
          image: "$(ContainerRegistryUrl)/insuranceapp:$(BUILD_BUILDNUMBER)"
          resources:
            requests:
              memory: $(InsuranceAppMemoryRequest)
            limits:
              memory: $(InsuranceAppMemoryLimit)
          ports:
            - containerPort: 5000
          livenessProbe:
            httpGet:
              path: $(ApiServicesUrl)/v1/live
              port: 5000
            initialDelaySeconds: $(LivenessProbeInitialDelaySeconds)
            periodSeconds: $(LivenessProbePeriodSeconds)
          readinessProbe:
            httpGet:
              path: $(ApiServicesUrl)/v1/health
              port: 5000
            initialDelaySeconds: $(ReadinessProbeInitialDelaySeconds)
            periodSeconds: $(ReadinessProbePeriodSeconds)
            timeoutSeconds: $(ReadinessProbeTimeoutSeconds)
          envFrom:
            - configMapRef:
                name: insurance-app-config
          >>>;
            - name: APIM_SUBSCRIPTION_KEY
              valueFrom:
                secretkeyRef:
                  name: insurance-app-secrets
                  key: APIM_SUBSCRIPTION_KEY

```
<!-- CODESCAN_FILE_END -->

---

### 21. `InsuranceApp/pipelines/kubernetes/kube-hpa.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/kubernetes/kube-hpa.yml" type=".yml" size="448" lines="20" chars="448" startLine="6720" endLine="6743" -->
```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: insurance-app-hpa
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: insurance-app
  minReplicas: $(InsuranceAppMinReplicaHPA)
  maxReplicas: $(InsuranceAppMaxReplicaHPA)
  metrics:
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80

```
<!-- CODESCAN_FILE_END -->

---

### 22. `InsuranceApp/pipelines/kubernetes/kube-ingress.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/kubernetes/kube-ingress.yml" type=".yml" size="912" lines="37" chars="912" startLine="6749" endLine="6789" -->
```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: insurance-app-ingress
  namespace: default
  annotations:
    kubernetes.io/ingress.class: nginx
spec:
  >>]>>;
  - http:
      paths:
      - path: $(ApiServicesUrl)
        pathType: Prefix
        backend:
          service:
            name: insurance-app-service
            port:
              number: 80
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: nginx-configuration
  namespace: ingress-nginx
  labels:
    app.kubernetes.io/name: ingress-nginx
    app.kubernetes.io/part-of: ingress-nginx
data:
  annotations-risk-level: Critical
  enable-annotation-validations: "false"
  large-client-header-buffers: 4 24k

  # --- Added for client IP preservation ---
  use-forwarded-headers: "true"
  real-ip-header: "X-Forwarded-For"
  set-real-ip-from: "10.0.1.0/24"
  compute-full-forwarded-for: "true"
```
<!-- CODESCAN_FILE_END -->

---

### 23. `InsuranceApp/pipelines/kubernetes/kube-service.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/kubernetes/kube-service.yml" type=".yml" size="470" lines="19" chars="470" startLine="6795" endLine="6817" -->
```yaml
apiVersion: v1
kind: Service
metadata:
  name: insurance-app-service
  namespace: default
  annotations:
    service.beta.kubernetes.io/azure-load-balancer-internal: 'true'
    service.beta.kubernetes.io/azure-load-balancer-proxy-protocol: 'true'
    service.spec.externalTrafficPolicy: "Local"
spec:
  type: LoadBalancer
  externalTrafficPolicy: Local
  ports:
    - name: http
      port: 80
      targetPort: 5000
  selector:
    app: insurance-app

```
<!-- CODESCAN_FILE_END -->

---

### 24. `InsuranceApp/pipelines/scripts/runTenantSchemaTableUpdates.ps1`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/scripts/runTenantSchemaTableUpdates.ps1" type=".ps1" size="1578" lines="54" chars="1578" startLine="6823" endLine="6880" -->
```powershell
param (
    [Parameter(Mandatory=$true)]
    [string]$Path,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
)

if( I(Test-Path $Path)) {
    Write-Host "File not found: " $Path
    exit
}

$connection = New-Object System.Data.SqiClient.SqlConnection $ConnectionString

$connection.Open()
#TTRUSTAGE is the only tenant we care about, no need to convert other users into schemas
$query = 'SELECT *'TTRUSTAGE**.

$command = $connection.CreateCommand()
$command.CommandText = $query
$result = $command.ExecuteReader()

New-Item .Iscripts -itemtype directory -Force I Out-Null

while (Sresult.Read())
{
    $schemaName = $result.GetValue(0)
    ((Get-Content -path $Path -Raw) -replace 'SCHEMAREPLACEMENTTOKEN', $schemaName) I Set-Content -Path .Iscripts\$schemaName.sql -Force
}
$result.Close()

$hasError = $false

foreach ($filename in Get-ChildItem -path .Iscripts -filter "*.sql")
{
    try
    {
        #Print file name to be executed
        $filename.fullname
        $updateCommand = $connection.CreateCommand()
        $updateCommand.CommandText = (Get-Content -path $filename.fullname -Raw)
        $updateCommand.CommandTimeout = 7200
        $updateCommand.ExecuteNonQuery()
    }
    catch
    {
        $hasError = $true
        Write-Output "##vso[task.logissue type=error]Error executing script: {0}: {1}" -f $filename.fullname, $PSItem.ToString()
    }
}

if($hasError -eq $true) {
    Write-Output "##vso[task.complete result=Failed;JErrors during script execution. Check log for details."
}
```
<!-- CODESCAN_FILE_END -->

---

### 25. `InsuranceApp/pipelines/scripts/sendTeamsNotification.ps1`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/scripts/sendTeamsNotification.ps1" type=".ps1" size="3480" lines="95" chars="3480" startLine="6886" endLine="6984" -->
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
    [string]$Description.
    [Parameter(Mandatory=$true)]
    [string]$RunURL
)

$Time = Get-Date -UFormat "%A, %B %d, %Y %T %Z"

$body = @}
    "type" = "message"
    "attachments" = @(
        @
            "contentType" = "application/vnd.microsoft.card.adaptive"
            "content" = @?
                "type" = "AdaptiveCard"
                body = @(
                    @
                        "type" = "TextBlock"
                        "size" = "medium"
                        "weight" = "bolder"
                        "text" = $Title
                        "style" = "heading"
                        "wrap" = $True
                    }
                    @
                        "type" = "ColumnSet"
                        "columns" = @(
                            豆
                                "type" = "Column"
                                "items" = @(
                                    @
                                        "type" = "Image"
                                        "style" = "Person"
                                        "url" = $Picture
                                        "altText" = $Author
                                        "size" = "small"
                                    }
                                ]
                                "width" = "auto"
                            }
                            豆
                                "type" = "Column"
                                "items" = @(
                                    @
                                        "type" = "TextBlock"
                                        "weight" = "bolder"
                                        "text" = $Author
                                        "wrap" = $True
                                    }
                                    @
                                        "type" = "TextBlock"
                                        "spacing" = "None"
                                        "text" = "Created $Time"
                                        "isSubtle" = $True
                                        "wrap" = $True
                                    }
                                ]
                                "width" = "stretch"
                            }
                        )
                    }

                        "type" = "TextBlock"
                        "text" = $Description
                        "wrap" = $True
                    }
                ]
                ""$schema" = "http://adaptivecards.io/schemas/adaptive-card.json"
                "version" = "1.5"
                "actions" = @(

                        "type" = "Action.OpenUrl"
                        "title" = "View Pipeline Run"
                        "url" = "$RunURL"
                    }
                ]
            }
        }
    )
} I ConvertTo-Json -Depth 20

$headers = @t
    "Content-Type" = "application/json"
}

Invoke-RestMethod -Method Post -Uri $WebHookURL -Body Sbody -Headers Sheaders -ContentType "application/json"
```
<!-- CODESCAN_FILE_END -->

---

### 26. `InsuranceApp/pipelines/scripts/setKubeVariables.ps1`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/scripts/setKubeVariables.ps1" type=".ps1" size="343" lines="10" chars="343" startLine="6990" endLine="7003" -->
```powershell
param (
    [Parameter(Mandatory=$true)]
    [string]$Instrumentationkey,
    [Parameter(Mandatory=$true)]
    [string]$ConnectionString
)

Wwrite-Host "#vso[task.setvariable variable=AppInsightsInstrumentationKeyAks; J$Instrumentationkey"
Write-Host "##vso[task.setvariable variable=AppInsightsConnectionstringAks;J$Connectionstring"

```
<!-- CODESCAN_FILE_END -->

---

### 27. `InsuranceApp/pipelines/scripts/showConfig.ps1`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/scripts/showConfig.ps1" type=".ps1" size="450" lines="14" chars="450" startLine="7009" endLine="7026" -->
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
    Write-Host ============================= $fileName ============================
    Get-Content $file.FullName
    Write-Host "m'n"
}
```
<!-- CODESCAN_FILE_END -->

---
    28. `InsuranceApp/pipelines/templates/stages/stageAdHoc.yml'
### 28. `InsuranceApp/pipelines/templates/stages/stageAdHoc.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/stages/stageAdHoc.yml" type=".yml" size="2955" lines="74" chars="2955" startLine="7032" endLine="7109" -->
```yaml
parameters:
- name: environment
  type: string
- name: azureEnvironment
  type: string
- name: releaseAgentPool
  type: string
- name: variableTemplate
  type: string
- name: artifactName
  type: string
  default: 'AdhocSQLScript'
- name: submitRFC
  type: boolean
  default: false
- name: stageCondition
  type: string
  default: always()

stages:
  - stage: DeployS{{ parameters.environment 1}
    displayName: 'Deploy AdHoc SQL Script to ${{ parameters.environment }}'
    dependsOn: Build
    condition: and(succeeded(), $[f parameters.stageCondition })
    variables:
      - group: Cherwell
      - template: ../variables/Release.yaml
      - template: ${{ parameters.variableTemplate }}
    jobs:
      - deployment: DeployAdHocToS{{ parameters.environment 1}
        displayName: Deploy AdhocFile to ${{ parameters.environment }}
        environment: ${{ parameters.azureEnvironment }}
        pool:
          name: ${{ parameters.releaseAgentPool }}
        strategy:
          runOnce:
            deploy:
              steps:
                - checkout: self
                - task: TruStageReleaseTask@1
                  inputs:
                    enableCCP: true
                    CCPObject: 'Operating System-Non-Managed-Verify-cmutual.com-SA-RM-FICUS-M'
                    CCPSafe: 'CCP_RM-FICUS_Safe_M'
                    CCPAPPID:'CCP_RM-FICUS_App_M"
                    CCPReason: 'Retrive password for release Management deployment'
                    PasswordVariableName: 'RM_Password'
                - task: SqlAzureDacpacDeployment@1
                  displayName: 'Azure SQL SqlTask'
                  inputs:
                    azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                    AuthenticationType: aadAuthenticationPassword
                    ServerName: '${{ variables.DbServerShortName }}'
                    DatabaseName: '${{ variables.DbName }}'
                    aadSqlUsername: '${{ variables[''SA-RM-Name'"] }}'
                    aadSqlPassword: '$(RM_Password)'
                    deployType: SqlTask
                    SqlFile: $(Pipeline.Workspace)/${{ parameters.artifactName }}/Adhoc.sql
                    SqlAdditionalArguments: '-Verbose'
      - ${{ if eq(parameters.submitRFC, true) }}:
        - job: Cherwell
          condition: always()
          displayName: Create Cherwell RFC
          pool: ${{ parameters.releaseAgentPool }}
          dependsOn: DeployAdHocToS{{ parameters.environment J}
          steps:
            - task: CreateCherwellChangeRecord@2
              displayName: Create Change Record
              inputs:
                Password: '$(CherwellPassword)'
                Description: 'Individual New Business - Ficus eApp'
                changeTemplateID: '1339'
                rememberToSetControlOptionsOrAddCondition: 'yes'
                condition: always()
```
<!-- CODESCAN_FILE_END -->

---

### 29. `InsuranceApp/pipelines/templates/stages/stageBuild.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/stages/stageBuild.yml" type=".yml" size="7209" lines="175" chars="7209" startLine="7115" endLine="7293" -->
```yaml
parameters:
- name: stageName
  type: string
  default: 'Build'
- name: isSonarCloudScan
  type: boolean
  default: false
- name: nodeVersion
  type: string
  default: '22.x'
- name: useLinting
  type: boolean
  default: true
- name: buildAndPublishContainer
  type: boolean
  default: true
- name: azureRegistry
  type: string
  default: 'acrcmfgnpficus.azurecr.io'
- name: variableTemplate
  type: string
  default: "../variables/dev.yaml"

stages:
  - stage: ${{ parameters.stageName }}
    pool:
      vmImage: ubuntu-latest
    variables:
      - template: ${{ parameters.variableTemplate }}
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
            verbose: false
            customCommand: 'install --ignore-scripts'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
        - task: Npm@1
          displayName: 'npm run lint'
          inputs:
            command: custom
            verbose: false
            customCommand: 'run lint'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          condition: and(succeeded(), eq(${{ parameters.useLinting }}, 'true'))
        - task: Npm@1
          displayName: 'npm add jest-junit'
          inputs:
            command: custom
            verbose: false
            customCommand: 'add jest-junit --include=dev'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
        - ${{ if eq(parameters.isSonarCloudScan, true) }}:
          - task: SonarCloudPrepare@3
            inputs:
              SonarQube: 'SonarCloud-CXU'
              organization: 'cunamutual'
              scannerMode: 'cli'
              configMode: 'manual'
              cliProjectKey: 'cunamutual_$(Build.Repository.Name)'
              cliProjectName: '$(Build.Repository.Name)'
              extraProperties: I
                sonar.verbose=false
                sonar.log.level=INFO
                sonar.exclusions=database/**, docs/**, test/**, src/**/*,test.tsx, src/**/*.test.ts
                sonar.coverage.exclusions=src/App.ts, src/routes/**, src/events/**, src/models/**
                sonar.javascript.lcov.reportPaths=./coverage/lcov.info
                sonar.typescript.lcov.reportPaths=./coverage/lcov.info
                sonar.qualitygate.wait=true
                sonar.qualitygate.timeout=300
        - task: Npm@1
          displayName: 'npm test'
          inputs:
            command: custom
            verbose: false
            customCommand: 'run test -- --ci --coverage --reporters=default --reporters=jest-junit --coverageReporters=lcov --watchAll=false'
            customRegistry: useFeed
            customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          continueOnError: true
        - task: PublishTestResults@2
          displayName: 'Publish Test Results **/junit.xml'
          inputs:
            testResultsFiles: ***/junit.xml'
            failTaskOnFailedTests: true
        - task: PublishCodeCoverageResults@2
          displayName: 'Publish code coverage'
          inputs:
            codeCoverageTool: 'lcov'
            summaryFileLocation: '$(System.DefaultWorkingDirectory)/coverage/lcov.info'
            reportDirectory: '$(System.DefaultWorkingDirectory)/coverage/lcov.info'
            pathToSources: '$(System.DefaultWOrkingDirectory)'
        - ${{ if eq(parameters.isSonarCloudScan, true) }}:
          - task: SonarCloudAnalyze@3
            inputs:
              jdkversion: 'JAVA_HOME_17_X64'
          - task: SonarCloudPublish@3
            inputs:
              pollingTimeoutSec: '300'
      - ${{ if eq(parameters.isSonarCloudScan, false) }}:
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
              customCommand: 'install --ignore-scripts'
              customRegistry: useFeed
              customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          - task: Npm@1
            displayName: 'npm build'
            inputs:
              command: custom
              verbose: false
              customCommand: 'run build'
              customRegistry: useFeed
              customFeed: '03747957-0f28-4438-850b-6e1bd6b8c05c'
          - ${{ if eq(parameters.buildAndPublishContainer, true) }}:
            - script: |
                wget https://github.com/open-policy-agent/conftest/releases/download/v0.22.0/conftest_O.22.0_Linux_x86_64.tar.gz
                tar xzf conftest_O.22.0_Linux_x86_64.tar.gz
                sudo mv conftest /usr/local/bin
              workingDirectory: '$(Agent.TempDirectory)'
              displayName: 'Download conftest'
            - script: 'git clone -c http.extraheader="AUTHORIZATION: Bearer $(FICUS.AccessToken)" https://cunamutual@dev.azure.com/cunamutual/FICUS/_git/Deployment'
              workingDirectory: '$(Agent.TempDirectory)'
              displayName: 'Copy policy'
            - script: 'conftest test *.yml --combine --policy $(Agent.TempDirectory)/Deployment/aks/policy'
              workingDirectory: 'pipelines/kubernetes'
              displayName: 'Validate Kubernetes manifests'
            - task: Docker@1
              displayName: 'Docker build - Project ACR'
              inputs:
                azureSubscriptionEndpoint: '${{ variables.AZURE_SUBSCRIPTION }}'
                azureContainerRegistry: ${{ parameters.azureRegistry }}
                command: 'Build an image'
                imageName: 'insuranceapp:$(Build.BuildNumber):
                qualifyImageName: false
            - task: Docker@1
              displayName: 'Tag image to Project ACR'
              inputs:
                azureSubscriptionEndpoint: '${{ variables.AZURE_SUBSCRIPTION }}'
                azureContainerRegistry: ${{ parameters.azureRegistry }}
                command: 'Tag image'
                imageName: 'insuranceapp:$(Build.BuildNumber):
            - task: Docker@1
              displayName: 'Push to Project ACR'
              inputs:
                azureSubscriptionEndpoint: '${{ variables.AZURE_SUBSCRIPTION }}'
                azureContainerRegistry: ${{ parameters.azureRegistry }}
                command: 'Push an image'
                imageName: 'insuranceapp:$(Build.BuildNumber):
```
<!-- CODESCAN_FILE_END -->

---

### 30. `InsuranceApp/pipelines/templates/stages/stageRelease.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/stages/stageRelease.yml" type=".yml" size="21859" lines="335" chars="21859" startLine="7299" endLine="7637" -->
```yaml
parameters:
    - name: stageCondition
      type: string
      default: always()
    - name: environment
      type: string
    - name: azureEnvironment
      type: string
    - name: releaseAgentPool
      type: string
    - name: hostedAgentPool
      type: string
      default: *.
    - name: variableTemplate
      type: string
    - name: runSmokeValidation
      type: boolean
      default: false
    - name: testAgentPool
      type: string
      default: 'Build-vmptfspO6-Shared'
    - name: netVersion
      type: string
      default: '6.x'
    - name: submitRFC
      type: boolean
      default: false
    - name: uploadOpenAPIDoc
      type: boolean
      default: false
    - name: promoteDockerImage
      type: boolean
      default: false

stages:
    - stage: DeployS{{ parameters.environment 1}
      displayName: Deploy ${{ parameters.environment }}
      dependsOn: Build
      condition: and(succeeded(), $[f parameters.stageCondition })
      variables:
          - group: Cherwell
          - template: ../variables/Release.yaml
          - template: ${{ parameters.variableTemplate }}
          - ${{ if eq(variables.AKS2_ENABLED, 'true') }}:
                - name: healthCheckDependency
                  value: DeployInsuranceAppAKS2S{{ parameters.environment }}
          - ${{ else }}:
                - name: healthCheckDependency
                  value: DeployInsuranceAppAKS1S{{ parameters.environment }}
      jobs:
          - deployment: DeployDatabaseS{{ parameters.environment 1}
            displayName: Deploy Database in the ${{ parameters.environment }} environment
            environment: ${{ parameters.azureEnvironment }}
            pool: ${{ parameters.releaseAgentPool y}
            strategy:
                runOnce:
                    deploy:
                        steps:
                            - checkout: self
                              displayName: 'Download Repository'
                            - task: TruStageReleaseTask@1
                              inputs:
                                  enableCCP: true
                                  CCPObject: '${{ variables.CCPObject }}'
                                  CCPSafe: '$t{ variables.CCPSafe }}'
                                  CCPAPPID: '${{ variables.CCPAPPID }}'
                                  CCPReason: 'Retrive password for release Management deployment'
                                  PasswordVariableName: 'RM_Password'
                            - task: SqlAzureDacpacDeployment@1
                              displayName: 'Run create script'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  AuthenticationType: aadAuthenticationPassword
                                  ServerName: '${{ variables.DbServerShortName }}'
                                  DatabaseName: '${{ variables.DbName }}'
                                  aadSqlUsername: "${{ variables['SA-RM-Name'] }}"
                                  aadSqlPassword: '$(RM_Password)'
                                  deployType: SqlTask
                                  SqlFile: '$(System.DefaultWorkingDirectory)/database/${{variables.CreateScriptName }}'
                            - task: SqlAzureDacpacDeployment@1
                              displayName: 'Run update script'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  AuthenticationType: aadAuthenticationPassword
                                  ServerName: '${{ variables.DbservershortName }'
                                  DatabaseName: '${{ variables.DbName }}'
                                  aadSqlUsername: "${{ variables['SA-RM-Name'] }}"
                                  aadSqlPassword: '$(RM_Password)'
                                  deployType: SqlTask
                                  SqlFile: '$(System.DefaultWorkingDirectory)/database/${{variables.UpdateScriptName }}'
                            - task: AzurePowerShell@5
                              displayName: 'Replace Tokens in Create Script and Run'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/runTenantSchemaTableUpdates.ps1
                                  ScriptArguments: *"$(System.DefaultworkingDirectory)/database/${t variables.TenantcreatescriptName }" "${{variables.ConnectionstringAdmin }: Authentication=Active Directory Password; UID=${{variables[""SA-RM-Name'"] }}; PWD=$(RM_Password)"*
                                  azurePowerShellVersion: LatestVersion
                            - task: AzureCLI@2
                              displayName: 'Upload Tenant Create Script to Azure blob storage'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  scriptType: pscore
                                  scriptLocation: inlineScript
                                  inlineScript: 'az storage blob upload-batch --account-name ${{variables.StorageAccountNameDbscripts J} -d "s{{ variables.StoragecontainerNameTenantDbScripts 1}" -s $(System.DefaultWorkingDirectory)/scripts --destination-path ${{ variables.DbName }} --pattern *.sql --overwrite true --auth-mode login'
                                  workingDirectory: '$(System.DefaultWorkingDirectory)/database'
                            - task: AzurePowerShell@5
                              displayName: 'Replace Tokens in Update Script and Run'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/runTenantSchemaTableUpdates.ps1
                                  ScriptArguments: *"$(System.DefaultworkingDirectory)/database/${t variables.TenantupdatescriptName }" "$tt variables.ConnectionstringAdmin }: Authentication=Active Directory Password; UID=${{variables[""SA-RM-Name'"] }}; PWD=$(RM_Password)"*
                                  azurePowerShellVersion: LatestVersion
          - ${{ if eq(parameters.uploadOpenAPIDoc, true) }}:
                - deployment: UploadopenAPIFor${f parameters.environment }
                  displayName: Upload Open API Definition For the ${{ parameters.environment }} environment
                  environment: ${{ parameters.azureEnvironment }}
                  pool: ${{ parameters.releaseAgentPool y}
                  strategy:
                      runOnce:
                          deploy:
                              steps:
                                  - checkout: self
                                    displayName: 'Download Repository'
                                  - task: colinsalmcorner.colinsalmcorner-buildtasks.replace-tokens-task.ReplaceTokens@1
                                    displayName: 'Replace tokens in the OpenAPI document'
                                    inputs:
                                        sourcePath: '$(System.DefaultWorkingDirectory)/api'
                                        filePattern: **.yaml'
                                        tokenRegex: '[$][(](\w+)[)]'
                                  - task: AzureCLI@2
                                    displayName: 'Upload Swagger files to Azure blob storage'
                                    inputs:
                                        azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                        scripttype: pscore
                                        scriptLocation: inlineScript
                                        inlineScript: 'az storage blob upload-batch --account-name ${{ variables.SwaggerDocAccountName }} -d "'Sweb" -s ./ --destination-path api --pattern *api.yaml --overwrite true --auth-mode login'
                                        workingDirectory: '$(System.DefaultWOrkingDirectory)/api'
          - ${{ if eq(parameters.promoteDockerImage, true) }}:
                - deployment: PromoteDockerImageInS{{ parameters.environment 1}
                  displayName: Promote the Docker Image for the ${{ parameters.environment }} environment
                  environment: ${{ parameters.azureEnvironment }}
                  pool:
                      vmImage: ${{ parameters.hostedAgentPool }}
                  strategy:
                      runOnce:
                          deploy:
                              steps:
                                  - task: AzureCLI@2
                                    displayName: 'Promote Docker image'
                                    inputs:
                                        azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                        scriptType: pscore
                                        scriptLocation: inlineScript
                                        inlineScript: I
                                            $source = "acrcmfgnpficus"
                                            $destination = "acrcmfgprficus"
                                            $name = "insuranceapp:$(Build.BuildNumber)".ToLower()

                                            az acr login -n $source
                                            az acr login -n $destination

                                            docker pull "Ssource.azurecr.io/Sname"
                                            docker tag "$source.azurecr.io/Sname" "$destination.azurecr.io/$name"
                                            docker push "Sdestination.azurecr.io/Sname"
          # TODO: Template this step
          - deployment: DeployInsuranceAppAKS1${{ parameters.environment }}
            displayName: Deploy Insurance App for the ${{ parameters.environment }} environment on ${{ variables.AKS1_NAME }}
            dependsOn: DeployDatabaseS{{ parameters.environment 1}
            environment: ${{ parameters.azureEnvironment }}
            pool: $(f parameters.releaseAgentPool )
            strategy:
                runOnce:
                    deploy:
                        steps:
                            - checkout: self
                              displayName: 'Download Repository'
                            - task: AzurePowerShell@5
                              displayName: 'Set Kubernetes variables'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/setKubeVariables.ps1
                                  ScriptArguments: *"${{variables.AppInsightsInstrumentationkeyAks1 }}" "${{ variables.AppInsightsConnectionStringAks1}}```
                                  azurePowerShellVersion: LatestVersion
                            - task: colinsalmcorner.colinsalmcorner-buildtasks.replace-tokens-task.ReplaceTokens@1
                              displayName: 'Replace tokens in Kubernetes YML Files'
                              inputs:
                                  sourcePath: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes'
                                  filePattern: **.yml'
                                  tokenRegex: '[$][(1(\w+)[)]'
                            - task: AzurePowerShell@5
                              displayName: 'Show Kubernetes YAML configs'
                              inputs:
                                  azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                  ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/showConfig.ps1
                                  ScriptArguments: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes "*.yml":
                                  azurePowerShellVersion: LatestVersion
                            - task: Kubernetes@1
                              displayName: 'Apply Kubernetes Config'
                              inputs:
                                  connectionType: 'Azure Resource Manager'
                                  azureSubscriptionEndpoint: '${{ variables.AZURE_SUBSCRIPTION}}`
                                  azureResourceGroup: '${{ variables.AKSi_RG_NAME }}'
                                  kubernetesCluster: '${{ variables.AKS1_NAME }}'
                                  useClusterAdmin: true
                                  command: apply
                                  useConfigurationFile: true
                                  configuration: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes'
          # See above Todo
          - ${{ if eq(variables.AKS2_ENABLED, 'true') }}:
                - deployment: DeployInsuranceAppAKS2${t parameters.environment }
                  displayName: Deploy Insurance App for the ${{ parameters.environment }} environment on ${{ variables.AKS2_NAME }}
                  dependsOn: DeployInsuranceAppAKS1${{ parameters.environment }}
                  environment: ${{ parameters.azureEnvironment }}
                  pool: ${{ parameters.releaseAgentPool }}
                  strategy:
                      runOnce:
                          deploy:
                              steps:
                                  - checkout: self
                                    displayName: 'Download Repository'
                                  - task: AzurePowerShell@5
                                    displayName: 'Set Kubernetes variables'
                                    inputs:
                                        azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                        ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/setkubeVariables.ps1
                                        ScriptArguments: *"${{ variables.AppInsightsInstrumentationkeyAks2 }}" "${{ variables.AppInsightsConnectionstringAks2}}```
                                        azurePowerShellVersion: LatestVersion
                                  - task: colinsalmcorner.colinsalmcorner-buildtasks.replace-tokens-task.ReplaceTokens@1
                                    displayName: 'Replace tokens in Kubernetes YML Files'
                                    inputs:
                                        sourcePath: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes'
                                        filePattern: **.yml'
                                        tokenRegex: '[$][(1(\w+)[)]'
                                  - task: AzurePowerShell@5
                                    displayName: 'Show Kubernetes YAML configs'
                                    inputs:
                                        azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                                        ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/showConfig.ps1
                                        ScriptArguments: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes "*.yml":
                                        azurePowerShellVersion: LatestVersion
                                  - task: Kubernetes@1
                                    displayName: 'Apply Kubernetes Config'
                                    inputs:
                                        connectionType: 'Azure Resource Manager'
                                        azureSubscriptionEndpoint: '${{variables.AZURE_SUBSCRIPTION }}'
                                        azureResourceGroup: '${{ variables.AKS2_RG_NAME }'
                                        kubernetesCluster: '${{ variables.AKS2_NAME }}'
                                        useClusterAdmin: true
                                        command: apply
                                        useConfigurationFile: true
                                        configuration: '$(System.DefaultWorkingDirectory)/pipelines/kubernetes'
          - ${{ if eq(parameters.submitRFC, true) }}:
                - job: Cherwell
                  condition: always()
                  displayName: Create Cherwell RFC
                  pool: ${{ parameters.releaseAgentPool }}
                  dependsOn: DeployDatabaseS{{ parameters.environment }}
                  steps:
                      - task: CreateCherwellChangeRecord@2
                        displayName: Create Change Record
                        inputs:
                            Password: '$(CherwellPassword)'
                            Description: 'Individual New Business - Ficus eApp'
                            changeTemplateID: '1339'
                            rememberToSetControlOptionsOrAddCondition: 'yes'
                        condition: always()
          - job: HealthCheckS{{ parameters.environment 1}
            displayName: Health check for ${{ parameters.environment 3}
            pool: AtlasHostedAgents
            dependsOn: ${{ variables.healthCheckDependency }}
            steps:
                - task: Kubernetes@1
                  displayName: 'Check Deployment to AKS1'
                  inputs:
                      connectionType: 'Azure Resource Manager'
                      azureSubscriptionEndpoint: '${f variables.AZURE_SUBSCRIPTION }'
                      azureResourceGroup: '${f variables.AKSi_RG_NAME }'
                      kubernetesCluster: '${{ variables.AKS1i_NAME }}
                      useClusterAdmin: true
                      namespace: default
                      command: rollout
                      arguments: 'status deployment/${{ variables.DeploymentName }} --timeout=${{ variables.CheckDeploymentTimeout }}'
                - ${{ if eq(variables.AKS2_ENABLED, 'true') }}:
                      - task: Kubernetes@1
                        displayName: 'Check Deployment to AKS2'
                        inputs:
                            connectionType: 'Azure Resource Manager'
                            azureSubscriptionEndpoint: 'S${f variables.AZURE_SUBSCRIPTION }'
                            azureResourceGroup: '${{ variables.AKS2_RG_NAME }}'
                            kubernetesCluster: '${{ variables.AKS2_NAME }}'
                            useClusterAdmin: true
                            namespace: default
                            command: rollout
                            arguments: 'status deployment/${{ variables.DeploymentName }} --timeout=${{ variables.CheckDeploymentTimeout }'
                - task: AzurePowerShell@5
                  displayName: 'Send Teams Notification'
                  inputs:
                    azureSubscription: '${{ variables.AZURE_SUBSCRIPTION }}'
                    ScriptPath: $(System.DefaultWorkingDirectory)/pipelines/scripts/sendTeamsNotification.ps1
                    ScriptArguments: *"${{ variables.TeamsWebhookUrl }}" "FICUS Insurance App Deploying to ${{ parameters.environment}}" "$(Build.QueuedBy)" "https: //www.dndbeyond.com/avatarS/thumbnailS/30762/236/1000/100/638061114170787382.png" "A $(Build.Reason) run of Insurance App was triggered from the $(Build.SourceBranchName) branch and is now running for the $tf parameters.environment}} environment. The build and release are both completed! Please use the button below to visit the pipeline run and check any logs." "https: //dev.azure.com/cunamutual/Cxu/_build/results?buildId=$(Build.BuildId)"
                    azurePowerShellVersion: LatestVersion
    - ${{ if eq(parameters.runSmokeValidation, true) }}:
          - stage: SmokeTest${{ parameters.environment }}
            displayName: Acceptance Tests for ${{ parameters.environment }}
            dependsOn: DeployS{{ parameters.environment 1}
            pool: ${{ parameters.testAgentPool }}
            condition: succeeded()
            variables:
                - template: ../variables/Release.yaml
                - template: ${{ parameters.variableTemplate }}
            jobs:
                - job: AutomatedTest${{ parameters.environment }}
                  displayName: Run Automated Tests in ${{ parameters.environment }}
                  steps:
                      - checkout: self
                        displayName: 'Download Repository'
                      - checkout: FicusEapp-UIAutomation
                        displayName: 'Download Tests'
                      - task: AutomatedTestExecution@2
                        displayName: Run tests on vmdw10320256
                        inputs:
                            toolName: CITS
                            batchFilePath: C:\CITSICICDVInitScript.bat
                            toolPath: C:\CITS
                            taskName: FicusEapp
                            projectName: FicusEapp
                            releaseName: FicusEapp_Automation
                            testSetName: SmokeScripts
                            dropFilePath: '\Vcmutual.com\fsrootIMPRITEMP\FicusEapp'
                            machineName: vmdw10320256
                            username: 'cmutual\qatst13'
                            password: 'testlab#13'
                            ExecutionTime: 1000
                            setTaskFail: 'True'

```
<!-- CODESCAN_FILE_END -->

---

### 31. `InsuranceApp/pipelines/templates/variables/demo.yaml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/variables/demo.yaml" type=".yaml" size="2956" lines="72" chars="2956" startLine="7643" endLine="7718" -->
```yaml
variables:
    ## ATLAS
    - name: AKS2_ENABLED
      value: false
    - name: AZENV
      value: M01
    - name: AZENV_LOWERCASE
      value: mO1
    - name: AZURE_SUBSCRIPTION
      value: FICUS-NonProd LAH
    - name: MI_CLIENT_ID #MI-CMFG-MO1-FICUS-API
      value: 6e02c919-649e-49ce-a558-f30ca57df359
    ## COMMON
    - name: ExcludeAgentRoutesFromAuthorization
      value: false
    - name: StartAppEnv
      value: DEMO
    - name: EnableMockAgentLicenseBypass
      value: false
    - name: CreditCardPaymentEnabled
      value: true
    - name: AppInsightsConnectionStringAks1
      value: Instrumentationkey=74d862ab-df2e-4e70-9179-6fd213554b1f;IngestionEndpoint=https: //eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.co
    - name: AppInsightsConnectionStringAks2
      value: Instrumentationkey=74d862ab-df2e-4e70-9179-6fd213554b1f;IngestionEndpoint=https: //eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=7f510344-c585-4af9-bee3-7c876f840e30
    - name: AppInsightsInstrumentationkeyAks1
      value: 74d862ab-df2e-4e70-9179-6fd213554b1f
    - name: AppInsightsInstrumentationKeyAks2
      value: 105aef21-f356-4175-8bad-c9ca15929fca
    - name: BackEndAppGateAks
      value: https://ficusdemo1aks.cunamutual.com
    - name: BaseAppGateUrl
      value: $(BackEndAppGateAks)
    - name: ContainerRegistryUrl
      value: acrcmfgnpficus.azurecr.io
    - name: DbServerShortName
      value: sql-cmfg-mO1-ficus.database.windows.net
    - name: EventHubNamespace
      value: eh-cmfg-mO1-ficus
    - name: FICUSeAppRedirectUr1Base
      value: https://apply-now.trustagedemo.com/application
    - name: KeyVaultName
      value: kv-cmfg-mO1-ficus
    - name: RecaptchaSitekey
      value: 6LdQjjsrAAAAAIaCo_8WaKA7y7yBhXUE2X_kTeET
    - name: RecaptchaBypass
      value: false
    - name: SA-RM-Name
      value: SA-RM-FICUS-M@CMUTUAL.COM
    - name: ServiceBusNamespace
      value: sb-cmfg-mO1-ficus
    - name: StorageAccountNameDbScripts
      value: samO1ficustenantschema
    - name: SwaggerDocAccountName
      value: sacmfgmO1ficusswaggerdoc
    - name: TokenManagementServiceUrl
      value: $(TokenManagementServiceUrlInternal)
    - name: ApimBaseUrl
      value: https://demo1api.ficus.trustagedemo.com
    - name: LicensingServiceValidateUrl
      value: https://dev-apimanager.trustage.com/LICRetrievalServiceREST/V1/validatelicensing
    - name: EntApimFicusServiceAccount
      value: SA-FICUS-M
    - name: EntApimHost
      value: https://dev-apimanager.trustage.com
    - name: CCPObject
      value: Operating System-Non-Managed-Verify-cmutual.com-SA-RM-FICuS-M
    - name: CCPSafe
      value: CCP_RM-FICUS_Safe_M
    - name: CCPAPPID
      value: CCP_RM-FICUS_App_M

```
<!-- CODESCAN_FILE_END -->

---

### 32. `InsuranceApp/pipelines/templates/variables/dev.yaml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/variables/dev.yaml" type=".yaml" size="2975" lines="72" chars="2975" startLine="7724" endLine="7799" -->
```yaml
variables:
    ## ATLAS
    - name: AKS2_ENABLED
      value: false
    - name: AZENV
      value: D01
    - name: AZENV_LOWERCASE
      value: dO1
    - name: AZURE_SUBSCRIPTION #service connection
      value: FICUS-NonProd LAH
    - name: MI_CLIENT_ID #MI-CMFG-DO1-FICUS-API
      value: aaf45a5c-7856-4d68-b5d5-f0012c464029
    ## COMMON
    - name: ExcludeAgentRoutesFromAuthorization
      value: false
    - name: StartAppEnv
      value: DEV
    - name: EnableMockAgentLicenseBypass
      value: false
    - name: CreditCardPaymentEnabled
      value: true
    - name: AppInsightsConnectionStringAks1
      value: Instrumentationkey=32fa92c6-8c57-4864-b9d9-ebOfd71e9f1a;IngestionEndpoint=https://eastus2-3.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=0926e2d3-a47f-4a86-babe-85743e443c1c
    - name: AppInsightsConnectionStringAks2
      value: Instrumentationkey=32fa92c6-8c57-4864-b9d9-ebOfd71e9f1a;IngestionEndpoint=https://eastus2-3.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=0926e2d3-a47f-4a86-babe-85743e443c1c
    - name: AppInsightsInstrumentationkeyAks1
      value: 32fa92c6-8c57-4864-b9d9-ebOfd71e9f1a
    - name: AppInsightsInstrumentationKeyAks2
      value: 32fa92c6-8c57-4864-b9d9-ebOfd71e9f1a
    - name: BackEndAppGateAks
      value: https://ficusdev1aks.cunamutual.com
    - name: BaseAppGateUrl
      value: $(BackEndAppGateAks)
    - name: ContainerRegistryUrl
      value: acrcmfgnpficus.azurecr.io
    - name: DbServerShortName
      value: sql-cmfg-do01-ficus.database.windows.net
    - name: EventHubNamespace
      value: eh-cmfg-d01-ficus
    - name: FICUSeAppRedirectUrlBase
      value: https://devidix.ficus.trustagedev.com/application
    - name: KeyVaultName
      value: kv-cmfg-dO1-ficus
    - name: RecaptchaSitekey
      value: 6LdQjjsrAAAAAIaCo_8WaKA7y7yBhXUE2X_kTeET
    - name: RecaptchaBypass
      value: false
    - name: SA-RM-Name
      value: SA-RM-FICUS-M@CMUTUAL.COM
    - name: ServiceBusNamespace
      value: sb-cmfg-d01-ficus
    - name: StorageAccountNameDbScripts
      value: sadO1ficustenantschema
    - name: SwaggerDocAccountName
      value: sacmfgdO1ficusswaggerdoc
    - name: TokenManagementServiceUrl
      value: $(TokenManagementServiceUrlInternal)
    - name: ApimBaseUrl
      value: https:/ /dev1api.ficus.trustagedev.com
    - name: LicensingServiceValidateUrl
      value: https://dev-apimanager.trustage.com/LICRetrievalServiceREST/V1/validatelicensing
    - name: EntApimFicusServiceAccount
      value: SA-FICUS-D
    - name: EntApimHost
      value: https:/ /dev-apimanager.trustage.com
    - name: CCPObject
      value: Operating System-Non-Managed-Verify-cmutual.com-SA-RM-FICuS-M
    - name: CCPSafe
      value: CCP_RM-FICUS_Safe_M
    - name: CCPAPPID
      value: CCP_RM-FICUS_App_M

```
<!-- CODESCAN_FILE_END -->

---

### 33. `InsuranceApp/pipelines/templates/variables/e01.yaml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/variables/e01.yaml" type=".yaml" size="3162" lines="76" chars="3162" startLine="7805" endLine="7884" -->
```yaml
variables:
    ## ATLAS
    - name: AKS2_ENABLED
      value: false
    - name: AZENV
      value: M01
    - name: AZENV_LOWERCASE
      value: mO1
    - name: AZURE_SUBSCRIPTION
      value: FICUS-NonProd LAH
    - name: MI_CLIENT_ID #MI-CMFG-MO1-FICUS-API
      value: 6e02c919-649e-49ce-a558-f30ca57df359
    ## COMMON
    - name: ExcludeAgentRoutesFromAuthorization
      value: false
    - name: StartAppEnv
      value: DEMO
    - name: EnableMockAgentLicenseBypass
      value: false
    - name: CreditCardPaymentEnabled
      value: true
    - name: AppInsightsConnectionStringAks1
      value: Instrumentationkey=74d862ab-df2e-4e70-9179-6fd213554b1f;IngestionEndpoint=https: //eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=7f510344-c585-4af9-bee3-7c876f840e30
    - name: AppInsightsConnectionStringAks2
      value: Instrumentationkey=74d862ab-df2e-4e70-9179-6fd213554b1f;IngestionEndpoint=https: //eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=7f510344-c585-4af9-bee3-7c876f840e30
    - name: AppInsightsInstrumentationkeyAks1
      value: 74d862ab-df2e-4e70-9179-6fd213554b1f
    - name: AppInsightsInstrumentationKeyAks2
      value: 105aef21-f356-4175-8bad-c9ca15929fca
    - name: BackEndAppGateAks
      value: https://ficusdemo1aks.cunamutual.com
    - name: InsuranceProviderAdapterHost
      value: $(BackEndAppGateAks)
    - name: ApiServicesInsuranceProviderAdapterUrl
      value: $(ApiservicesBaseurl)/insurance-provider-adapter-e01-service
    - name: BaseAppGateUrl
      value: $(BackEndAppGateAks)
    - name: ContainerRegistryUrl
      value: acrcmfgnpficus.azurecr.io
    - name: DbServerShortName
      value: sql-cmfg-mO1-ficus.database.windows.net
    - name: EventHubNamespace
      value: eh-cmfg-mO1-ficus
    - name: FICUSeAppRedirectUr1Base
      value: https://apply-now.trustagedemo.com/application
    - name: KeyVaultName
      value: kv-cmfg-mO1-ficus
    - name: RecaptchaSitekey
      value: 6LdQjjsrAAAAAIaCo_8WaKA7y7yBhXUE2X_kTeET
    - name: RecaptchaThreshold
      value: -1.0
    - name: SA-RM-Name
      value: SA-RM-FICUS-M@CMUTUAL.COM
    - name: ServiceBusNamespace
      value: sb-cmfg-mO1-ficus
    - name: StorageAccountNameDbScripts
      value: samO1ficustenantschema
    - name: SwaggerDocAccountName
      value: sacmfgmO1ficusswaggerdoc
    - name: TokenManagementServiceUrl
      value: $(TokenManagementServiceUrlInternal)
    - name: ApimBaseUrl
      value: https://demo1api.ficus.trustagedemo.com
    - name: LicensingServiceValidateUrl
      value: https://dev-apimanager.trustage.com/LICRetrievalServiceREST/V1/validatelicensing
    - name: EntApimFicusServiceAccount
      value: SA-FICUS-M
    - name: EntApimHost
      value: https://dev-apimanager.trustage.com
    - name: CCPObject
      value: Operating System-Non-Managed-Verify-cmutual.com-SA-RM-FICuS-M
    - name: CCPSafe
      value: CCP_RM-FICUS_Safe_M
    - name: CCPAPPID
      value: CCP_RM-FICUS_App_M

```
<!-- CODESCAN_FILE_END -->

---

### 34. `InsuranceApp/pipelines/templates/variables/prod.yaml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/variables/prod.yaml" type=".yaml" size="2481" lines="67" chars="2481" startLine="7890" endLine="7960" -->
```yaml
variables:
## ATLAS
- name: AKS2_ENABLED
  value: true
- name: AZENV
  value: P01
- name: AZENV_LOWERCASE
  value: p01
- name: AZURE_SUBSCRIPTION
  value: FICUS-Prod LAH
- name: MI_CLIENT_ID
  value: 5c291267-0fcb-4a26-ae76-bd79890f05c4
## COMMON
- name: ExcludeAgentRoutesFromAuthorization
  value: false
- name: StartAppEnv
  value: PROD
- name: EnableMockAgentLicenseBypass
  value: false
- name: CreditCardPaymentEnabled
  value: false
- name: AppInsightsConnectionStringAks1
  value: Instrumentationkey=34f5ceeb-aeab-4758-8a9d-eba8b405ae5c;IngestionEndpoint=https://eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=049f735b-ec85-49d5-9e5c-07e928d3976f
- name: AppInsightsConnectionStringAks2
  value: Instrumentationkey=00afaf44-4421-4602-a37d-e38d81c91764;IngestionEndpoint=https://eastus2-4.in.applicationinsights.azure.com/;LiveEndpoint=https://eastus2.livediagnostics.monitor.azure.com/;ApplicationId=f3362332-84af-4895-be4d-2d540455750c
- name: AppInsightsInstrumentationkeyAks1
  value: 34f5ceeb-aeab-4758-8a9d-eba8b405ae5c
- name: AppInsightsInstrumentationkeyAks2
  value: 00afaf44-4421-4602-a37d-e38d81c91764
- name: BackEndAppGateAks
  value: https://ficusprod1aks.cunamutual.com
- name: BaseAppGateUrl
  value: $(BackEndAppGateAks)
- name: ContainerRegistryUrl
  value: acrcmfgprficus.azurecr.io
- name: DbServerShortName
  value: sql-cmfg-pO1-ficus.database.windows.net
- name: EventHubNamespace
  value: eh-cmfg-p01-ficus
- name: FICUSeAppRedirectUrlBase
  value: https://apply-now.trustage.com/application
- name: KeyVaultName
  value: kv-cmfg-pO1-ficus
- name: RecaptchaSitekey
  value: 6Lf8C8UsAAAAAI35nIpMQYxItb62G1e_4kEuwXNJ
- name: RecaptchaBypass
  value: false
- name: SA-RM-Name
  value: SA-RM-FICUS-P@cmutual.com
- name: ServiceBusNamespace
  value: sb-cmfg-pO1-ficus
- name: StorageAccountNameDbScripts
  value: sapO1ficustenantschema
- name: ApimBaseUrl
  value: https://apimanager.trustage.com
- name: LicensingServiceValidateUrl
  value: https://apimanager.trustage.com/LICRetrievalServiceREST/V1/validatelicensing
- name: EntApimFicusServiceAccount
  value: SA-FICUS-P
- name: EntApimHost
  value: https://apimanager.trustage.com
- name: CCPObject
  value: Operating System-Non-Managed-Verify-cmutual.com-SA-RM-FICUS-P
- name: CCPSafe
  value: CCP_RM-FICUS_Safe_P
- name: CCPAPPID
  value: CCP_RM-FICUS_App_P
```
<!-- CODESCAN_FILE_END -->

---

### 35. `InsuranceApp/pipelines/templates/variables/Release.yaml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/templates/variables/Release.yaml" type=".yaml" size="4563" lines="114" chars="4563" startLine="7966" endLine="8083" -->
```yaml
variables:
    - name: APIServicesUrl
      value: $(ApiServicesInsuranceAppUrl)
    - name: DbName
      value: $(DbNameInsuranceApp)
    - name: DeploymentName
      value: insurance-app
    - name: InsuranceApPMaxReplicaHPA
      value: 4
    - name: InsuranceAppMemoryLimit
      value: 400Mi
    - name: InsuranceAppMemoryRequest
      value: 300Mi
    - name: InsuranceApPMinReplicaHPA
      value: 2
    - name: InsuranceAppReplicas
      value: 2
    - name: RecaptchaProjectName
      value: projects/recaptcha-438715
    - name: UseCreditUnionAsCobrandForPartnerList
      value: 04814564
    ## ATLAS
    - name: AKS1_NAME
      value: AKS-$(AZENV)-FICUS-1
    - name: AKS1_RG_NAME
      value: RG-CMFG-$(AZENV)-FICUS-AKS1
    - name: AKS2_NAME
      value: AKS-$(AZENV)-FICUS-2
    - name: AKS2_RG_NAME
      value: RG-CMFG-$(AZENV)-FICUS-AKS2
    - name: MI_TENANT_ID
      value: a00452fd-8469-409e-91a8-bb7a008e2da0
    ## COMMON
    - name: AksServiceAccountName
      value: aks-service-account
    - name: ApiServicesBaseUrl
      value: /ficusapi
    - name: ApiServicesInsuranceAppUrl
      value: $(ApiServicesBaseUrl)/insurance-app-service
    - name: ApiServicesPaymentsUrl
      value: $(ApiServicesBaseUrl)/payments-service
    - name: ApiServicesPaymentsV1Url
      value: $(ApiServicesPaymentsUrl)/v1
    - name: ApiServicesInsuranceProviderAdapterUrl
      value: $(ApiservicesBaseurl)/insurance-provider-adapter-service
    - name: ApiServicesLoanMgmtUrl
      value: $(ApiServicesBaseUrl)/loan-management-service
    - name: ApiServicesLoanMgmtV1Url
      value: $(ApiServicesLoanMgmtUrl)/v1
    - name: ApiServicesProductMgmtUrl
      value: $(ApiServicesBaseUrl)/product-management-service
    - name: ApiServicesProductMgmtV1Url
      value: $(ApiServicesProductMgmtUrl)/v1
    - name: ApiServicesTenantUrl
      value: $(ApiServicesBaseUrl)/tenant-service
    - name: ApiServicesTenantV1Url
      value: $(ApiServicesTenantUrl)/v1
    - name: ApiServicesTokenizationUrl
      value: $(ApiServicesBaseUrl)/tokenization-service
    - name: ApiServicesTokenizationV1Url
      value: $(ApiServicesTokenizationUrl)/v1
    - name: ApiServicesTokenMgmtUrl
      value: $(ApiServicesBaseUrl)/token-management-service
    - name: ApiServicesTokenMgmtV1Url
      value: $(ApiServicesTokenMgmtUrl)/v1
    - name: ApiServicesUspsUrl
      value: $(ApiServicesBaseUrl)/usps-service
    - name: ApiServicesUspsV1Url
      value: $(ApiServicesUspsUrl)/v1
    - name: CheckDeploymentTimeout
      value: 600s
    - name: ConnectionStringAdmin
      value: Server=tcp:$(DbServershortName),1433;Initial Catalog=$(DbName);Persist Security Info=False;MultipleActiveResultSets=False;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;
    - name: CreateScriptName
      value: 1000_create.sql
    - name: DbNameInsuranceApp
      value: ficus_insurance_apps
    - name: EventHubEndpoint
      value: $(EventHubNamespace).servicebus.windows.net
    - name: EventHubNameEntityState
      value: entity-state-eventhub
    - name: ISSUER
      value: $(BaseAppGateUrl)$(ApiServicesTokenMgmtV1Url)
    - name: LivenessProbeInitialDelaySeconds
      value: 30
    - name: LivenessProbePeriodSeconds
      value: 30
    - name: ReadinessProbeInitialDelaySeconds
      value: 30
    - name: ReadinessProbePeriodSeconds
      value: 120
    - name: ReadinessProbeTimeoutSeconds
      value: 15
    - name: ServiceBusTopicEntityState
      value: entity-state-topic
    - name: StorageContainerNameTenantDbScripts
      value: tenantdbschemascripts
    - name: TeamSWebhookUrl
      >>]>>; "https://defaulta00452fd8469409e91a8bb7a008e2d.aO.environment.api.powerplatform.com:443/powerautomate/automations/direct/workflows/7242e311c66b40659865e200cb1260c3/triggers/manual/paths/invoke?api-version=1&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=cFR6CSVzsxft4vD81SHVeeJW_Dzxx7GHmmvof9j613w"
    - name: ForceVsigOnAgentResume
      value: true
    - name: TenantCreateScriptName
      value: 5000_create.sql
    - name: TenantUpdateScriptName
      value: 5000_update.sql
    - name: TokenManagementServiceUrlInternal
      value: http://token-management-serviceS(ApiServicesTokenMgmtV1Url)
    - name: TokenManagementServiceUrl
      value: $(TokenManagementServiceUrlInternal)
    - name: UpdateScriptName
      value: 1000_update.sql
    - name: EntApimOidcTokenBasePath
      value: /openid-connect-authorization/token/V1/as/token.oauth2

```
<!-- CODESCAN_FILE_END -->

---

### 36. `InsuranceApp/pipelines/adHocSQL.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/adHocSQL.yml" type=".yml" size="2026" lines="61" chars="2026" startLine="8089" endLine="8153" -->
```yaml
trigger: none
pool:
  vmImage: 'ubuntu-latest'

resources:
  repositories:
    - repository: self

parameters:
- name: FileName
  displayName: FileName
  type: string

variables:
  - name: FolderName
    value: 'database/adhoc'
  - name : DBArtifactName
    value : AdhocSQLScript

stages:
  - stage: Build
    displayName: Rename Adhoc file
    jobs:
      - job: RenameAdhocFile
        steps:
        - checkout: self
        - task: Bash@3
          displayName: Rename $(FolderName)/${{ parameters.FileName }} to Adhoc.sql
          inputs:
            targetType: 'inline'
            script: 1
              # Use the 'mv' command to move/rename the file
              mv $(System.DefaultWorkingDirectory)/$(FolderName)/${{ parameters.FileName }} $(Build.ArtifactStagingDirectory)/Adhoc.sql
        - task: PublishBuildArtifacts@1
          displayName: 'Publish Artifact: drop'
          inputs:
            PathtoPublish: '$(Build.ArtifactStagingDirectory)'
            artifactName: $(DBArtifactName)
  - template: templates/stages/stageAdHoc.yml
    parameters:
      environment: dev
      azureEnvironment: 'Ficus eApp Dev'
      releaseAgentPool:  Release-FICUS-AZ-NP
      variableTemplate: ../variables/dev.yaml
      artifactName: $(DBArtifactName)
  - template: templates/stages/stageAdHoc.yml
    parameters:
      environment: demo
      azureEnvironment: 'Ficus eApp Demo'
      releaseAgentPool:  Release-FICUS-AZ-NP
      variableTemplate: ../variables/demo.yaml
      artifactName: $(DBArtifactName)
  - template: templates/stages/stageAdHoc.yml
    parameters:
      environment: prod
      azureEnvironment: 'Ficus eApp Prod'
      releaseAgentPool: Release-FICUS-AZ-P
      variableTemplate: ../variables/prod.yaml
      artifactName: $(DBArtifactName)
      submitRFC: true
      stageCondition: or(startsWith(variables['Build.SourceBranch'], 'refs/heads/release/').startsWith(variables['Build.SourceBranch'], 'refs/heads/hotfix/'), eq(variables['Build.SourceBranch'], 'refs/heads/main'))
```
<!-- CODESCAN_FILE_END -->

---

### 37. `InsuranceApp/pipelines/buildAndRelease.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/buildAndRelease.yml" type=".yml" size="1864" lines="52" chars="1864" startLine="8159" endLine="8214" -->
```yaml
trigger:
    branches:
        include:
            - develop
            - release/*

resources:
    repositories:
        - repository: FicusEapp-UIAutomation # The name used to reference this repository in thecheckout step
          type: git
          name: FicusEapp-UIAutomation

parameters:
    - name: releaseToE01
      displayName: Release Demo to IPA E01
      type: boolean
      default: false

stages:
    - template: templates/stages/stageBuild.yml
    - template: templates/stages/stageRelease.yml
      parameters:
          environment: dev
          azureEnvironment: 'Ficus eApp Dev'
          releaseAgentPool:  Release-FICUS-AZ-NP
          variableTemplate: ../variables/dev.yaml
          runSmokeValidation: false
          uploadOpenAPIDoc: true
    - template: templates/stages/stageRelease.yml
      parameters:
          ${{ if eq(parameters.releaseToE01, true) 1}:
              environment: e01
              variableTemplate: ../variables/e01.yaml
          $+f else ++:
              environment: demo
              variableTemplate: ../variables/demo.yaml
          azureEnvironment: 'Ficus eApp Demo'
          releaseAgentPool:  Release-FICUS-AZ-NP
          testAgentPool: Build-vmptfsp06-Shared
          runSmokeValidation: true
          uploadOpenAPIDoc: true
    - template: templates/stages/stageRelease.yml
      parameters:
          environment: prod
          azureEnvironment: 'Ficus eApp Prod'
          releaseAgentPool: Release-FICUS-AZ-P
          hostedAgentPool: ubuntu-latest
          variableTemplate: ../variables/prod.yaml
          promoteDockerImage: true
          submitRFC: true
          stageCondition: or(startsWith(variables['Build.SourceBranch'], 'refs/heads/release/').startsWith(variables['Build.SourceBranch'], 'refs/heads/hotfix/'), eq(variables['Build.SourceBranch'], 'refs/heads/main'))

```
<!-- CODESCAN_FILE_END -->

---

### 38. `InsuranceApp/pipelines/securityAndQuality.yml`

<!-- CODESCAN_FILE_START path="InsuranceApp/pipelines/securityAndQuality.yml" type=".yml" size="7893" lines="141" chars="7893" startLine="8220" endLine="8364" -->
```yaml
trigger: none
pr:
    branches:
        include:
            - develop
            - release/*
            - impact
schedules:
    - cron: '0 1 ＊ * 0`
      displayName: Weekly Security And Quality Gate
      branches:
          include:
              ` >>)>
      always: true
    - cron: '0 2 * ＊ 2-5`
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
      default: false
    - name: isVeracodeScan
      displayName: Execute Veracode Scan
      type: boolean
      default: true

stages:
    - template: templates/stages/stageBuild.yml
      parameters:
          isSonarCloudScan: ${{ parameters.isSonarCloudScan }}
          buildAndPublishContainer: false
    - $tf if eq(parameters.isVeracodeScan, true) }}:
          - stage: VeracodeScan
            lockBehavior: sequential
            pool:
                vmImage: windows-latest
            variables:
                system.debug: false
            jobs:
                - deployment: Veracode
                  displayName: Veracode Upload and Scan
                  environment: 'InsuranceApp Veracode Sandbox Scan'
                  strategy:
                      runOnce:
                          deploy:
                              steps:
                                  - checkout: self
                                  - task: CopyFiles@2
                                    $(Build.ArtifactstagingDirectory)/drosplayName:copy Files to
                                    inputs:
                                        SourceFolder: src
                                        Contents: I
                                            **/*,*
                                            |**/__test__/*,*
                                            |**/__tests__/*,*
                                            !**/__mock__/*,*
                                            !**/*.test,*
                                            !**/*tests.*
                                        TargetFolder: '$(Build.ArtifactStagingDirectory)/drop'
                                  - task: CopyFiles@2
                                    $(BuildArtifactstagingDirectory)drsplayame:copy packagejson to
                                    inputs:
                                        Contents: I
                                            package-lock.json
                                            package.json
                                            yarn.lock
                                        TargetFolder: '$(Build.ArtifactStagingDirectory)/drop'
                                    condition: succeeded()
                                  - task: ArchiveFiles@2
                                    displayName: 'Archive $(Build.ArtifactStagingDirectory)/drop'
                                    inputs:
                                        rootFolderOrFile: '$(Build.ArtifactStagingDirectory)/drop'
                                        includeRootFolder: false
                                        archiveFile: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                    condition: succeeded()
                                  - task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
                                    displayName: 'Upload and scan: PR check develop/impact/feature branch'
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
                                    condition: and(succeeded().or(eq(variables['System.PullRequest.TargetBranch'l, 'refs/heads/develop'), eq(variables['System.PullRequest.TargetBranch'], 'refs/heads/impact'), startsWith(variables["Build.SourceBranch'], 'refs/heads/feature/')))
                                    timeoutInMinutes: 360
                                  - task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
                                    displayName: 'Upload and scan: PR check Release'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        filepath: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                        optargs: '-teams DLX'
                                        failBuildifUploadAndScanBuildStepFails: true
                                        importResults: true
                                        failBuildOnPolicyFail: true
                                        maximumWaitTime: 360
                                    condition: and(succeeded().eq(variables['System.PullRequest.TargetBranch'], 'refs/heads/main'))
                                    timeoutInMinutes: 360
                                    retryCountOnTaskFailure: 3
                                  - task: Veracode.veracode-vsts-build-extension.veracode-scanner-task.Veracode@3
                                    displayName: 'Upload and scan: main branches check'
                                    inputs:
                                        AnalysisService: 'Veracode-AllTeams-CXU'
                                        veracodeAppProfile: '$(Build.Repository.Name)'
                                        filepath: '$(Build.ArtifactStagingDirectory)/drop.zip'
                                        optargs: '-teams DLX'
                                        failBuildifUploadAndScanBuildStepFails: true
                                        importResults: true
                                        failBuildOnPolicyFail: true
                                        maximumWaitTime: 360
                                    condition: and(succeeded().eq(variables['Build.SourceBranch'], 'refs/heads/main'))
                                    timeoutInMinutes: 360
                                    retryCountOnTaskFailure: 3
                  # Commented out for now until the iteration can be figured out.
                  # - task: Veracode Flaw Importer@3
                  # displayName: 'Import flaws into backlog'
                  ＃   inputs:
                  ＃     AnalysisService: 'Veracode-AllTeams-CXU'
                  ＃     veracodeAppProfile: '$(Build.Repository.Name)'
                  ＃     scanType: 'Dynamic and Static Analysis'
                  ＃     importType: 'All Unmitigated Flaws Violating Policy'
                  ＃     workItemType: 'Bug'
                  ＃     area: 'CXU\Product\Product - Chimera'
                  ＃     overwriteAreaPathInWorkItemsOnImport: true
                  ＃     iterationPath: '@CurrentIteration'
                  ＃     overwriteIterationPath: true
                  ＃     flawImportLimit: '1000'
                  ＃   condition: and(succeeded(), eq(variables['Build.SourceBranch'].'refs/heads/main'))

```
<!-- CODESCAN_FILE_END -->
