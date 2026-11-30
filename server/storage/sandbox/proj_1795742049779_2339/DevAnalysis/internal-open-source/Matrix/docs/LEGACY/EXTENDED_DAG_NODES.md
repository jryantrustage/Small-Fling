# Extended DAG Node Types & Test Metadata Extraction System

## Overview

This document describes the enterprise-grade data workflow system implemented in the Matrixproject, inspired by n8n and Dell Boomi patterns. The system includes:

1. **Five New DAG Node Types** for data transformation and connectivity
2. **Test Metadata Extractor** with change detection and dynamic schema generation
3. **Port-Based Schema Mapping** with JSON data lineage
4. **Metadata-Driven Architecture** for dynamic, change-aware workflows

---

## New DAG Node Types

### 1. **Transformer Node** (`transformer`)

**Purpose**: Reshape data by renaming fields, filtering rows, converting types, and aggregatingvalues.

**Use Cases**:
- Rename spreadsheet columns
- Filter data by conditions
- Flatten/nest hierarchical structures
- Convert data types (string → number, etc.)

**Configuration**:
```json
{
  "transformations": [
    {
      "sourceField": "age",
      "targetField": "age_group",
      "operation": "aggregate",
      "targetType": "string"
    }
  ],
  "filterExpression": "age > 18 && state === 'CA'",
  "outputStructure": "preserve"
}