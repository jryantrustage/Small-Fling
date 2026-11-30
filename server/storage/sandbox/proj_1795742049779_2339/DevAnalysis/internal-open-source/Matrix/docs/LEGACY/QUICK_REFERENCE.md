# Quick Reference: Extended DAG Nodes

## New Node Types at a Glance

### 1️⃣ Transformer (`transformer`)
**Reshapes data**
- Rename fields
- Filter rows
- Convert types
- Flatten/nest structures

```json
{
  "transformations": [{"sourceField": "age", "targetField": "ageGroup"}],
  "filterExpression": "age > 18",
  "outputStructure": "preserve"
}