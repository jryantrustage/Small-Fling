# 🚀 START HERE - Welcome to CopilotGuide!

**You just cloned the repo. You're probably confused. This file will get you where you need togo in 5 minutes.**

---

## ❓ What Is CopilotGuide?

It's an **interactive help and automation system** for your React DAG application.

In plain English: You can create **guided tours* that teach users how to use your app, oRautomatically step through complex workflows.

- **For users:** Click 🎬 button → Follow along with highlighted elements and help text
- **For you:** Build tours in a visual designer, test them with Playwright

**Cost:** $0 (free, open source, runs locally, no API calls)

---

## 🎯 Pick Your Path (Choose One Below)

### 👤 "I Just Cloned This. What Now?"
**Time: 5 minutes**

→ **Go read:** [`00-START-HERE/OVERVIEW.md`](./00-START-HERE/OVERVIEW.md)

Then come back here and pick your path below.

---

### 📚 "I Want To Learn How This Works"
**Time: 2 hours total**

**Step 1 (30 min):** Follow: [`02-INTEGRATE/QUICKSTART.md`](./02-INTEGRATE/QUICKSTART.md)
- This gets CopilotGuide running in your app
- You'll add 3 React components
- You'll see the 🎬 button appear

**Step 2 (60 min):** Follow: [`01-LEARN/TUTORIAL.md`](./01-LEARN/TUTORIAL.md)
- Complete hands-on walkthrough
- Create your first tour step-by-step
- Learn all features by doing
- Test manual mode + auto-complete mode

**After:** You're ready to create tours! 🎉

---

### 🎬 "I Want To Create Tours For My App"
**Time: 1-2 hours (after setup)**

**First:** Complete the 2-hour learning path above ⬆️

**Then:** Study: [`03-CREATE-TOURS/DESIGN_PATTERN.md`](./03-CREATE-TOURS/DESIGN_PATTERN.md)
- Professional 7-phase framework
- Real tour examples
- Design best practices

**Then:** Create tours using the Workflow Studio in your app (🎬 button)

---

### 🧠 "I Want To Understand The Architecture"
**Time: 2-3 hours**

**Read in this order:**
1. [`04-ARCHITECTURE/SYSTEM_DESIGN.md`](./04-ARCHITECTURE/SYSTEM_DESIGN.md) (45 min)
   - 4 layers explained
   - Data flow diagrams
   - Type safety & performance

2. [`04-ARCHITECTURE/ELEMENT_DISCOVERY.md`](./04-ARCHITECTURE/ELEMENT_DISCOVERY.md) (45 min)
   - How AST scanning works
   - jscodeshift implementation
   - Troubleshooting element discovery

3. Source code review (30 min)
   - `src/features/copilot-guide/`

**After:** You understand every detail 🏗️

---

### 🔧 "Something Isn't Working"
**Time: 10-30 minutes**

1. Check system health: [`00-START-HERE/STATUS.md`](./00-START-HERE/STATUS.md) (2 min)
2. Search for your problem: ['06-TROUBLESHOOTING/ISSUES_AND_FIXES.md'J(./06-TROUBLESHOOTING/ISSUES_AND_FIXES.md)(5-30 min)
3. Follow the fix

**Common issues:**
- "I don't see 🎬 button" → Check components added to App.tsx
- "Found 0 elements" → Run `npm run tour:ast-sync` again
- "Tour won't auto-execute" → Check element is not disabled
- "Tests fail but manual works" → Run in headed mode for debugging

---

### ❓ "I Have A Question"
**Time: 5 minutes**

→ Check: [`00-START-HERE/FAQ.md`](./00-START-HERE/FAQ.md)

Covers:
- "Why was my jscodeshift spec ignored?"
- "Is this going to be expensive?"
- "Why was my element discovery finding 0 files?"
- And more!

---

## 📖 Complete Documentation Map

All 23 files organized by folder:

| Folder | Purpose | Time |
---— ---
| **00-START-HERE** | Orientation & quick answers | 5-30 min |
| **01-LEARN** | Tutorials & hands-on guides | 60+ min |
| **02-INTEGRATE** | Setup & integration steps | 30+ min |
| **03-CREATE-TOURS** | Tour design & patterns | 20+ min |
| **04-ARCHITECTURE** | Technical deep dives | 90+ min |
| **05-REFERENCE** | Checklists & quick ref | 5-15 min |
| **06-TROUBLESHOOTING** | Problems & solutions | 10-30 min |

---

## 🚀 Quick Commands

、**bash
# Install everything
npm install
npx playwright install

# Start dev server
npm run dev:web

# Discover interactive elements
npm run tour:ast-sync

# Run tests
npm run tour:verify:headless

# Debug with headed browser
npm run tour:verify