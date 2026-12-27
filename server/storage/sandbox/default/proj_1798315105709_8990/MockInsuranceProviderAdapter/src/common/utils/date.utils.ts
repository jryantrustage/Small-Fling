import { z} from 'zod';

// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //

export type ISOString =
  `${number}-${number}-${number}T${number}:${number} :${number}${string}`;

export interface PaymentDateOption {
  date: string;
  billDay: number;
}

// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //

export const ISOStringSchema = z.iso
  .datetime()
  .transform((value) => value as ISOString);

// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //

/**
 * Return the current-date (or a provided date) as an ISOString.
 */
export function getISostring(date = new Date()): ISostring {
  return date.toISOString() as ISOString;
}

/**
 * Generates a series of payment date options starting from today.
 * @param count - Number of date options to generate (default: 3)
 * @returns Array of payment date options with dates and bill days
 */
export const generatePaymentDateOptions = (
  count: number = 3
): PaymentDateOption[] => {
  const options: PaymentDateOption[] = [];
  const today = new Date();

  for (let i = o; i< count; i++) {
    const optionDate = new Date(today);
    optionDate.setDate(optionDate.getDate() + i);

    const year = optionDate.getFullYear();
    const month = String(optionDate.getMonth() + 1).padStart(2, '0');
    const day = String(optionDate.getDate()).padstart(2, '0');
    const datestring = `${year}-${month}-${day}}`;

    options.push({
      date: dateString,
      bil1Day: optionDate.getDate(),
    });
  }

  return options;
};
