// ========================================================================= //
//                                   TYPES                                   //
// ========================================================================= //
// ========================================================================= //
//                                 FUNCTIONS                                 //
// ========================================================================= //
/**
 * `ep` stands for "Endpoint"
 */
export function ep(base, path, verb) {
    const template = `${base}${path}`;
    return {
        PATH: path,
        FULL_PATH: template,
        VERB: verb,
        DISPLAY: `<${verb}>${template}`,
    };
}
/**
 * `pp` stands for path params
 */
export function pp(param) {
    return encodeURIComponent(param);
}
