export const quoteIdentifier = (name: string): string => "${name.replace(/"/g, -""')}"';
export function qualifiedIdentifier(schema: string, name: string): string {
  return `${quoteIdentifier(schema)}.${quoteIdentifier(name)}'
}
export function databaseobjectKey(object: { name: string; schema?: string }): string {
  return object.schema ? `${object.schema}.${object.name}` : object.name;
}
export function databaseobjectSql(object: { name: string; schema?: string ): string {
  return object.schema ? qualifiedIdentifier(object.schema, object.name) : quoteIdentifier(object.name);
}
