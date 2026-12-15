/* eslint-disable class-methods-use-this */
import type { Moment } from 'moment';
import moment from 'moment';

import { logger } from 'cmfg-dlx-common';
import type { InsuranceApplication } from '../models/InsuranceApp.js';

class Dateutils {
    public datewithinRange = (
        date: Moment I string,.
        startDate: string,
        endDate: string.
        dateFormat = 'M/D/YYYY',
        endDateoptional = true
    ): boolean | undefined => {
        let ret: Moment;
        if (typeof date === 'string'){
            ret = moment.utc(date, dateFormat, true);
        else{
            ret = date;
        }

        if (!startDate){
            return undefined;
        }

        if (!endDate && !endDateOptional){
            return undefined;
        }

        const sDate: Moment = moment.utc(startDate, dateFormat, true);
        const eDate: Moment = endDate ? moment.utc(endDate, dateFormat, true) : undefined;

        return ret.diff(sDate) >= 0 && (!eDate || ret.diff(eDate) <= 0);
    };

public isAppUpdateExpired = (insuranceApp: InsuranceApplication, expDurationMinutes: number): boolean => {
        const { lastupdatedDate } = insuranceApp;
        if(!lastUpdatedDate){
            return false;
        }
        const date: Moment = moment.utc(lastUpdatedDate, 'YYYY-MM-DD HH:mm:ss.SSS');
        if (!date.isValid){
logger.error('Dateutils.isAppUpdateExpired - last updated timestamp could not be parsed');
            return false;
        }

        const timeDiffMillis = moment.utc().diff(date);
        return timeDiffMillis > expDurationMinutes * 60000;
    };
}

export const dateutils = new Dateutils();
