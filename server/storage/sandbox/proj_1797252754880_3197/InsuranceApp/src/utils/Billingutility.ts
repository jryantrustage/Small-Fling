/**
* Compares two billing frequency strings to determine if they represent the same
* billing frequency. Handles synonym matching across CEQ and CAs systems
* (e.g., 'quarterly' and 'quarter' are considered equal).
* Expects lower case inputs. Unknown frequencies default to monthly comparison.
>
  @param frequencyone - The first billing frequency string to compare.
   @param frequencyTwo - The second billing frequency string to compare.
  @returns true if both frequencies represent the same billing period, false otherwise.
*/
export function isFrequencyEqual(frequencyone: string, frequencyTwo: string): boolean {
    switch (frequencyone){
        case 'quarter':
        case 'quarterly':
            return frequencyTwo === 'quarter' || frequencyTwo === 'quarterly';
        case 'semiannual':
        case 'semiannually':
        case 'semi-annually':
return frequencyTwo === 'semiannual' || frequencyTwo === 'semiannually' || frequencyTwo === 'semi-annually';
        case 'annual':
        case 'annually':
            return frequencyTwo === 'annual' || frequencyTwo === 'annually';
        case 'monthly':
        case 'month':
        default:
            return frequencyTwo === 'monthly' || frequencyTwo === 'month';
    }
}
