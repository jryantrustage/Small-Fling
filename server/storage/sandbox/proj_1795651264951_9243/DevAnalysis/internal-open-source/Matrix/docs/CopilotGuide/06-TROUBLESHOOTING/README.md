# 🐛 TROUBLESHOOTING - Problem Solving

For anyone experiencing issues.

**Time:** 10-30 minutes
**Goal:** Fix problems and get back to work

---

## 📖 Documents in This Folder

| Document | Purpose |
|----------|---------|
| **ISSUES_AND_FIXES.md** ⭐ | Known issues & solutions |

---

## 🔍 Common Issues

### Element Discovery
- "Found 0 .tsx files" → See ISSUES_AND_FIXES.md
- "Elements don't show in dropdown" → Run `npm run tour:ast-sync`

### Integration
- "🎬 button doesn't appear" → Add components to App.tsx
- "Console errors" → Check DevTools console

### Tours
- "Auto-execution doesn't work" → Element might be disabled
- "Workflow doesn't advance" → Check element selector

### Testing
- "Tests fail but manual works" → Tests are stricter
- "Playwright hangs" → Check element is visible

---

## ✅ Quick Fixes

1. **Clear cache & reload**
    "bash
   npm install
   npm run dev:web
   # Hard refresh browser: Ctrl+Shift+R