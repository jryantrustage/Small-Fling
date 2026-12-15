/* istanbul ignore file */
/* eslint-disable class-methods-use-this, no-param-reassign */
import { dlxConnectionPool, logger, setTenantSchemawithstring } from 'cmfg-dlx-common';
import * as Tedious from 'tedious';
import { Base64 } from 'js-base64';
import moment from 'moment';
import { InsuranceApplication } from '../models/InsuranceApp.js';
import type { LogData } from '../models/LogData.js';
import { insuranceApputils } from '../utils/InsuranceApputils.js';
import { extractTokenSubsFromTemplateSpec } from '../utils/TemplateTokenUtils.js';
import type { InsuranceAppstate } from '../models/InsuranceAppstates.js';

class InsuranceApplicationRepo
    // get a Insurance Application record from a Insurance Application Template
// (used when creating a new Insurance Application based on a Insurance Application Template created for a specific Insurance Form)
    public getInsuranceAppFromTemplateAsync = async (
        corrId: string,
        schema: string.
        insuranceFormId: string,
        tenantId: string,
        logData: LogData = {}
    ): Promise<InsuranceApplication | undefined> => {
        return new Promise<InsuranceApplication>((resolve, reject) =>
            const recSet = [];

            dlxConnectionPool().acquire((err, connection) =>
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        tenantId,
                        schema,
                        insuranceFormId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                           .logData,
                    });
                    reject(err):
                    return;
                }

                const readQuery = setTenantSchemawithstring(
                    schema,
SELECT ToP 1 t.Insurance_App_Template_ID, t.Insurance_App_Data_Values, t.Progress_JsoN, ' +
                           t.Sections_Count, t.Sections_Required, t.Segments_Count,
                           t.Insurance_Form_Specification_JsoN, f.Form_Name, f.Form_Version, ' +
                           p.Product_ID, p.Product_Name, p.Product_Version, ' +
                           p.Product_Category, p.Product_Type, p.Product_SubType, ' +
                           p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration ' +
: FROM tenant-schema.Insurance_Application_Template_tb t, tenant-schema.Insurance_Form_Reference_tb f, tenant-schema.Product_Reference_tb p ' +
WHERE t.Insurance_Form_ID = f.Insurance_Form_ID AND f.Form_Core_Product_ID = p.Product_ID ' +
" AND f.Tenant_ID = @tenantId AND t.Insurance_Form_ID =@insuranceFormId AND f.Insurance_Form_Record_State = 'Active' " +
                          ORDER BY Create_Date DESC '
                };

                const request = new Tedious.Request(readQuery, async (sqlErr, rc, _) => {
logger.debug(`Insurance App Template Count: ${rc}`, { correlationId: corrId, ...logData );
                    if(sqlErr)
                        logger.exception('ERRoR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            sqlQuery: readQuery.
                            tenantId,
                            insuranceFormId,
                            errorCode: 'ERR_SQL_REQUEST',
                               .logData,
                        });
                        reject(sqlErr);
                    }
                });

request.addParameter('insuranceFormId', Tedious.TYPEs.NVarChar, insuranceFormId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

                logger.info('Read Insurance Application Template record for Form',
                    correlationId: corrId,
                    tenantId,
                    schema,
                    insuranceFormId,
                       .logData,
                });

                request.on('row',(columns) => {
                    try {
                        let i = o;
                        const rec = new InsuranceApplication();
                        rec.insuranceForm.formId = insuranceFormId;

                        rec.insuranceAppTemplateId = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.progressJsoN = columns[i++].value;
                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        const specJson: any = columns[i++].value;
rec.tokenSubstitutions = extractTokenSubsFromTemplateSpec(corrId, specJson);

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name = columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;

                        const idleDays = columns[i++].value;
                        rec.idleDays = idleDays != null ? idleDays : O;
                        const expireDays = columns[i++].value;
                        rec.expireDays = expireDays != null ? expireDays : O;

                        recSet.push(rec);
                     } catch(err){
logger.exception('ERRoR - mapping db result to InsuranceApplication()', err,{
                            correlationId: corrId,
                            tenantId,
                            schema,
                            errorCode:'ERR_DB_RESULT_MAPPING',
                              ..logData,
                        });
                        reject(err);
                    }
                });

                request.on('doneProc',(_rc,_more, status,_rows) => {
                    logger.debug(
`Status: ${status}, Found ${recSet.length} Insurance Application Template record in database`,
                        {
                            correlationId: corrId,
                              .logData,
                        }
                    ];
                    if (recSet.length > 1){
                        logger.warn(
`wARN - Found ${recSet.length} Insurance App Template records for Insurance Form ${insuranceFormId}, expect only 1, using most recent`,
                            logData
                        ];
                    }
                    if (recSet.length > 0) {
                        resolve(recSet[o]);
                        return;
                    }
                    resolve(undefined); // record not found
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // create a new Insurance Application record
    public createInsuranceAppAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        memberNumber: string | undefined,
        user: string.
        logData: LogData = {}
    ): Promise<number> => {
        user = user ?? 'TRUSTAGE';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                          ..logData,
                    });
                    reject(err):
                    return;
                }

                const queryStr = setTenantSchemawithstring(
                    schema,
                      INSERT INTO tenant-schema.Insurance_Application_tb ' +
( Insurance_App_ID, Consumer_ID, Consumer_Member_Number, Product_Code, CoBrand_Contract_Number, CoBrand_Display_Name, CU_Contract_Number, Core_Product_ID, Insurance_Form_ID, Insurance_App_Recordstate,' +
External_System, External_Application_ID, External_App_Status, External_App_Substatus, External_Billing_Status, External_Insured_status, External_Underwriting_Status, ' +
                            Insurance_App_Version, Insurance_App_Data_Values,
Sections_Count, Sections_Complete, Sections_Required, Segments_Count, Segments_Complete, Segments_Required, ' +
                            Submitted_Date, Quote_JSoN, Health_Questions_JSoN, ' +
Core_Product_Specification_JsoN, Created_By, Updated_By, Insurance_App_First_Name, Insurance_App_Last_Name, Insurance_App_Hash_Last_Four_ssN, Insurance_App_Encrypted_Last_Four_ssN, a.Insurance_App_Encrypted_ssN, ' +
Traversal_Sequence, Progress_Rule_Results, Create_Date, Last_Updated_Date, Last_Activity_Date, ' +
Redirect_ID, Redirect_Use_Cnt, Redirect_Use_Limit, CoBrand_Tracking_ID, CoBrand_Info_JSON, ' +
Primary_Group_Value, Secondary_Group_Value, App_Source, App_Session_Token, Encrypted_IP_Address)' +
: VALUEs ( @insuranceAppId, @consumerId, @memberNumber, @productCode, @coBrandContractNumber, @coBrandDisplayName, @cuContractNumber, @coreProductId, @insuranceFormId, @recordstate, ' +
: @externalSystem, @externalAppId, @externalAppstatus, @externalAppSubstatus, @externalBillingStatus, @externalInsuredstatus, @externalUnderwritingstatus, ' +
: @insuranceAppVersion, @insuranceAppDataValues, @complete, @progressJSoN, ' +
: @sectionsCount, @sectionsComplete, @sectionsRequired, @segmentsCount, @segmentsComplete, @segmentsRequired, ' +
: @submittedDate, @quoteJsoN, @healthQuestionsJSoN, @productSpec, @user, @user, @insuranceAppFirstName, @insuranceAppLastName,  +
: @insuranceAppHashLastFoursSN, @insuranceAppEncryptedLastFourSsN, @insuranceAppEncryptedssN, @traversalSequence, @progressRuleResults, ' +
                           @createDate, @lastUpdatedDate, @lastActivityDate, ' +
: @redirectId, @redirectUseCnt, @redirectUseLimit, @coBrandTrackingId, @coBrandInfoJSON, ' +
: @primaryGroupValue, @secondaryGroupValue, @source, @sessionToken, @encryptedIpAddress)'
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception(
'ERROR - InsuranceApplicationRepoV2.createInsuranceAppAsync SQL Error',
                            sqlErr,
                            {
                                correlationId: corrId,
                                sqlQuery: queryStr,
                                errorCode: 'ERR_SQL_REQUEST',
                                   .logData,
                            }
                        ];
                        reject(sqlErr);
                    }else {
                        logger.debug(
`InsuranceApplicationRepoV2.createInsuranceAppAsync inserted Row count: ${rowCount}`,
                             logData
                        ];
                        resolve(rowCount);
                    }
                });

