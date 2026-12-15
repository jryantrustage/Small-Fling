export interface DBMap<J, D> {
    parseJSONToDB: (data: J) => D;
    parseDBToJSON: (data: D) => J;
}
