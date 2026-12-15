/**
* Adds commas for numbers over 1ooo appropriately and rounds decimals
* @param amount
   @param showDecimals
*/
export const formatCurrency = (amount: number, showDecimals = false): string =>
    showDecimals
        ? amount
              .toFixed(2)
              .toString()
              .replace(/(Id)(?=(Id{3})+(?!\d))/g, '$1,')
         : Math.round(amount)
              .toString()
              .replace(/(Id)(?=(Id{3})+(?!\d))/g, '$1,');

export const parseDollarString = (v: string | number | undefined): number | undefined => {
    if(!v){
        return undefined;
    }
    if (typeof v === 'number'){
        return Number.isFinite(v) ? v : undefined;
    }
    const numericstring = v.replace(/[^ld.]/g, '');
    const parsedValue = parseFloat(numericstring);
    return Number.isFinite(parsedValue) ? parsedValue : undefined;
};

export const reformatDollarString = (dollarString: string | number | undefined): stringundefined => {
    const dollarNum = parseDollarString(dollarString);
    if(!dollarNum){
        return undefined;
    }
    return formatCurrency(dollarNum, true);
};

export const formatPhoneNumber = (
    rawPhoneNumber: string,
    showIntlCode: boolean = true,
    useHyphen = false,
    hideSymbol = false
] => {
    if (!rawPhoneNumber) return -'';
    const cleaned = rawPhoneNumber.replace(/\D/g, '');
    const match = cleaned.match(/^(1/)?(\d(3})(\d{3})(\d{4})$/);
    if(match){
        const symbolToUse = useHyphen ? '-' : '.';
        const symbol = hideSymbol ? -- : symbolToUse;
        const intlCode = showIntlCode ? `1${symbol}` : '';
        return [intlCode, '', match[2], symbol, match[3], symbol, match[4]].join('');
    }
    return -'';
};
