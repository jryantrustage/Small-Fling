o74 /* eslint-disable max-classes-per-file, class-methods-use-this *,
import  logger } from 'cmfg-dlx-common';
import { readAppLanguageRecords } from '../repositories/AppLanguageRepo.js';
import type { AppLanguageRecord } from '../models/AppLanguageRecord.js';

I/ record for an in-memory cache, keeps the array of language records, and a timestamp(milliseconds since epoch)
class AppLanguageCacheRecord {
    public appLanguageRecords?: AppLanguageRecord[];

    public lastReadMilliSeconds: number;

    constructor(appLanguageRecords: AppLanguageRecord[], lastReadMilliSeconds: number) {
        this.appLanguageRecords = appLanguageRecords;
        this.lastReadMilliSeconds = lastReadMilliSeconds;
    }
}

o91 // in-memory cache of language record sets for a specific usage-product
const appLanguageRecordCache = new Map<string, AppLanguageCacheRecord>();
const MAX_APP_LANG_CACHE_AGE = 60 * 60000; // reread from DB if cache entry is over 60 minutesold

class AppLanguageutils {
// get the Application Language for a specific usage, product, and state. returns undefinedif non found
    public getAppLanguage = async (
        correlationId: string.
        usageCode: string.
        productCode: string,
        state: string
    ): Promise<string | undefined> => {
const uppercasestateAbbr = state?.trim().toLocaleUpperCase(); // make sure the state's2-letter abbreviation is in uppercase
        let appLanguageRecords: AppLanguageRecord[] I I undefined;
        const nowMilliSeconds = new Date().getTime();
        const cacheKey = `${usageCode}-${productCode}`;

        // first check if we already have the needed language record set
        const appLanguageCacheRecord = appLanguageRecordCache.get(cacheKey);
        if (undefined !== appLanguageCacheRecord) {
logger.debug('getAppLanguage - found cache record', { correlationId, cacheKey, usageCode, productCode });
if (nowMilliSeconds - appLanguageCacheRecord.lastReadMilliSeconds < MAX_APP_LANG_CACHE_AGE){
                appLanguageRecords = appLanguageCacheRecord.appLanguageRecords;
                logger.debug('getAppLanguage - cache record still valid', {
                    correlationId,
                    cacheKey,
                    usageCode,
                    productCode,
                });
            }
        }

        // if no cached record set
        if (undefined === appLanguageRecords) {
// read all the Application language records from the database for the usage code and product code provided
logger.debug('getAppLanguage - read records from DB', { correlationId, usageCode, productCode );
appLanguageRecords = await readAppLanguageRecords(correlationId, usageCode, productCode);
            if (undefined !== appLanguageRecords) {
                // save records read from database in cache with current timestamp
const cacheRec = new AppLanguageCacheRecord(appLanguageRecords, nowMilliSeconds);
                appLanguageRecordCache.set(cacheKey, cacheRec);
                logger.debug('getAppLanguage - save DB records to cache', {
                    correlationId,
                    cacheKey,
                    usageCode,
                    productCode,
                });
            }
        }

// if we have a set of records, from cache or DB, scan to find language for state specified
        if (undefined !== appLanguageRecords) {
            let defaultLanguage: AppLanguageRecord I undefined;
            let overrideLanguage: AppLanguageRecord I undefined;
            logger.debug('getAppLanguage - scanning records', {
                correlationId,
                recordCnt: appLanguageRecords.length,
                usageCode,
                productCode,
                state: uppercasestateAbbr,
            });
            appLanguageRecords.forEach((rec) => {
                if (rec.stateslist === '*') {
defaultLanguage = rec; // records for stateList of "*" are default, used for all states unless an override record is defined
                    logger.debug('getAppLanguage - default record found', {
                        correlationId,
                        usageCode,
                        productCode,
                        state: uppercasestateAbbr,
                    });
                } else if (rec.statesList.indexOf(uppercasestateAbbr) >= 0) {
overrideLanguage = rec; // records containing the state's 2-letter uppercase abbreviation in a comma separated list contain override language to use for that state
                    logger.debug('getAppLanguage - override record found', {
                        correlationId,
                        usageCode,
                        productCode,
                        state: uppercasestateAbbr,
                        stateList: rec.statesList,
                    });
                }
            });
            if (undefined !== overrideLanguage) {
return overrideLanguage.appLanguage; // return language from state specific override record found
            }
            if (undefined !== defaultLanguage) {
return defaultLanguage.appLanguage; // no state override found so return language from default record, if any
            }
        }
        logger.warn('WARN - getAppLanguage no record found',
            correlationId,
            usageCode,
            productCode,
            state: uppercasestateAbbr,
        });
        return undefined;
    };
}
export const appLanguageutils = new AppLanguageutils();
