# TUTORIAL - Learn By Doing (60 minutes)

**Step-by-step walkthrough. Create your first tour while learning the entire system.**

---

## 📍 Starting Point

**Prerequisites:**
- App is running: `npm run dev:web`
- You see the 🎬 button in the toolbar
- Element manifest was generated: `npm run tour:ast-sync`

**Time:** 60 minutes
**Outcome:** You'll create a working tour and understand CopilotGuide completely

---

## 🎯 Phase 1: Understanding Elements (5 minutes)

### What is an Element?

An **element** = any interactive part of your UI (buttons, inputs, dropdowns, etc.)

CopilotGuide automatically finds ~175 elements in your app.

Each has:
- **ID:** `App:Component:button:add-node` (unique identifier)
- **Label:** "Add Node" (human-readable)
- **Type:** `click`, `input`, `select` (interaction kind)
- **Selector:** `[data-tour-id="..."]` (CSS to find it)

### Explore the Manifest

Open: `src/features/copilot-guide/generated/tourManifest.ts`

Scroll through and find elements you recognize:
- Buttons in your DAG canvas
- Input fields
- Dropdowns

Example entries:
```typescript
'App:Component:button:add-node': {
  selector: '[data-tour-id="App:Component:button:add-node"]',
  label: 'Add Node',
  interactionType: 'click',
}