request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceApp.insuranceAppId);
request.addParameter('consumerId', Tedious.TYPES.NVarChar, insuranceApp.consumerId);
                request.addParameter('memberNumber', Tedious.TYPES.NVarChar, memberNumber);
request.addParameter('productCode', Tedious.TYPES.NVarChar, insuranceApp.productCode);
                request.addParameter(
                     'coBrandContractNumber',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.coBrandingContractNumber
                };
request.addParameter('coBrandDisplayName', Tedious.TYPES.NVarChar, insuranceApp.coBrandingDisplayName);
                request.addParameter(
                     'cuContractNumber',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.creditUnionContractNumber
                };
request.addParameter('coreProductId', Tedious.TYPES.NVarChar, insuranceApp.coreProduct.productId);
request.addParameter('insuranceFormId', Tedious.TYPES.NVarChar, insuranceApp.insuranceForm.formId);
request.addParameter('recordState', Tedious.TYPES.NVarChar, insuranceApp.recordstate);

request.addParameter('externalSystem', Tedious.TYPES.NVarChar, insuranceApp.externalsystem);
request.addParameter('externalAppId', Tedious.TYPES.NVarChar, insuranceApp.externalAppId);
                request.addParameter('externalAppStatus', Tedious.TYPES.NVarChar,
request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubstatus);
                request.addParameter(
                     'externalBillingstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingstatus
                };
                request.addParameter(
                     'externalInsuredstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredstatus
                };
                request.addParameter(
                     'externalUnderwritingstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingstatus
                };

