# Qualiframe Data to JSON Scanner Node

## Overview

The **Qualiframe Data to JsoN** node is a specialized DAG node that enables metadata-driventest automation capabilities. It scans directory structures for csv files and generatesdynamically created JsoN schemas based on the hierarchical folder organization and csv content.

This node bridges the gap between file-based test data (csv files organized in folders) andstructured JsoN schemas suitable for downstream data processing, correlation, and test scenariomapping.

## Purpose

The Qualiframe scanner solves the key challenge of correlating test scenarios defined inspreadsheets with automated test steps. It:

1. **Discovers** all CSV files in a directory and subdirectories
2. **Parses** CSV content with proper handling of quoted fields and escape sequences
3. **Maps** folder structure into hierarchical data representations
4. **Generates** JSON schemas that reflect the data organization
5. **Enables** downstream DAG nodes to map test scenarios to implementation steps

## Node Configuration

### Input Port
- **folderPath** (json, required): The root directory path to scan

### Output Port
- **directory-structure** (DataKind): Complete hierarchical structure with CSV data and metadata

### Configuration Fields

| Field | Type | Default | Description |
---------------
| `folderPath` | string | "" | Root directory path to scan for CSV files |
| `enableBrowserSelection` | boolean | false | Allow browser folder picker UI (future feature) |
| `includeFolderStructure` | boolean | true | Include hierarchical folder structure in output |
| `flattenStructure` | boolean | false | Flatten nested structure to single level |
| `maxFileSize` | number | 10 | Maximum file size in MB (0 = unlimited) |
| `maxRowsPerFile` | number | 0 | Maximum rows per CSV (0 = unlimited) |
I 'outputFormat' I enum I "hierarchical" I Output format: hierarchical, flat, csv-array, nested-by-folder l

### Output Formats
