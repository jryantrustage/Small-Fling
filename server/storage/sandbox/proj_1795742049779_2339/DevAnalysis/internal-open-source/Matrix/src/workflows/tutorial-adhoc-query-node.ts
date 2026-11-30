/**
 * Tutorial: Understanding the Adhoc Query Node
 *
 * This comprehensive workflow teaches users how to:
 * 1. Add an Adhoc Query node to their DAG
 * 2. Configure data sources
 * 3. Select tables and columns
 * 4. Write SQL queries
 * 5. Execute and view results
 * 6. Export data
 */

import { TourWorkflow } from '../features/copilot-guide/types.js';

export const ADHOC_QUERY_NODE_TUTORIAL: TourWorkflow = {
  id: 'adhoc-query-node-tutorial',
  name: 'Learn: Adhoc Query Node',
  title: 'Learn: Adhoc Query Node',
  description: 'Master the Adhoc Query node - query any SQL database directly',
  duration: '~5 minutes',
  difficulty: 'beginner',
  createdAt: '2026-10-31T00:00:00.000Z',
  updatedAt: '2026-10-31T00:00:00.000Z',

  steps: [
    // ============================================================================
    // PHASE 1: Introduction & Navigation
    // ============================================================================
    {
      id: 'intro-welcome',
      targetId: 'DagNode:DagNode:div:drag-to-reposition-click',
      title: '👋 Welcome to Adhoc Query Node',
      helpMarkdown: `
# Query Any Database Directly

The **Adhoc Query Node** lets you execute SQL queries on any connected database
without needing to build a complex workflow.

Perfect for:
- Quick data exploration
- One-off analytics queries
- Testing database connections
- Prototyping data transformations

Let's learn how to use it! Ready?
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
      disabledHint: undefined,
    },

    // ============================================================================
    // PHASE 2: Adding the Node
    // ============================================================================
    {
      id: 'add-node-search',
      targetId: 'DagCanvas:NodeToolbox:input:search-nodes',
      title: 'Step 1: Find the Adhoc Query Node',
      helpMarkdown: `
# Searching for Nodes

All nodes in your DAG are accessed via the **Search Nodes** input.

Type: **\`Adhoc\`** to find the Adhoc Query node

*Tip: You can search by:*
- Node name (e.g., "Adhoc", "SQL")
- Description keywords
- Node category
      `,
      advanceTrigger: 'input',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'Adhoc',
      },
    },

    {
      id: 'add-node-click',
      targetId: 'DagCanvas:NodeToolbox:button:add',
      title: 'Step 2: Add the Node to Your DAG',
      helpMarkdown: `
# Adding the Node

Click the search result or the **[+] Add** button to add an Adhoc Query node
to your workflow DAG.

A new node will appear on the canvas. You can:
- **Drag** it to reposition
- **Click** it to configure
- **Connect** it to other nodes
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    {
      id: 'node-added-verify',
      targetId: 'DagNode:DagNode:button:configure-node',
      title: 'Step 3: Node Added Successfully',
      helpMarkdown: `
# Your First Adhoc Node

Great! You've added an Adhoc Query node to your DAG.

The node appears as a blue box on the canvas. Now let's configure it to run
a real query.

**Click Configure on the node** to open its configuration panel.
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    // ============================================================================
    // PHASE 3: Configuration
    // ============================================================================
    {
      id: 'config-modal-open',
      targetId: 'NodeConfigModal:NodeConfigModal:button:control',
      title: 'Step 4: Open Node Configuration',
      helpMarkdown: `
# Configuration Panel

The **Node Configuration Modal** is where you set up your Adhoc Query.

You'll configure:
1. **Data Source** - Which database to query
2. **Database Object** - Which table to query
3. **Columns** - Which fields to include
4. **SQL Query** - Custom query (optional)

Let's start!
      `,
      advanceTrigger: 'custom-state',
      autoExecute: { strategy: 'registered-hook', hookKey: 'node:open-config' },
    },

    {
      id: 'select-datasource',
      targetId: 'DataNodePanels:AdhocQueryViewPanel:select:local-sqlite-read-only-c',
      title: 'Step 5a: Choose Your Data Source',
      helpMarkdown: `
# Select the Database

Click the **Data source** dropdown and choose:
- \`Local SQLite (read-only)\`
- Or \`Connected DAG output\`

For this tutorial, we'll use the **Local SQLite** database which contains
sample workflow data.

This dropdown shows all database connections configured in your workspace.
      `,
      advanceTrigger: 'change',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'sqlite',
      },
    },

    {
      id: 'select-table',
      targetId: 'DatabaseObjectPicker:DatabaseObjectPicker:button:loading-tables-and-views',
      title: 'Step 5b: Select a Table',
      helpMarkdown: `
# Pick the Data Table

After selecting a data source, the **Database Object** dropdown loads
all available tables.

For this tutorial, let's use:
**\`work_items (table)\`**

This table contains work items from your workflows - perfect for exploring!

Click the dropdown to see all available tables in your database.
      `,
      advanceTrigger: 'change',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'work_items',
      },
    },

    {
      id: 'select-columns',
      targetId: 'DataNodePanels:QuerySqlitePanel:input:pk-not-null',
      title: 'Step 5c: Choose Columns',
      helpMarkdown: `
# Select Columns to Include

Once you've picked a table, **checkboxes appear** for each column.

Select the columns you want to include:
- ☑ id
- ☑ title
- ☑ state
- ☑ url

**Tip:** Leave most unchecked initially. You can always add more later.
The less data you retrieve, the faster your query runs!

Click 2-3 checkboxes to select columns.
      `,
      advanceTrigger: 'change',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'true',
      },
    },

    // ============================================================================
    // PHASE 4: Query Writing (Optional Advanced)
    // ============================================================================
    {
      id: 'write-sql-query',
      targetId: 'DataNodePanels:QuerySqlitePanel:textarea:sql',
      title: 'Step 6: Write Custom SQL (Optional)',
      helpMarkdown: `
# Advanced: Custom SQL Query

For power users, you can write custom SQL queries.

Example query:
\`\`\`sql
SELECT id, title, state, COUNT(*) as count
FROM work_items
WHERE state = 'Active'
GROUP BY state
LIMIT 100
\`\`\`

**The Adhoc Query node supports:**
- ✅ SELECT queries (read-only)
- ✅ Filters (WHERE clause)
- ✅ Aggregations (GROUP BY, COUNT, etc)
- ✅ Sorting (ORDER BY)
- ✅ Limits (LIMIT clause)
- ❌ INSERT/UPDATE/DELETE (read-only mode)

Leave this blank if you want the system to auto-generate the query
from your column selections above.
      `,
      advanceTrigger: 'input',
      autoExecute: {
        strategy: 'dom-synthetic',
        payloadValue: 'SELECT id, title, state FROM work_items LIMIT 100',
      },
      disabledHint: 'Textarea might be disabled if no table is selected. Go back and select a table first.',
    },

    // ============================================================================
    // PHASE 5: Execution
    // ============================================================================
    {
      id: 'execute-query',
      targetId: 'DataNodePanels:AdhocQueryViewPanel:button:querying',
      title: 'Step 7: Run Your Query',
      helpMarkdown: `
# Execute the Query

Click the **Preview Results** button to execute your Adhoc Query.

The system will:
1. Validate your SQL syntax
2. Connect to the database
3. Execute the query
4. Return results
5. Display them in the results table below

**First run?** This might take 2-5 seconds depending on data size.

The status indicator changes to show:
- ⏳ "Running..." during execution
- ✅ "Complete" when done
- ⚠️ "Error" if something went wrong
      `,
      advanceTrigger: 'click',
      autoExecute: {
        strategy: 'dom-synthetic',
      },
    },

    {
      id: 'view-results',
      targetId: 'TabDataTableResultGrid:TabDataTableResultGrid:button:previous-page',
      title: 'Step 8: Review Your Results',
      helpMarkdown: `
# Viewing Query Results

After running your query, results appear in the **Results Grid** below.

You can:
- 📊 **Sort** - Click column headers
- 🔍 **Filter** - Use the filter input above the grid
- 📄 **Paginate** - Use arrows to see more rows
- 💾 **Export** - Save results as CSV/JSON

**Result Tips:**
- Green checkmark = Query succeeded
- Row count shows total results
- Columns match your selection or query
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    // ============================================================================
    // PHASE 6: Integration & Workflow
    // ============================================================================
    {
      id: 'save-node-config',
      targetId: 'NodeConfigModal:NodeConfigModal:button:save-configuration',
      title: 'Step 9: Save Your Node Configuration',
      helpMarkdown: `
# Persist Your Settings

Click **Save** to persist your Adhoc Query node configuration.

This saves:
- ✅ Data source selection
- ✅ Table and columns selected
- ✅ Custom SQL query (if any)
- ✅ All filter/sort settings

Once saved, your node remembers these settings. You can:
- ✏️ **Edit** - Click Configure on the node to modify
- 🔄 **Re-run** - Use the Run button anytime
- 🔗 **Connect** - Link to other nodes in your DAG
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    {
      id: 'connect-to-workflow',
      targetId: 'DagNode:DagNode:button:drag-to-an-input-or-clic',
      title: 'Step 10: Connect to Your Workflow (Advanced)',
      helpMarkdown: `
# Build Complex Workflows

Now that you have an Adhoc Query node, you can:

**Connect to other nodes:**
1. Click the output port (\`→\`) on your node card
2. Connect to downstream nodes (data processors, exporters, etc)

**Use results in:**
- 🔗 Data transformation nodes
- 📊 Reporting nodes
- 💾 Export nodes
- 🔄 Workflow loops

Your Adhoc Query node becomes a building block in larger automation workflows!
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    // ============================================================================
    // PHASE 7: Tips & Next Steps
    // ============================================================================
    {
      id: 'performance-tips',
      targetId: 'App:IconButton:button:onclick',
      title: '⚡ Performance Tips',
      helpMarkdown: `
# Making Your Queries Fast

**Best Practices:**
- ⏱️ **LIMIT results** - \`LIMIT 1000\` instead of all rows
- 🎯 **Filter early** - Use WHERE clause, not post-processing
- 📊 **Select columns** - Don't use \`SELECT *\`
- 🔍 **Use indexes** - Ask your DBA about indexed columns
- ⏸️ **Set timeouts** - Large queries might timeout after 30s

**Monitor performance:**
- Check execution time displayed after query runs
- Look for "Slow query" warnings
- Test with LIMIT before running full dataset
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    {
      id: 'export-results',
      targetId: 'WorkflowToolbar:WorkflowToolbar:button:export-workflow',
      title: '💾 Export Your Results',
      helpMarkdown: `
# Save Results to File

Click **Export workflow** or use an **Export to Excel** node to export your query results:

**Supported formats:**
- 📄 XLSX (Excel-friendly)
- 📋 JSON (for APIs and workflows)

**Use cases:**
- Share results with teammates
- Import into Excel/Google Sheets
- Feed into other tools
- Archive for compliance

The export includes all columns and results with sorting/filtering applied.
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },

    {
      id: 'tutorial-complete',
      targetId: 'App:App:button:work-item-matches',
      title: '🎉 Congratulations!',
      helpMarkdown: `
# You've Mastered the Adhoc Query Node

You now know how to:
1. ✅ Add Adhoc Query nodes to your DAG
2. ✅ Select data sources and tables
3. ✅ Choose columns to retrieve
4. ✅ Write custom SQL queries
5. ✅ Execute and view results
6. ✅ Export data
7. ✅ Connect nodes into workflows

**Next Steps:**
- 🔗 Learn other node types (see tutorials in menu)
- 📚 Read SQL optimization guide
- 🎯 Build your first multi-node workflow
- 👥 Share workflows with your team

**Need help?** Use the 🎬 Copilot Studio to create custom workflows for your app!
      `,
      advanceTrigger: 'click',
      autoExecute: { strategy: 'dom-synthetic' },
    },
  ],

  // Metadata for filtering/organizing tutorials
  tags: ['dag-node', 'query', 'sql', 'beginner', 'adhoc'],
};

//
// Type-safe helper for loading this workflow
//
export function getAdhocQueryTutorial(): TourWorkflow {
  return ADHOC_QUERY_NODE_TUTORIAL;
}