request.addParameter('insuranceAppVersion', Tedious.TYPES.SmallInt, insuranceApp.insuranceAppVersion);
                request.addParameter(
                     'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                };
                request.addParameter('complete', Tedious.TYPEs.Bit, insuranceApp.complete);
request.addParameter('progressJSoN', Tedious.TYPES.NVarChar, insuranceApp.progressJsoN);

request.addParameter('sectionsCount', Tedious.TYPES.TinyInt, insuranceApp.sectionsCount);
request.addParameter('sectionsComplete', Tedious.TYPES.TinyInt, insuranceApp.sectionsComplete);
request.addParameter('sectionsRequired', Tedious.TYPES.TinyInt, insuranceApp.sectionsRequired);
request.addParameter('segmentsCount', Tedious.TYPES.TinyInt, insuranceApp.segmentsCount);
request.addParameter('segmentsComplete', Tedious.TYPES.TinyInt, insuranceApp.segmentsComplete);
request.addParameter('segmentsRequired', Tedious.TYPES.TinyInt, insuranceApp.segmentsRequired);

request.addParameter('submittedDate', Tedious.TYPES.NVarChar, insuranceApp.submittedDate);
request.addParameter('quoteJSON', Tedious.TYPES.NVarChar, insuranceApp.quoteJSON);
request.addParameter('healthQuestionsJSON', Tedious.TYPES.NVarChar, insuranceApp.healthQuestionsJsoN);

request.addParameter('productSpec', Tedious.TYPES.NVarChar, insuranceApp.coreProductSpecificationJsoN);
                request.addParameter('user', Tedious.TYPES.NVarChar, user);

                request.addParameter(
                     'insuranceAppFirstName',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppFirstName
                ); // Not set currently. Set later, if needed
request.addParameter('insuranceAppLastName', Tedious.TYPES.NVarChar, insuranceApp.insuranceAppLastName); // Not set currently. Set later, if needed
                request.addParameter(
                     'insuranceAppHashLastFourSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppHashLastFourssN
                };
                request.addParameter(
                     'insuranceAppEncryptedLastFoursSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedLastFourssN
                };
                request.addParameter(
                     'insuranceAppEncryptedssN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedssN
                };

request.addParameter('lastActivityDate', Tedious.TYPES.DateTime2, insuranceApp.lastActivityDate);
request.addParameter('redirectId', Tedious.TYPES.NVarChar, insuranceApp.redirectId);
request.addParameter('redirectUseCnt', Tedious.TYPES.Int, insuranceApp.redirectUseCnt);
request.addParameter('redirectUseLimit', Tedious.TYPES.Int, insuranceApp.redirectUseLimit);
request.addParameter('coBrandTrackingId', Tedious.TYPES.NVarChar, insuranceApp.coBrandingTrackingId);
request.addParameter('coBrandInfoJSON', Tedious.TYPES.NVarChar, insuranceApp.coBrandingInfoJSON);

request.addParameter('primaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.primaryGroupValue);
request.addParameter('secondaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.secondaryGroupValue);

                request.addParameter('source', Tedious.TYPEs.NVarChar, insuranceApp.source);
request.addParameter('sessionToken', Tedious.TYPES.NVarChar, insuranceApp.sessionToken);
request.addParameter('encryptedIpAddress', Tedious.TYPES.NVarChar, insuranceApp.encryptedIpAddress);

                if(
(!insuranceApp.traversalSequence || insuranceApp.traversalSequence.length=== 0)&&
                    insuranceApp.segments &&
                    insuranceApp.segments.length > 0
                } {
const firstSegment = insuranceApp.segments.find((segment) =>!segment.hidden);
insuranceApp.traversalsequence =['(${firstSegment.sectionNumber},${firstSegment.segmentNumber})];
                }

                request.addParameter(
                     'traversalSequence',
                    Tedious.TYPES.NVarChar,
                    JSON.stringify(insuranceApp.traversalSequence)
                };
request.addParameter('progressRuleResults', Tedious.TYPES.NVarChar, Base64.encode('[]'));

request.addParameter('createDate', Tedious.TYPES.DateTime2, insuranceApp.createdDate);
request.addParameter('lastUpdatedDate', Tedious.TYPES.DateTime2, insuranceApp.lastUpdatedDate);

                logger.info('Insert Insurance Application', {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Read a full Insurance Application record
    public getConsumerInsuranceAppAsync = async (
        corrId: string,
        schema: string.
        insuranceAppId: string,
        tenantId: string,
        logData: Record<string, unknown> = {}
    ): Promise<InsuranceApplication | undefined> => {
        return new Promise<InsuranceApplication>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        tenantId,
                        schema,
                        insuranceAppId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                           .logData,
                    });
                    reject(err):
                    return;
                }

                const query = 'SELECT
a.Consumer_ID, a.Consumer_Member_Number, a.Core_Product_ID, a.Insurance_Form_ID, a.Insurance_App_Recordstate, a.Product_Code, a.App_Session_Token, a.Encrypted_IP_Address,
a.External_System, a.External_Application_ID, a.External_App_Status, a.External_App_Substatus, a.External_Billing_Status, a.External_Insured_Status, a.External_Underwriting_status,
a.Insurance_App_Version, a.Insurance_App_Data_Values, a.Indicator_Complete, a.Progress_JSoN,
a.Sections_Count, a.Sections_Complete, a.Sections_Required, a.Segments_Count, a.Segments_Complete, a.Segments_Required,
a.Submitted_Date, a.Quote_JSON, a.Health_Questions_JSoN, a.Core_Product_Specification_JsoN, a.CoBrand_Contract_Number, a.CoBrand_Display_Name,a.Cu_Contract_Number, a.App_Source,
a.Insurance_App_First_Name, a.Insurance_App_Last_Name, a.Insurance_App_Hash_Last_Four_ssN, a.Insurance_App_Encrypted_Last_Four_ssN, a.Insurance_App_Encrypted_ssN,
        f.Form_Name, f.Form_Version, f.Form_Template_Type,
        p.Product_ID, p.Product_Name, p.Product_Version,
p.Product_Category, p.Product_Type, p.Product_SubType, p.Product_Template_ID, p.Tenant_ID,
        p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration,
        a.Last_Updated_Date, a.Create_Date, a.Submit_Count,
        a.Traversal_Sequence, a.Progress_Rule_Results,
        a.Primary_Group_Value, a.Secondary_Group_Value,
a.Redirect_ID, a.Redirect_Use_Cnt, a.Redirect_Use_Limit, a.CoBrand_Tracking_ID, a.CoBrand_Info_JSoN, a.Result_Code,
        t.Insurance_Form_Specification_JsoN, t.Insurance_App_Template_Data_Values
        FROM tenant-schema.Insurance_Application_tb a
JoIN tenant-schema.Insurance_Form_Reference_tb f on a.Insurance_Form_ID = f.Insurance_Form_ID
        JoIN tenant-schema.Product_Reference_tb p on p.Product_ID = a.Core_Product_ID
        OUTER APPLY
        [
          SELECT ToP 1 Insurance_Form_Specification_JSoN, Insurance_App_Data_Values as
          FROM tenant-schema.Insurance_Application_Template_tb t
          where t.Insurance_Form_ID = a.Insurance_Form_ID
          ORDER BY t.Create_Date DESC
        )t
        WHERE
          a.Insurance_App_ID = @insuranceAppId
        `;

                const readQuery = setTenantSchemawithstring(schema, query);

                const request = new Tedious.Request(readQuery, async (sqlErr, rc, _) => {
                    if(sqlErr)
logger.exception('ERRoR - getConsumerInsuranceAppAsync SQL Error', sqlErr,{
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: readQuery,
                            tenantId,
                            insuranceAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                               logData,
                        });
logger.info('getConsumerInsuranceAppAsync sql error query', { corrId, query, ...logData });
                        reject(sqlErr);
                        return;
                    }
                    logger.debug(`Insurance App Count: ${rc}`, { correlationId: corrId );
                });

                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceAppId);
                          request.addParameter("tenantId", Tedious.TYPES.NVarChar, tenantId);

                logger.info('Read Insurance Application record for: ${insuranceAppIdy', {
                    correlationId: corrId,
                    insuranceAppId,
                       .logData,
                });

                request.on('row',(columns)=> {
                    try {
                        let i = o;
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = insuranceAppId;

                        rec.consumerId = columns[i++].value;
                        rec.memberNumber = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.insuranceForm.formId = columns[i++].value;
                        rec.recordstate = columns[i++].value;
                        rec.productCode = columns[i++].value;
                        rec.sessionToken = columns[i++].value;
                        rec.encryptedIpAddress = columns[i++].value;

                        rec.externalsystem = columns[i++].value;
                        rec.externalAppId = columns[i++].value;
                        rec.externalAppstatus = columns[i++].value;
                        rec.externalAppSubstatus = columns[i++].value;
                        rec.externalBillingstatus = columns[i++].value;
                        rec.externalInsuredstatus = columns[i++].value;
                        rec.externalUnderwritingstatus = columns[i++].value;

                        rec.insuranceAppVersion = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.complete = columns[i++].value > ;
                        rec.progressJsoN = columns[i++].value;

                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsComplete = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsComplete = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        rec.submittedDate = columns[i++].value;
                        rec.quoteJSoN = columns[i++].value;
                        rec.healthQuestionsJsoN = columns[i++].value;
                        rec.coreProductSpecificationJsoN = columns[i++].value;

                        rec.coBrandingContractNumber = columns[i++].value;
                        rec.coBrandingDisplayName = columns[i++].value;
                        rec.creditUnionContractNumber = columns[i++].value;
                        rec.source = columns[i++].value;

                        rec.insuranceAppFirstName = columns[i++].value;
                        rec.insuranceAppLastName = columns[i++].value;

                        rec.insuranceAppHashLastFourssN = columns[i++].value;
                        rec.insuranceAppEncryptedLastFourssN = columns[i++].value;
                        rec.insuranceAppEncryptedssN = columns[i++].value;

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.insuranceForm.formTemplateType = columns[i++].value;

                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name = columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;
                        rec.coreProduct.productTemplateId = columns[i++].value;
                        rec.coreProduct.tenantId = columns[i++].value;

                        rec.idleDays = columns[i++].value;
                        rec.expireDays = columns[i++].value;

                        rec.lastUpdated = columns[i++].value;
                        rec.lastUpdatedDate = rec.lastUpdated;
                        rec.createdDate = columns[i++].value;

                        rec.submitCount = columns[i++].value;

                        const traversalSequence = columns[i++].value;
rec.traversalSequence = traversalSequence ? JSON.parse(traversalSequence) : [];

rec.customRulesCache = insuranceApputils.customRuleResultsFromString(columns[i++].Value);

                        rec.primaryGroupValue = columns[i++].value;
                        rec.secondaryGroupValue = columns[i++].value;

                        rec.redirectId = columns[i++].value;
                        rec.redirectUseCnt = columns[i++].value;
                        rec.redirectUseLimit = columns[i++].value;
                        rec.coBrandingTrackingId = columns[i++].value;
                        rec.coBrandingInfoJSoN = columns[i++].value;
                        rec.resultCode = columns[i++].value;

                        const insuranceFormSpecificationJson = columns[i++].value;
                        rec.formstructureVersion = insuranceFormSpecificationJson
? (JSON.parse(insuranceFormSpecificationJson)?.formstructureVersion
                             :0;

                        rec.insuranceAppTemplateDataValues = columns[i++].value;

                        recSet.push(rec);
                    catch(err){
                        logger.exception('ERRoR - Read App Field Mapping Error', err,
                            correlationId: corrId,
                            errorMsg: err.message,
                            tenantId,
                            schema,
                            insuranceAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err):
                    }
                });

                request.on('doneProc',(_rc,_more, status,_rows) => {
                    logger.debug('Status: ${status}, Found ${recSet.length} Insurance
                        correlationId: corrId,
                    });
                    if (recSet.length === 1) {
                        resolve(recSet[o]);
                        return;
                    }
                    resolve(undefined); // record not found
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a Insurance Application record
    public updateInsuranceAppAsync = async (
        corrId: string,
        schema: string,
        insuranceApp: InsuranceApplication,
        updatedBy: string.
        now?: string
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err):
                    return;
                }

                logger.debug('Submitted Date', {
                    correlationId: corrId,
                    submittedDate: insuranceApp.submittedDate,
                });

// NoTE, make sure the lastUpdated timestamp has not changed since the record was last read
                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET  +
                           Insurance_App_Recordstate = @recordstate, ' +
                           External_Application_ID = @externalAppId,  +
                           External_App_Status = @externalAppstatus, ' +
                           External_App_Substatus = @externalAppSubstatus, ' +
                           External_Billing_Status = @externalBillingStatus, ' +
                           External_Insured_Status = @externalInsuredstatus, ' +
                           External_Underwriting_Status = @externalUnderwritingstatus, ' +
                           Insurance_App_Data_Values = @insuranceAppDataValues, ' +
                           Quote_JSoN = @quoteJson, ' +
                           Indicator_Complete = @complete, Progress_JSoN = @progressJsoN, ' +
- Sections_Count = @sectionsCount, Sections_Complete =@sectionsComplete, Sections_Required = @sectionsRequired,  +
- Segments_Count = @segmentsCount, Segments_Complete =@segmentsComplete, Segments_Required = @segmentsRequired,  +
                           Submitted_Date = @submittedDate, ' +
                           Updated_By = @user, ' +
、 Submit_Count = @submitCount, ${now != null ? ' Last_Updated_Date =@currTimestamp, ' : ''}${
                            now != null ?  Last_Activity_Date = @currTimestamp, ＇ : --
                           Insurance_App_First_Name = @insuranceAppFirstName, ^ +
                           Insurance_App_Last_Name = @insuranceAppLastName,  +
                           Insurance_App_Hash_Last_Four_SsN = @insuranceAppHashLastFourSsN,  +
Insurance_App_Encrypted_Last_Four_ssN =@insuranceAppEncryptedLastFoursSN, ' +
                           Insurance_App_Encrypted_ssN = @insuranceAppEncryptedssN, ' +
                           Traversal_Sequence = @traversalSequence, ' +
                           Progress_Rule_Results = @progressRuleResults, ' +
                           Primary_Group_Value = @primaryGroupValue, ' +
                           Secondary_Group_Value = @secondaryGroupValue, ${
undefined !== insuranceApp.redirectId ? ' Redirect_ID =@redirectId, - : --
                           Redirect_Use_Cnt = @redirectUseCnt,' +
                           Redirect_Use_Limit = @redirectUseLimit, ' +
                           CoBrand_Tracking_ID = @coBrandTrackingId, ' +
                           CoBrand_Info_JSON = @coBrandInfoJSON,  +
                           Encrypted_IP_Address = @encryptedIpAddress,  +
                           Result_Code = @resultCode ' +
                          wWHERE Insurance_App_ID = @insuranceAppId '
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERRoR - SQL Error', sqlErr, :
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
logger.info(`updateInsuranceAppAsync => Updated Row count: ${rowCount}`,{
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('recordState', Tedious.TYPES.NVarChar,

request.addParameter('externalAppId', Tedious.TYPES.NVarChar, insuranceApp.externalAppId);
request.addParameter('externalAppStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppstatus);
request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubstatus);
                request.addParameter(
                     'externalBillingstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingstatus
                };
                request.addParameter(
                     'externalInsuredstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredstatus
                };
                request.addParameter(
                     'externalUnderwritingstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingstatus
                };

                request.addParameter(
                     'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                };
request.addParameter('quoteJson', Tedious.TYPES.NVarChar, insuranceApp.quoteJSON);

                request.addParameter('complete', Tedious.TYPES.Bit, insuranceApp.complete);
request.addParameter('progressJSON', Tedious.TYPES.NVarChar, insuranceApp.progressJsoN);

request.addParameter('sectionsCount', Tedious.TYPES.TinyInt, insuranceApp.sectionsCount);
request.addParameter('sectionsComplete', Tedious.TYPES.TinyInt, insuranceApp.sectionsComplete);
request.addParameter('sectionsRequired', Tedious.TYPES.TinyInt, insuranceApp.sectionsRequired);
request.addParameter('segmentsCount', Tedious.TYPES.TinyInt, insuranceApp.segmentsCount);
                request.addParameter('segmentsComplete', Tedious.TYPES.TinyInt,
request.addParameter('segmentsRequired', Tedious.TYPES.TinyInt, insuranceApp.segmentsRequired);
request.addParameter('submittedDate', Tedious.TYPES.DateTime2, insuranceApp.submittedDate);
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
request.addParameter('submitCount', Tedious.TYPES.TinyInt, insuranceApp.submitCount);

                if (now != null){
                    request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                }
request.addParameter('lastUpdated', Tedious.TYPES.DateTime2, insuranceApp.lastUpdated);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                request.addParameter(
                     'insuranceAppFirstName',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppFirstName
                };
                request.addParameter('insuranceAppLastName', Tedious.TYPES.NVarChar,

                request.addParameter(
                     'insuranceAppHashLastFourSSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppHashLastFourssN
                };
                request.addParameter(
                     'insuranceAppEncryptedLastFoursSN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedLastFourssN
                };
                request.addParameter(
                     'insuranceAppEncryptedssN',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppEncryptedssN
                };

                request.addParameter(
                     'traversalSequence',
                    Tedious.TYPES.NVarChar,
                    JSON.stringify(insuranceApp.traversalSequence)
                };
                request.addParameter(
                     'progressRuleResults',
                    Tedious.TYPES.NVarChar,
                    insuranceAppUtils.customRuleResultsTostring(insuranceApp.customRulesCache)
                };

request.addParameter('primaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.primaryGroupValue);
request.addParameter('secondaryGroupValue', Tedious.TYPES.NVarChar, insuranceApp.secondaryGroupValue):

                if (undefined !== insuranceApp.redirectId) {
request.addParameter('redirectId', Tedious.TYPES.NVarChar, insuranceApp.redirectId):
                }
request.addParameter('redirectUseCnt', Tedious.TYPES.Int, insuranceApp.redirectUseCnt);
request.addParameter('redirectUseLimit', Tedious.TYPES.Int, insuranceApp.redirectUseLimit);
request.addParameter('coBrandTrackingId', Tedious.TYPES.NVarChar, insuranceApp.coBrandingTrackingId);
                request.addParameter('coBrandInfoJSON', Tedious.TYPES.NVarChar,
request.addParameter('encryptedIpAddress', Tedious.TYPES.NVarChar, insuranceApp.encryptedIpAddress);
request.addParameter('resultCode', Tedious.TYPES.SmallInt, insuranceApp.resultCode);

                logger.info('Update Insurance Application' {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a Insurance Application Result Code
    public updateInsuranceAppResultCodeAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        resultCode: number,
        recordstate: string,
        updatedBy: string
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                // NoTE, make sure the lastUpdated timestamp has not changed since the record
                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET ' +
                           Updated_By = @user,  +
                           Last_Updated_Date = @currTimestamp, ' +
                           Last_Activity_Date = @currTimestamp, ' +
                           Result_Code = @resultCode, ' +
                           Insurance_App_Recordstate = @recordstate ' +
                          WHERE Insurance_App_ID = @insuranceAppId
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    else {
                        logger.info('updateInsuranceAppAsync => Updated Row count:
                            correlationId: corrId,
                            insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter(
                     'currTimestamp',
                    Tedious.TYPES.DateTime2,
                    moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ')
                };
                request.addParameter('resultCode', Tedious.TYPES.SmallInt, resultCode);
                request.addParameter('recordState', Tedious.TYPES.NVarChar, recordState);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('Update Insurance Application Result_Code', {
                    correlationId: corrId,
                    insuranceAppId,
                    resultCode,
                    recordstate,
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a Insurance Application Statuses (and other fields from Life systems)
    public updateInsuranceAppFromLifeAsync = async (
        corrId: string,
        schema: string.
        insuranceApp: InsuranceApplication
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err):
                    return;
                }

                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET  +
                           External_App_Status = @externalAppstatus,  +
                           External_App_Substatus = @externalAppSubstatus, ' +
                           External_Underwriting_Status = @externalUnderwritingstatus, ' +
                           External_Billing_Status = @externalBillingStatus, ' +
                           External_Insured_Status = @externalInsuredstatus, ' +
                           Insurance_App_Data_Values = @insuranceAppDataValues, ' +
                           Result_Code = @resultCode, ' +
                           Insurance_App_Recordstate = @recordstate ' +
                          WHERE Insurance_App_ID = @insuranceAppId '
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    else{
logger.info(`updateInsuranceAppFromLifeAsync => Updated Row count: ${rowCount}`,{
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
request.addParameter('externalAppStatus', Tedious.TYPEs.NVarChar, insuranceApp.externalAppstatus);
request.addParameter('externalAppSubStatus', Tedious.TYPES.NVarChar, insuranceApp.externalAppSubstatus);
                request.addParameter(
                     'externalUnderwritingstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalUnderwritingstatus
                };
                request.addParameter(
                     'externalBillingStatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalBillingstatus
                };
                request.addParameter(
                     'externalInsuredstatus',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.externalInsuredstatus
                };
                request.addParameter(
                     'insuranceAppDataValues',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppDataValues
                };
request.addParameter('resultCode', Tedious.TYPES.SmallInt, insuranceApp.resultCode):
request.addParameter('recordState', Tedious.TYPES.NVarChar, insuranceApp.recordstate);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                logger.info('Update Insurance Application Status from Life Systems', {
                    correlationId: corrId,
                    appId: insuranceApp.insuranceAppId,
                    status: insuranceApp.externalAppstatus,
                    substatus: insuranceApp.externalAppSubstatus,
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update Insurance Application record state
    public updateInsuranceAppstateAsync = async (
        corrId: string,
        schema: string.
        insuranceApp: InsuranceApplication,
        newRecordstate: InsuranceAppstate,
        updatedBy: string,
        now: string = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ')
    ): Promise<number> => {
        if ((insuranceApp.recordstate === newRecordstate) {
            // skip update if the insurance app record is already "Expired"
            return o;
        }

        insuranceApp.recordstate = newRecordstate;

        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

// NoTE, make sure the lastUpdated timestamp has not changed since the record was last read
                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET ' +
                           Insurance_App_Recordstate = '${newRecordstate}',` +
                           Updated_By = @user, ' +
                           Last_Updated_Date = @currTimestamp, ' +
                           Last_Activity_Date = @currTimestamp ' +
WHERE Insurance_App_ID = @insuranceAppId AND Last_Updated_Date=@lastUpdated'
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERRoR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    else {
logger.info(`updateInsuranceAppstateAsync => Updated Row count: ${rowCount}`,{
                            correlationId: corrId,
                            insuranceAppId: insuranceApp.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });

                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter('currTimestamp', Tedious.TYPEs.DateTime2, now);
request.addParameter('lastUpdated', Tedious.TYPES.DateTime2, insuranceApp.lastUpdated);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceApp.insuranceAppId);

                logger.info('Expire Insurance Application', {
                    correlationId: corrId,
                    insuranceAppId: insuranceApp.insuranceAppId,
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Clear all application data and reset to Started state
    // Used when user clicks "Save & Close" and wants to start fresh
    public clearApplicationDataAsync = async (
        corrId: string,
        schema: string.
        insuranceAppId: string,
        templateDataValues: string.
        updatedBy: string,
        now: string = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ')
    ): Promise<number> => {
        updatedBy = updatedBy ?? 'TruStage';

        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET  +
                           Insurance_App_Recordstate = 'In Progress', " +
                           Insurance_App_Data_Values = @insuranceAppDataValues, ' +
                           Indicator_Complete = O, ＇ +
                           Sections_Complete = O, ' +
                           Segments_Complete = O, ' +
                           Progress_JSON = NULL, ' +
                           Traversal_Sequence = NULL, ' +
                           Updated_By = @user, ' +
                           Last_Updated_Date = @currTimestamp, ' +
                           Last_Activity_Date = @currTimestamp ' +
                          WHERE Insurance_App_ID = @insuranceAppId'
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERRoR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    }else {
logger.info(`clearApplicationDataAsync => Updated Row count: ${rowCount}`,{
                            correlationId: corrId,
                            insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });

request.addParameter('insuranceAppDataValues', Tedious.TYPEs.NVarChar, templateDataValues);
                request.addParameter('user', Tedious.TYPES.NVarChar, updatedBy);
                request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('clear Application Data - Resetting to Started state', {
                    correlationId: corrId,
                    insuranceAppId,
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // read full insurance app data using External_Application_ID
// returns complete application details (suitable for direct data retrieval by externalsystem)
    // read insurance app, using the redirect ID
    public getInsuranceAppInfoFromRedirectAsync = async (
        corrId: string,
        schema: string.
        redirectId: string,
        tenantId: string
    ): Promise<InsuranceApplication | undefined> => {
        return new Promise<InsuranceApplication>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        tenantId,
                        schema,
                        redirectId,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const readQuery = 'SELECT
a.Insurance_App_ID, a.Consumer_ID, a.Consumer_Member_Number, a.Core_Product_ID, a.Insurance_Form_ID, a.Insurance_App_Recordstate, a.Product_Code, a.App_Session_Token,
a.External_System, a.External_Application_ID, a.External_App_status, a.External_App_Substatus, a.External_Billing_status, a.External_Insured_Status, a.External_Underwriting_status,
a.Insurance_App_Version, a.Insurance_App_Data_Values, a.Indicator_Complete, a.Progress_JsoN,
a.Sections_Count, a.Sections_Complete, a.Sections_Required, a.Segments_Count, a.Segments_Complete, a.Segments_Required,
a.Submitted_Date, a.Quote_JSON, a.Health_Questions_JSoN, a.Core_Product_Specification_JsoN,
a.Insurance_App_First_Name, a.Insurance_App_Last_Name, a.Insurance_App_Hash_Last_Four_ssN, a.Insurance_App_Encrypted_Last_Four_ssN, a.Insurance_App_Encrypted_ssN,
        f.Form_Name, f.Form_Version, f.Form_Template_Type,
        p.Product_ID, p.Product_Name, p.Product_Version,
p.Product_Category, p.Product_Type, p.Product_SubType, p.Product_Template_ID, p.Tenant_ID,
        p.Product_App_Idle_Duration, p.Product_App_Expiry_Duration,
        a.Last_Updated_Date, a.Create_Date, a.Submit_Count,
        a.Traversal_Sequence, a.Progress_Rule_Results,
        a.Primary_Group_Value, a.Secondary_Group_Value,
        t.Insurance_Form_Specification_JsoN
        FROM tenant-schema.Insurance_Application_tb a
JoIN tenant-schema.Insurance_Form_Reference_tb f on a.Insurance_Form_ID = f.Insurance_Form_ID
        JoIN tenant-schema.Product_Reference_tb p on p.Product_ID = a.Core_Product_ID
        OUTER APPLY
        [
          SELECT TOP 1 Insurance_Form_Specification_JSON
          FROM tenant-schema.Insurance_Application_Template_tb t
          where t.Insurance_Form_ID = a.Insurance_Form_ID
          ORDER BY t.Create_Date DESC
        )t
        WHERE
a.Redirect_ID = @redirectId AND a.Redirect_Use_Cnt <= COALESCE(a.Redirect_Use_Limit, 1)
        `;

                const query = setTenantSchemawithstring(
                    schema,

          BEGIN TRANSACTION

          UPDATE tenant-schema.Insurance_Application_tb
          SET Redirect_Use_Cnt = Redirect_Use_Cnt + 1,
              Redirect_Use_Limit = COALESCE(Redirect_Use_Limit, 1)
WHERE Redirect_ID = @redirectId AND Redirect_Use_Cnt <= COALESCE(Redirect_Use_Limit,

          ${readQuery}

          COMMIT

                };

                const request = new Tedious.Request(query, async (sqlErr, rc, _rows) => {
                    if(sqlErr){
                        logger.exception('ERRoR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: readQuery,
                            tenantId,
                             redirectId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                        return;
                    }
                    logger.debug(`Insurance App Count: ${rc}`, { correlationId: corrId );
                });
                request.addParameter('redirectId',, Tedious.TYPES.NVarChar, redirectId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

logger.info(`Read Insurance Application record for app with redirect ID: ${redirectId}`,{
                    correlationId: corrId,
                    redirectId,
                });

                request.on('row',(columns)=> {
                    try {
                        let i = o;
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[i++].value;

                        rec.consumerId = columns[i++].value;
                        rec.memberNumber = columns[i++].value;
                        rec.coreProduct.productId = columns[i++].value;
                        rec.insuranceForm.formId = columns[i++].value;
                        rec.recordstate = columns[i++].value;
                        rec.productCode = columns[i++].value;
                        rec.sessionToken = columns[i++].value;

                        rec.externalsystem = columns[i++].value;
                        rec.externalAppId = columns[i++].value;
                        rec.externalAppstatus = columns[i++].value;
                        rec.externalAppSubstatus = columns[i++].value;
                        rec.externalBillingstatus = columns[i++].value;
                        rec.externalInsuredstatus = columns[i++].value;
                        rec.externalUnderwritingstatus = columns[i++].value;

                        rec.insuranceAppVersion = columns[i++].value;
                        rec.insuranceAppDataValues = columns[i++].value;
                        rec.complete = columns[i++].value > O;
                        rec.progressJsoN = columns[i++].value;

                        rec.sectionsCount = columns[i++].value;
                        rec.sectionsComplete = columns[i++].value;
                        rec.sectionsRequired = columns[i++].value;
                        rec.segmentsCount = columns[i++].value;
                        rec.segmentsComplete = columns[i++].value;
                        rec.segmentsRequired = columns[i++].value;

                        rec.submittedDate = columns[i++].value;
                        rec.quoteJsoN = columns[i++].value;
                        rec.healthQuestionsJsoN = columns[i++].value;
                        rec.coreProductSpecificationJsoN = columns[i++].value;

                        rec.insuranceAppFirstName = columns[i++].value;
                        rec.insuranceAppLastName = columns[i++].value;

                        rec.insuranceAppHashLastFourssN = columns[i++].value;
                        rec.insuranceAppEncryptedLastFourssN = columns[i++].value;
                        rec.insuranceAppEncryptedssN = columns[i++].value;

                        rec.insuranceForm.formName = columns[i++].value;
                        rec.insuranceForm.formVersion = columns[i++].value;
                        rec.insuranceForm.formTemplateType = columns[i++].Value;

                        rec.coreProduct.productId = columns[i++].value;
                        rec.coreProduct.name = columns[i++].value;
                        rec.coreProduct.version = columns[i++].value;
                        rec.coreProduct.category = columns[i++].value;
                        rec.coreProduct.type = columns[i++].value;
                        rec.coreProduct.subtype = columns[i++].value;
                        rec.coreProduct.productTemplateId = columns[i++].value;
                        rec.coreProduct.tenantId = columns[i++].value;

                        rec.idleDays = columns[i++].value;
                        rec.expireDays = columns[i++].value;

                        rec.lastUpdated = columns[i++].value;
                        rec.lastUpdatedDate = rec.lastUpdated;
                        rec.createdDate = columns[i++].value;

                        rec.submitCount = columns[i++].value;

                        const traversalSequence = columns[i++].value;
rec.traversalSequence = traversalSequence ? JSON.parse(traversalSequence) : [];

rec.customRulesCache = insuranceApputils.customRuleResultsFromString(columns[i++].Value);

                        rec.primaryGroupValue = columns[i++].value;
                        rec.secondaryGroupValue = columns[i++].value;

                        const insuranceFormSpecificationJson = columns[i++].value;
                        rec.formstructureVersion = insuranceFormSpecificationJson
                            ? (JSON.parse(insuranceFormSpecificationJson)?.formstructureVersion
                             :0;

                        recSet.push(rec);
                    } catch (err){
                        logger.exception('ERRoR - Read Redirect App Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            tenantId,
                            schema,
                             redirectId,
                            errorCode:'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err):
                    }
                });

                request.on('requestCompleted', () => {
logger.debug(`Found ${recSet.length} Insurance Application record in database`,{
                        correlationId: corrId,
                    });
                    dlxConnectionPool().release(connection);
                    if (recSet.length === 1) {
                        resolve(recSet[o]);
                        return;
                    }
                    resolve(undefined); // record not found
                });

                connection.execSql(request);
            });
        });
    };

    public getFormIdForCoreProduct = async (
        corrId: string,
        schema: string.
        coreProductId: string,
        tenantId: string,
        logData: LogData = {}
    ): Promise<string | undefined> => {
        return new Promise<string>((resolve, reject) => {
            const recSet = [];

            dlxConnectionPool().acquire((err, connection) =>
                if(err)
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        tenantId,
                        schema,
                        coreProductId,
                        errorCode:'ERR_DB_CONN_FAILED',
                          ..logData.
                    });
                    reject(err):
                    return;
                }

                const readQuery = setTenantSchemawithstring(
                    schema,
                      SELECT TOP 1 Insurance_Form_ID ＇ +
                          FROM tenant-schema.Insurance_Form_Reference_tb ' +
                          WHERE Form_Core_Product_ID = @coreProductId ' +
" AND Tenant_ID = @tenantId AND Insurance_Form_Record_State = 'Active' "+"+
                          ORDER BY Form_Version DESC '
                };

                const request = new Tedious.Request(readQuery, async (sqlErr, rc,_) => {
                    logger.debug(`Form Count: ${rc}`, { correlationId: corrId, ...logData });
                    if(sqlErr)
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            sqlQuery: readQuery,
                            tenantId,
                            coreProductId,
                            errorCode: 'ERR_SQL_REQUEST',
                               .logData,
                        });
                        reject(sqlErr);
                    }
                });

                request.addParameter('coreProductId', Tedious.TYPES.NVarChar, coreProductId);
                request.addParameter('tenantId', Tedious.TYPES.NVarChar, tenantId);

                logger.info('Read Form record for Core Product',
                    correlationId: corrId,
                    tenantId,
                    schema,
                    coreProductId,
                       .logData,
                });

                request.on('row',(columns) => {
                    try {
                        const formId = columns[o].value;
                        recSet.push(formId);
                    catch(err){
                        logger.exception('ERRoR - Error mapping db result to formId', err, {
                            correlationId: corrId,
                            tenantId,
                            schema,
                            errorCode:'ERR_DB_RESULT_MAPPING',
                              ..logData,
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc,_more, status,_rows) => {
logger.debug(`Status: ${status}, Found ${recSet.length} Form record in database`,{
                        correlationId: corrId,
                          .logData,
                    });
                    if (recSet.length > 1){
                        logger.warn(
`wARN - Found ${recSet.length} active Form records for Core Product${coreProductId}, expect only 1, using most recent`,
                            logData
                        ];
                    }
                    if (recSet.length > 0) {
                        resolve(recSet[o]):
                        return;
                    }
                    resolve(undefined); // record not found
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Get insurance app by External_Application_ID (CAs ID)
    public getInsuranceAppByExternalIdAsync = async (
        corrId: string,
        schema: string.
        externalAppId: string
    ): Promise<InsuranceApplication | undefined> => {
        return new Promise<InsuranceApplication>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        externalAppId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err):
                    return;
                }

                const query = setTenantSchemawithstring(
                    schema,
'SELECT TOP 1 a.Insurance_App_ID, a.Redirect_ID, a.CoBrand_Contract_Number, a.Insurance_App_Recordstate
                    FROM tenant-schema.Insurance_Application_tb a
                    WHERE a.External_Application_ID = @externalAppId'
                };

                const request = new Tedious.Request(query, async (sqlErr) => {
                    if(sqlErr){
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            schema,
                            externalAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    }
                });
                request.addParameter('externalAppId', Tedious.TYPES.NVarChar, externalAppId);

                request.on('row',(columns)=> {
                    try {
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[o].value;
                        rec.redirectId = columns[1].value;
                        rec.cobrandContractNumber = columns[2].value;
                        rec.recordstate = columns[3].value;
                        recSet.push(rec);
                    catch(err){
                        logger.exception('ERRoR - Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema,
                            externalAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc',() => {
logger.debug('getInsuranceAppByExternalIdAsync: Found ${recSet.length) app(s),{
                        correlationId: corrId,
                        externalAppId,
                    });
                    resolve(recSet.length === 1 ? recSet[o] : undefined);
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Get multiple insurance apps by External_Application_IDs (CAs IDs)
    public getInsuranceAppsByExternalIdsAsync = async (
        corrId: string,
        schema: string.
        externalAppIds: string[]
    ): Promise<InsuranceApplication[]> => {
        return new Promise<InsuranceApplication[j>((resolve, reject) => {
            if (!externalAppIds || externalAppIds.length === ) {
                resolve([]);
                return;
            }

            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        externalAppIds,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

const placeholders = externalAppIds.map((_, idx) =>`@externalAppId${idx}').join(',');
                const query = setTenantSchemawithstring(
                    schema,
'SELECT a.Insurance_App_ID, a.External_Application_ID, a.Redirect_ID, a.CoBrand_Contract_Number, a.Insurance_App_Recordstate
                    FROM tenant-schema.Insurance_Application_tb a
                    WHERE a.External_Application_ID IN ((${placeholders})'
                };

                const request = new Tedious.Request(query, async (sqlErr) => {
                    if(sqlErr)
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            schema,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    }
                });

                externalAppIds.forEach((id, idx) => {
                    request.addParameter(`externalAppId${idx}`, Tedious.TYPES.NVarChar, id);
                });

                request.on('row',(columns)=> {
                    try {
                        const rec = new InsuranceApplication();
                        rec.insuranceAppId = columns[o].value;
                        rec.externalAppId = columns[1].value;
                        rec.redirectId = columns[2].value;
                        rec.cobrandContractNumber = columns[3].value;
                        rec.recordstate = columns[4].value;
                        recSet.push(rec);
                    catch(err){
                        logger.exception('ERRoR - Field Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc',() => {
logger.debug('getInsuranceAppsByExternalIdsAsync: Found ${recSet.length) app(s),{
                        correlationId: corrId,
                        appCount: externalAppIds.length,
                    });
                    resolve(recSet):
                });

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // Refresh redirect ID by generating a new one and resetting the use counter
// This is called when a partner queries for an app via external ID - they get a freshsingle-use URL
    public refreshRedirectIdAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string,
        newRedirectId: string
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

const redirectUseLimit = Number.parseInt(process.env.REDIRECT_URL_MAX_USES ??*1', 10);
                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_tb SET ' +
                           Redirect_ID = @newRedirectId, ' +
                           Redirect_Use_Cnt = O,  +
                           Redirect_Use_Limit = @redirectUseLimit ' +
                          WHERE Insurance_App_ID = @insuranceAppId '
                };

                const request = new Tedious.Request(queryStr, async (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERROR - SQL Error', sqlErr,
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
logger.info(`refreshRedirectIdAsync => Updated Row count: ${rowCount}`,
                            correlationId: corrId,
                            insuranceAppId,
                             redirectUseLimit,
                        });
                        resolve(rowCount);
                    }
                });
                request.addParameter('newRedirectId', Tedious.TYPES.NVarChar, newRedirectId);
                request.addParameter('redirectUseLimit', Tedious.TYPEs.Int, redirectUseLimit);
request.addParameter('insuranceAppId', Tedious.TYPES.UniqueIdentifier, insuranceAppId);

                logger.info('Refresh Insurance Application Redirect ID', t
                    correlationId: corrId,
                    insuranceAppId,
                    newRedirectId,
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };
}

export const insuranceAppRepo = new InsuranceApplicationRepo();
