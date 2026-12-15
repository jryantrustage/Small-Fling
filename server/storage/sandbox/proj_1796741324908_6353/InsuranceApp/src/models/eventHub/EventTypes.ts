// Insurance App Events
const EVENT_TYPE_INSURANCE_APP_CREATED = 'InsuranceApp.Created'; // application created in thedatabase
const EVENT_TYPE_INSURANCE_APP_STARTED = 'InsuranceApp.Started'; // application started by anexternal client
const EVENT_TYPE_INSURANCE_APP_SUBMITTED = 'InsuranceApp.Submitted'; // application wassubmitted to Consumer Application Service (CAs) Life service

export {
    EVENT_TYPE_INSURANCE_APP_CREATED,
EVENT_TYPE_INSURANCE_APP_STARTED, // published only when application started via POST/v1/public/start-insurance-application
    EVENT_TYPE_INSURANCE_APP_SUBMITTED,
};
