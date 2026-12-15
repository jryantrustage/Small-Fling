export const asyncSome = async (arr, predicate) => {
    // eslint-disable-next-line no-restricted-syntax
    for (const e of arr)
        // eslint-disable-next-line no-await-in-loop
        if (await predicate(e)) {
            return true;
        }
    }
    return false;
};
