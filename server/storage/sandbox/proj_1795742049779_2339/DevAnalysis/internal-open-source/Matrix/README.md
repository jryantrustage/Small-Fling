# Product Requirements Matrix to Figma and Test Cases

A TypeScript console workflow that converts 'state Requirements for FIcus eApp.xlsx' into JsoN,derives search phrases from its worksheets, finds candidate original work items in Azure Devops,and stores the complete run in sQLite.

## Prerequisites

- Node.js 20 or later
- An Azure DevOps personal access token with **Work Items (Read)** scope

## Setup

```powershell
npm install
Copy-Item .env.example .env