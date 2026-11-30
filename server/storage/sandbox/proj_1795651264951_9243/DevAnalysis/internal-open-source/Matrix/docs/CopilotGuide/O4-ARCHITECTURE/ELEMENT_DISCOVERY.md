# ELEMENT_DISCOVERY - How Interactive Elements Are Found

**Technical deep dive into AST scanning, element tagging, and manifest generation.**

---

## 🔍 What Is Element Discovery?

**In one sentence:* Automatic scanning of your React code to find all interactive elements andcreate a type-safe registry.

**What it does:**
1. Scans `src/**/*.tsx` files
2. Parses each file's JSX/AST (Abstract Syntax Tree)
3. Finds interactive elements (buttons, inputs, etc.)
4. Generates deterministic IDs: `{FileName}:{ComponentName}:{Type}:{Action}`
5. Injects `data-tour-id` into source code (non-destructive)
6. Generates `tourManifest.ts` with TypeScript types

**Result:** 175 strongly-typed element IDs ready for tour creation

---

## 🛠️ The AST Scanning Pipeline

### Step 1: File Discovery

```typescript
// scripts/ast-tour-indexer.ts
const files = glob('src/**/*.tsx', { cwd: projectRoot });
// Result: ['src/App.tsx', 'src/components/Sidebar.tsx', ...]