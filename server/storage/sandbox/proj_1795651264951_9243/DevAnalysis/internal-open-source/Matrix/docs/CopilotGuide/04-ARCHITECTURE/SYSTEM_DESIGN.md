# SYSTEM_DESIGN - Technical Architecture Overview

**How all components work together to create the CopilotGuide system.**

---

## 🏗️ System Layers

CopilotGuide is built in 4 distinct layers:

```
┌─────────────────────────────────────────────┐
│ Layer 1: React Components & User Interface  │
│ (CopilotOverlay, CopilotStudioDrawer, HUD) │
└────────────────────┬────────────────────────┘
                     │
┌────────────────────▼────────────────────────┐
│ Layer 2: Tour Execution Engine              │
│ (TourEngine, domExecutor, context)          │
└────────────────────┬────────────────────────┘
                     │
┌────────────────────▼────────────────────────┐
│ Layer 3: Element Discovery & Manifest       │
│ (tourManifest.ts, TourElementId types)     │
└────────────────────┬────────────────────────┘
                     │
┌────────────────────▼────────────────────────┐
│ Layer 4: AST Scanning & Code Generation     │
│ (ast-tour-indexer, jscodeshift, recast)     │
└─────────────────────────────────────────────┘