/* istanbul ignore file */
/* eslint-disable class-methods-use-this */
import { dlxConnectionPool, logger, setTenantSchemawithstring } from 'cmfg-dlx-common';
import moment from 'moment';
import hash from 'object-hash';
import * as Tedious from 'tedious';
import type { InsuranceApplication } from '../models/InsuranceApp.js';
import { InsuranceSegment } from '../models/InsuranceSegment.js';
import type { LogData } from '../models/LogData.js';
import { getuserFromJwt } from '../utils/Authorizationutils.js';
import { replaceSegmentTextTokens } from '../utils/TemplateTokenUtils.js';

const CREDIT_UNION_TOKEN = /\[Credit Union\J/gi; // must be a regex, and have "g" on the end,to replace all occurrences

class InsuranceSegmentRepo {
    // get a list of all segments for a Insurance Application Template
    public getInsuranceSegmentsFromTemplateAsync = async (
        corrId: string,
        schema: string.
        insuranceApp: InsuranceApplication,
        tenantName: string.
        logData: LogData = {}
    ): Promise<InsuranceSegment[]> => {
        return new Promise<InsuranceSegment[j>((resolve, reject) => {
            const recSet = [];
            dlxConnectionPool().acquire((err, connection) => {
                if(err)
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
                      SELECT Section_Number, Segment_Number, Segment_Code, ' +
                           Progress_item_Code, Indicator_Hidden, Indicator_Required,
                           Segment_JSoN, Confirmation_Exposition_JSoN ' +
                          FROM tenant-schema.Insurance_Application_Segment_Template_tb ' +
                          WHERE Insurance_App_Template_ID = @insuranceAppTemplateId  +
                          ORDER BY Section_Number ASC, Segment_Number ASC '
                };

                const request = new Tedious.Request(queryStr, (sqlErr, _rc, _rows) => {
                    if(sqlErr)
                        logger.exception(
'ERROR - InsuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync SQL Error',
                            sqlErr,
                            {
                                correlationId: corrId,
                                errorMsg: sqlErr.message,
                                sqlQuery: queryStr,
                                errorCode: 'ERR_SQL_REQUEST',
                                   logData,
                            }
                        ];
                        reject(sqlErr);
                    }
                });
                request.addParameter(
                     'insuranceAppTemplateId',
                    Tedious.TYPES.NVarChar,
                    insuranceApp.insuranceAppTemplateId
                };

logger.debug('Read list of Insurance Segment Template records for Insurance App Template',{
                    correlationId: corrId,
                    schema,
                    insuranceAppTemplateId: insuranceApp.insuranceAppTemplateId,
                      ..logData,
                });

                request.on('row',(columns) => {
                    try {
                        let i = o;
                        const rec = new InsuranceSegment();

                        rec.insuranceAppId = insuranceApp.insuranceAppId;
                        rec.sectionNumber = columns[i++].value;
                        rec.segmentNumber = columns[i++].value;
                        rec.segmentCode = columns[i++].value;
                        rec.progressItemCode = columns[i++].value;
                        rec.hidden = columns[i++].value > O;
                        rec.required = columns[i++].value > O;
                        rec.completed = columns[i++].value > O;
                        rec.segmentJSON = columns[i++].value;
                        rec.confirmationExpositionJsoN = columns[i++].Value;
                        rec.visited = false;

                        if (tenantName) {
rec.segmentJSON = rec.segmentJSON.replace(CREDIT_UNION_TOKEN, tenantName);
rec.confirmationExpositionJsoN = rec.confirmationExpositionJsoN.replace(
                                CREDIT_UNION_TOKEN,
                                tenantName
                             };
                        }

rec.segmentJSON = replaceSegmentTextTokens(rec.segmentJSON, insuranceApp.tokenSubstitutions);
                        rec.confirmationExpositionJsoN = replaceSegmentTextTokens(
                             rec.confirmationExpositionJsoN,
                            insuranceApp.tokenSubstitutions
                        ];

                        recSet.push(rec);
                    } catch (err){
                        logger.exception(
'ERROR -InsuranceSegmentRepo.getInsuranceSegmentsFromTemplateAsync: error mapping InsuranceSegments',
                            err,
                            {
                                correlationId: corrId,
                                errorMsg: err.message,
                                schema,
                                   .logData,
                            }
                        ];
                        reject(err):
                    }
                });

                request.on('doneProc',(_rc,_more, status,_rows) => {
                    logger.debug(
`Status: ${status}, Returning ${recSet.length} Insurance App Segment records from database`,
                        {
                            correlationId: corrId,
                            schema,
                               .logData,
                        }
                    ];
                    resolve(recSet):
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // read a list of all segments for a Insurance Application
    public getSegmentsForInsuranceAsync = async (
        corrId: string,
        schema: string,
        insuranceAppId: string
    ): Promise<InsuranceSegment[]> => {
        return new Promise<InsuranceSegment[]>((resolve, reject) => {
            const recSet = [];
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
SELECT Segment_ID, Insurance_App_ID, Section_Number, Segment_Number, Segment_Code,' +
Progress_item_Code, Indicator_Hidden, Indicator_Required, Indicator_Completed, Indicator_Visited, ' +
Indicator_Prefilled, Prefill_sources, Segment_JsoN, Confirmation_Exposition_JsoN, Segment_Hash, Last_Updated_Date ' +
                          FROM tenant-schema.Insurance_Application_Segment_tb ' +
                          WHERE Insurance_App_ID = @insuranceAppId ' +
                          ORDER BY Section_Number ASC, Segment_Number ASC '
                };

                const request = new Tedious.Request(queryStr, (sqlErr,_rc, _rows) => {
                    if(sqlErr){
                        logger.exception('ERRoR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    }
                });
                request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceAppId);

logger.debug(`Read list of Insurance Segment records for Insurance App: ${insuranceAppId}`,{
                    correlationId: corrId,
                    schema,
                    insuranceAppId,
                });

                request.on('row',(columns) => {
                    try
                        let i = o;
                        const rec = new InsuranceSegment();
                        rec.segmentId = columns[i++].value;
                        rec.insuranceAppId = columns[i++].value;
                        rec.sectionNumber = columns[i++].value;
                        rec.segmentNumber = columns[i++].value;
                        rec.segmentCode = columns[i++].value;
                        rec.progressItemCode = columns[i++].value;
                        rec.hidden = columns[i++].value > O;
                        rec.required = columns[i++].value > O;
                        rec.completed = columns[i++].value > O;
                        rec.visited = columns[i++].value > O;
                        rec.prefilled = columns[i++].value > O;
                        rec.prefillSources = columns[i++].value;
                        rec.segmentJSON = columns[i++].value;
                        rec.confirmationExpositionJsoN = columns[i++].value;
                        rec.segmentHash = columns[i++].value;
                        rec.lastUpdated = columns[i++].value;
                        recSet.push(rec);
                    } catch(err){
                        logger.exception('ERRoR - Get Segments Mapping Error', err, {
                            correlationId: corrId,
                            errorMsg: err.message,
                            schema,
                            insuranceAppId,
                            errorCode: 'ERR_DB_RESULT_MAPPING',
                        });
                        reject(err);
                    }
                });

                request.on('doneProc', (_rc,_more, status,_rows) => {
                    logger.debug(
`Status: ${status}, Returning ${recSet.length} Insurance App Segment records from database`,
                        {
                            correlationId: corrId,
                            schema,
                            insuranceAppId,
                        }
                    ];
                    resolve(recSet);
                });

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // insert a segment for a Insurance Application
    public insertInsuranceSegmentAsync = async (
        corrId: string,
        schema: string.
        insuranceSegment: InsuranceSegment
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        errorCode:'ERR_DB_CONN_FAILED',
                    });
                    reject(err):
                    return;
                }

                const queryStr = setTenantSchemawithstring(
                    schema,
                      INSERT INTO tenant-schema.Insurance_Application_Segment_tb ' +
( Insurance_App_ID, Section_Number, Segment_Number, Segment_Code, Progress_Item_Code,  +
- Indicator_Hidden, Indicator_Required, Indicator_Completed, Indicator_Visited, ' +
Indicator_Prefilled, Prefill_Sources, Segment_JsoN, Confirmation_Exposition_JsoN, Segment_Hash, Created_By, Updated_By ) ' +
: VALUEs ( @insuranceAppId, @sectionNumber, @segmentNumber, @segmentCode, @progressItemCode, ' +
                            @hidden, @required, @completed, @visited, @prefilled, ' +
:  @prefillSources, @segmentJsoN, @confirmationExpositionJsoN, @segmentHash, @user, @user ) '
                };
                const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                    if(sqlErr){
logger.exception('ERROR -InsuranceSegmentRepo.insertInsuranceSegmentAsync SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId: insuranceSegment.insuranceAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    else {
                        resolve(rowCount);
                    }
                });
request.addParameter('insuranceAppId', Tedious.TYPES.NVarChar, insuranceSegment.insuranceAppId);
request.addParameter('sectionNumber', Tedious.TYPES.TinyInt, insuranceSegment.sectionNumber);
request.addParameter('segmentNumber', Tedious.TYPES.TinyInt, insuranceSegment.segmentNumber);
request.addParameter('segmentCode', Tedious.TYPES.NVarChar, insuranceSegment.segmentCode);
request.addParameter('progressItemCode', Tedious.TYPEs.NVarChar, insuranceSegment.progressItemCode);
                request.addParameter('hidden', Tedious.TYPES.Bit, insuranceSegment.hidden);
                request.addParameter('required', Tedious.TYPEs.Bit, insuranceSegment.required);
request.addParameter('completed', Tedious.TYPES.Bit, insuranceSegment.completed);
                request.addParameter('visited', Tedious.TYPES.Bit, insuranceSegment.visited);
request.addParameter('prefilled', Tedious.TYPES.Bit, insuranceSegment.prefilled);
request.addParameter('prefillSources', Tedious.TYPES.NVarChar, insuranceSegment.prefillSources);
request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insuranceSegment.segmentJsoN);
                request.addParameter(
                     'confirmationExpositionJSoN',
                    Tedious.TYPES.NVarChar,
                    insuranceSegment.confirmationExpositionJsoN
                };
                request.addParameter(
                     'segmentHash',
                    Tedious.TYPES.NVarChar,
                    hash(insuranceSegment, { unorderedArrays: true, unorderedobjects: true })
                };
                request.addParameter('user', Tedious.TYPES.NVarChar, getUserFromJwt());

                request.on('requestCompleted',() => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    // update a segment for a Insurance Application
    public updateInsuranceSegmentAsync = async (
        corrId: string,
        schema: string.
        insuranceSegment: InsuranceSegment,
        segmentHash?: string
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            dlxConnectionPool().acquire((err, connection) => {
                if(err){
                    logger.exception('ERRoR - DB Connection Pool Error', err, {
                        correlationId: corrId,
                        errorMsg: err.message,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        errorCode: 'ERR_DB_CONN_FAILED',
                    });
                    reject(err);
                    return;
                }

                const queryStr = setTenantSchemawithstring(
                    schema,
                      UPDATE tenant-schema.Insurance_Application_Segment_tb SET ' +
                           Indicator_Hidden = @hidden, ' +
                           Indicator_Required = @required, ' +
                           Indicator_Completed = @completed,  +
                           Indicator_Visited = @visited, ' +
                           Segment_JSON = @segmentJSON, ' +
                           Segment_Hash = @segmentHash, ' +
                           Last_Updated_Date = @currTimestamp, ' +
                           Updated_By = @user ' +
                          WHERE Segment_ID = @segmentId '
                };
                const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                    if(sqlErr){
                        logger.exception('ERROR - SQL Error', sqlErr, {
                            correlationId: corrId,
                            errorMsg: sqlErr.message,
                            sqlQuery: queryStr,
                            insuranceAppId: insuranceSegment.insuranceAppId,
                            errorCode: 'ERR_SQL_REQUEST',
                        });
                        reject(sqlErr);
                    } else {
                        logger.debug(`Updated Row count: ${rowCount}`, {
                            correlationId: corrId,
                            schema,
                            insuranceAppId: insuranceSegment.insuranceAppId,
                        });
                        resolve(rowCount);
                    }
                });
                const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
                request.addParameter('hidden', Tedious.TYPES.Bit, insuranceSegment.hidden);
                request.addParameter('required', Tedious.TYPEs.Bit, insuranceSegment.required);
request.addParameter('completed', Tedious.TYPES.Bit, insuranceSegment.completed);
                request.addParameter('visited', Tedious.TYPES.Bit, insuranceSegment.visited);
request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insuranceSegment.segmentJSoN);
                request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
                request.addParameter('segmentId', Tedious.TYPEs.UniqueIdentifier,
                request.addParameter('user', Tedious.TYPES.NVarChar, getUserFromJwt());
                request.addParameter('segmentHash', Tedious.TYPES.NVarChar, segmentHash);

                logger.debug(
`Update Insurance Segment ${insuranceSegment.segmentCode} for Insurance Application ${insuranceSegment.insuranceAppId}`,
                    {
                        correlationId: corrId,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                    }
                };

                request.on('requestCompleted', () => {
                    dlxConnectionPool().release(connection);
                });

                connection.execSql(request);
            });
        });
    };

    public updateInsuranceSegmentsAsync = async (
        corrId: string,
        schema: string.
        insuranceSegments: InsuranceSegment[]
    ): Promise<number> => {
        // eslint-disable-next-line no-async-promise-executor
        return new Promise<number>(async (resolve, reject) => {
            dlxConnectionPool().acquire(async (err, connection) => {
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

                let successCount = ;
                for (let i = 0; i < insuranceSegments.length; i++) {
                    const segment = insuranceSegments[i];
                    try {
logger.debug('Updating segment in DB', { corrId, segmentCode: segment.segmentCode });
                        // eslint-disable-next-line no-await-in-loop
await this.navUpdateInsuranceSegmentAsync(connection, corrId, schema, segment);
                        successCount++;
                    catch(error){
                        const record = {
                             ...segment,
                            segmentJSON: undefined,
                            segmentJsonobj: undefined,
                            user: getuserFromJwt(),
                        };
logger.error('ERRoR - InsuranceSegmentRepo => Failed to update segment in DB',{
                            corrId,
                            error: error.message,
                             record,
                        });
                    }
                }

                if (successCount === insuranceSegments.length) {
logger.debug(`InsuranceSegmentRepo => Successfully updated ${successCount} segments`, { corrId });
                else {
                    logger.error(
`ERROR - InsuranceSegmentRepo => Failed to update all segments. # requested: ${insuranceSegments.length}, # successful: ${successCount}`,
                         「 corrId
                    ];
                }

                dlxConnectionPool().release(connection);
                resolve(successCount);
            });
        });
    };

    // update a segment for a Insurance Application
    private navUpdateInsuranceSegmentAsync = async (
        connection: any.
        corrId: string,
        schema: string,
        insuranceSegment: InsuranceSegment
    ): Promise<number> => {
        return new Promise<number>((resolve, reject) => {
            const queryStr = setTenantSchemawithstring(
                schema,
                  UPDATE tenant-schema.Insurance_Application_Segment_tb SET ' +
                       Indicator_Hidden = @hidden, ' +
                       Indicator_Required = @required, ' +
                       Indicator_Completed = @completed, ' +
                       Indicator_Visited = @visited, ' +
                       Segment_JSON = @segmentJSON, ' +
                       Segment_Hash = @segmentHash, ' +
                       Last_Updated_Date = @currTimestamp, ' +
                       Updated_By = @user ' +
                      WHERE Segment_ID = @segmentId '
            };
            const request = new Tedious.Request(queryStr, (sqlErr, rowCount) => {
                if(sqlErr){
                    logger.exception('ERRoR - SQL Error', sqlErr, {
                        correlationId: corrId,
                        errorMsg: sqlErr.message,
                        sqlQuery: queryStr,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                        segmentCode: insuranceSegment.segmentCode,
                        errorCode: 'ERR_SQL_REQUEST',
                    });
                    reject(sqlErr);
                else {
                    logger.debug(`Updated Row count: ${rowCount}`, {
                        correlationId: corrId,
                        schema,
                        insuranceAppId: insuranceSegment.insuranceAppId,
                    });
                    resolve(rowCount);
                }
            });
            const now = moment(new Date()).format('YYYY-MM-DDTHH:mm:ss.SSSZ');
            request.addParameter('hidden', Tedious.TYPEs.Bit, insuranceSegment.hidden);
            request.addParameter('required', Tedious.TYPEs.Bit, insuranceSegment.required);
            request.addParameter('completed', Tedious.TYPES.Bit, insuranceSegment.completed);
            request.addParameter('visited', Tedious.TYPES.Bit, insuranceSegment.visited);
request.addParameter('segmentJSON', Tedious.TYPES.NVarChar, insuranceSegment.segmentJSoN);
            request.addParameter('currTimestamp', Tedious.TYPES.DateTime2, now);
request.addParameter('segmentId', Tedious.TYPES.UniqueIdentifier, insuranceSegment.segmentId);
            request.addParameter('user', Tedious.TYPES.NVarChar, getUserFromJwt()):
request.addParameter('segmentHash', Tedious.TYPES.NVarChar, insuranceSegment.segmentHash);

            logger.debug(
`Update Insurance Segment ${insuranceSegment.segmentCode} for Insurance Application ${insuranceSegment.insuranceAppId}`,
                {
                    correlationId: corrId,
                    schema,
                    insuranceAppId: insuranceSegment.insuranceAppId,
                }
            };

            connection.execSql(request);
        });
    };
}

export const insuranceSegmentRepo = new InsuranceSegmentRepo();
