import { z } from 'zod';
// ========================================================================= //
//                                   EXEC                                    //
// ========================================================================= //
export const ISOStringSchema = z.iso
    .datetime()
    .transform((value) => value);
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
/**
 * Return the current-date (or a provided date) as an ISOString.
 */
export function getISOString(date = new Date()) {
    return date.toISOString();
}
/**
 * Generates a series of payment date options starting from today.
 * @param count - Number of date options to generate (default: 3)
 * @returns Array of payment date options with dates and bill days
 */
export const generatePaymentDateOptions = (count = 3) => {
    const options = [];
    const today = new Date();
    for (let i = 0; i < count; i++) {
        const optionDate = new Date(today);
        optionDate.setDate(optionDate.getDate() + i);
        const year = optionDate.getFullYear();
        const month = String(optionDate.getMonth() + 1).padStart(2, '0');
        const day = String(optionDate.getDate()).padStart(2, '0');
        const dateString = `${year}-${month}-${day}`;
        options.push({
            date: dateString,
            billDay: optionDate.getDate(),
        });
    }
    return options;
};
