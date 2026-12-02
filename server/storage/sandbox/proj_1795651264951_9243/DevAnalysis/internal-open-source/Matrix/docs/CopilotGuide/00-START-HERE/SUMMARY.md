# SUMMARY - Interactive Guide & CopilotGuide System Status

**Complete overview of the bidirectional `jscodeshift` + `recast` Interactive Help System.**

---

## 📦 What You Have Now

| Component | Status | Details |
------- - ----------
I **AsT Element D covery & Injection ('help:inject')** 」 √ Working 」 'scripts/ast-tour-indexer.ts' uses 'jscodeshift' + 'recast' to scan 22 .tsx' files in 'src/web/', inject 'data-tour-id', mount Interactive Guide HuD in ‘App.tsx', and generate 222 typed 'TourElementId's |
I **AsT Help Stripper ('help:strip')** |  Working  'scripts/help-strip.ts' cleanly removesall 'data-tour-id' attributes and unmounts the help components from 'src/web/' with zeroleftover diff l
I **Interactive Guide HuD & Reference Modal** I V Ready I 'Copilotoverlay.tsx' 'CopilotstudioDrawer.tsx', and 'InteractiveGuideMount.tsx' styled natively with Matrix darktheme variables and animated virtual cursor l
I **Complete Lesson Suite & Reference** | V Complete | 'src/workflows/interactive-guide-catalog.ts' covering Startup Layout, all 23 DAG Nodes, all 8 Configure/Data Modal Formfamilies, and 'tutorial-adhoc-query-node.ts'|
I **Testing Framework** I V Ready I Playwright integration ('e2e/copilot-workflows.spec.ts')for follow-along and auto-complete modes l

---

## 🚀 Quick Commands

、、'bash
# 1. Inject data-tour-id attributes, mount Interactive Guide uI in App.tsx, and regeneratetourManifest.ts
npm run help:inject
# (alias: npm run tour:ast-sync)

# 2. Start dev server and click "Interactive Guide" or "Tour Studio" in the header
npm run dev:web

# 3. Strip all help instrumentation from src/web/ for a 100% clean core codebase
npm run help:strip

# 4. Run Playwright verification
npm run tour:verify:headless