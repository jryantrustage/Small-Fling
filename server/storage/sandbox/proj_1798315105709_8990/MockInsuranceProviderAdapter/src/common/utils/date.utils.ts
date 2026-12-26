import { z } from 'zod';

//  / /
                                      TYPES/
//  / /

export type Isostring =
   ${number}-${number}-${number}T${number}:${number}:${number}${string};

export interface PaymentDateoption
  date: string;
  billDay: number;


//  / /
/ /EXEC/ /


export const IsostringSchema = z.iso
datetime()
.transform((value) => value as Isostring);

//  / /
FUNCTIONS
//  / /

/**
* Return the current-date (or a provided date) as an Isostring.
*/
export function getIsostring(date = new Date()): Isostring {
  return date.toISOString() as Isostring;


/**
   Generates a series of payment date options starting from today.
   @param count - Number of date options to generate (default: 3)
@returns Array of payment date options with dates and bill days
*/
export const generatePaymentDateoptions = (
  count: number = 3
): PaymentDateoption[] => {
  const options: PaymentDateoption[] = [];
  const today = new Date();

  for (let i = o; i < count; i++){
    const optionDate = new Date(today);
    optionDate.setDate(optionDate.getDate() + i);

    const year = optionDate.getFullYear();
    const month = String(optionDate.getMonth() + 1).padstart(2, 'o');
    const day = String(optionDate.getDate()).padstart(2, 'o');
    const datestring = `${year}-${month}-${day}`;

    options.push(
      date: datestring,
      billDay: optionDate.getDate(),
    });
  }

  return options;
};
