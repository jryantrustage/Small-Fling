# CHECKLISTS - Quick Reference Lists

**Copy-paste checklists for common tasks.**

---

## ✅ Setup Checklist

### First-Time Setup (30 minutes)

- [ ] Clone repository
- [ ] `npm install`
- [ ] `npx playwright install`
- [ ] Open `src/App.tsx`
- [ ] Add CopilotGuideProvider import
- [ ] Wrap root component with CopilotGuideProvider
- [ ] Add CopilotStudioButton
- [ ] Add CopilotOverlay
- [ ] Add CopilotStudioDrawer
- [ ] Run `npm run dev:web`
- [ ] See 🎬 button in toolbar ✅
- [ ] Run `npm run tour:ast-sync`
- [ ] Check output: "Discovered X elements"
- [ ] Open `tourManifest.ts` and verify entries
- [ ] Create your first test tour
- [ ] Run tour in manual mode
- [ ] Run tour in auto-complete mode
- [ ] Run `npm run tour:verify:headless`
- [ ] See tests pass ✅

---

## ✅ Tour Creation Checklist

### Every Time You Create a Tour

- [ ] Open 🎬 Copilot Studio
- [ ] Click "Create New Workflow"
- [ ] **Name:** Descriptive, verb-based (e.g., "Create Your First Query")
- [ ] **Description:** 1-2 sentences explaining benefit
- [ ] Click "Next"

**For each step:**
- [ ] **Target Element:** Pick from dropdown or use "Pick from Screen"
- [ ] **Step Title:** Clear, action-focused (e.g., "Click Add Node")
- [ ] **Help Text:** Markdown supported, include examples if helpful
- [ ] **Interaction Type:** Auto-detected; verify it's correct
- [ ] **Auto-Execute:** Leave as `dom-synthetic` unless advanced
- [ ] Click "Add Step"

**After adding all steps:**
- [ ] Review step order
- [ ] Test in manual mode (play, then click elements)
- [ ] Test in auto-complete mode (play, then click "Next ⚡")
     Both modes mplete successfully V
- [ ] Click "Save Workflow"
- [ ] Run `npm run tour:verify:headless` (automated tests)

---

## ✅ Pre-Commit Checklist

### Before Committing Code

- [ ] New interactive elements added to UI
- [ ] Run `npm run tour:ast-sync` to discover them
- [ ] Element count increased (or stayed same)
- [ ] No TypeScript errors in tourManifest.ts
- [ ] Existing tours still work (run in manual mode)
- [ ] Existing tours still auto-execute (run in auto mode)
- [ ] Run `npm run tour:verify:headless` and all pass
- [ ] No console errors when tours play
- [ ] Disabled state handling still works (if applicable)

---

## ✅ Release Checklist

### Before Shipping to Users

- [ ] All tours tested in both manual and auto modes
- [ ] Help text reviewed for clarity
- [ ] Examples provided for complex steps
- [ ] Disabled-state hints tested and accurate
- [ ] Celebration step includes next actions
- [ ] Tour follows 7-phase pedagogical pattern
- [ ] Run `npm run tour:verify:headed` (visual verification)
- [ ] No accessibility issues (tab navigation, screen readers)
- [ ] Workflows exportable as JSON/TS
- [ ] Workflows saveable to localStorage
- [ ] Brand/tone consistent across all tours
- [ ] All tests pass: `npm run tour:verify:headless`
- [ ] Tested in headed Playwright mode: `npm run tour:verify`

---

## ✅ Debugging Checklist

### When Something Isn't Working

**"Tour won't play"**
- [ ] Element exists on page (check DevTools)
- [ ] Element has `data-tour-id` attribute
- [ ] Element is visible (not hidden)
- [ ] Element is not in nested iframe
- [ ] TourElementId matches tourManifest.ts

**"Auto-execute doesn't click"**
- [ ] Element is enabled (not `disabled` attribute)
- [ ] Element is not hidden by CSS
- [ ] Element is not behind overlay
- [ ] Check DevTools: is element found by CSS selector?
- [ ] Run in headed mode to watch it: `npm run tour:verify`

**"Tests fail but manual works"**
- [ ] Run headed mode: `npm run tour:verify`
- [ ] Watch test and see where it fails
- [ ] Add `await page.pause()` in test to debug
- [ ] Element might be loading async (add waits)
- [ ] Check for timing issues in auto-execute

**"Element not in dropdown"**
- [ ] Run `npm run tour:ast-sync` again
- [ ] Check element is interactive (button, input, etc)
- [ ] Check element has onClick/onChange/onSubmit
- [ ] Check file is in src/**/*.tsx
- [ ] Check for syntax errors in component file

**"TypeScript error: TourElementId doesn't match"**
- [ ] Run `npm run tour:ast-sync`
- [ ] Check element ID spelling
- [ ] Look in tourManifest.ts for correct ID
- [ ] IDE should show autocomplete

---

## 🔧 Commands Quick Reference

### Common Commands

、**bash
# Setup
npm install
npx playwright install

# Development
npm run dev:web                    # Start dev server
npm run tour:ast-sync              # Discover elements & generate manifest

# Testing
npm run tour:verify:headless       # Run tests (automated, fast)
npm run tour:verify                # Run tests (headed, visual debug)

# Linting/Building
npm run build                      # Build for production
npm run lint                       # Check code style
npm run type-check                 # TypeScript checks