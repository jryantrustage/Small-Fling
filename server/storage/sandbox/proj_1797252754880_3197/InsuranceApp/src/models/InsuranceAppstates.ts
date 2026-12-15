export const APP_STATE_STARTED = 'Started';
export const APP_STATE_IN_PROGRESS = 'In Progress';
export const APP_STATE_EXPIRED = 'Expired';
export const APP_STATE_CANCELED = 'Canceled'; // canceled by user
export const APP_STATE_SUBMITTED = 'Submitted';
export const APP_STATE_SUCCESS = 'Success';
export const APP_STATE_PENDING = 'Pending';
export const APP_STATE_RATE_LIMIT_REACHED = 'Rate Limit Reached';

export type InsuranceAppstate =
      'Started'
      'In Progress'
      'Submitted'
      'Success'
      'Pending'
      'Declined'
      'Halted'
      'Abandoned'
      'Expired'
      'Canceled'
      'Under Review'
      'Rate Limit Reached';
