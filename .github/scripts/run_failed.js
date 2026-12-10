// The "Run failed: <job> job (…)" alert issues of weekly.yml: one per job, event, phase and week.
//   const rf = require(`${process.env.GITHUB_WORKSPACE}/.github/scripts/run_failed.js`);
//   rf.title({ which: 'render', event: context.eventName, phase, week })   // the alert's exact title
//   rf.find(issues, title)                                                // the open alert with that exact title
// 2026-12-09: the alert took the first open issue whose title started "Run failed: render job", so the English
// breaking Short's failure was commented onto #216 (s1e07's); and every green render closed every render alert
// (#216 by the Arabic twin's success; #183-187, #196 likewise). Both now go by the exact title, week included.
// scripts/mac_alert_relay.py raises any open issue whose title starts "Run failed:", so keep that prefix.
function title({ which, event, phase, week }) {
  return `Run failed: ${which} job (${event}${phase ? `, phase=${phase}` : ''}${week ? `, ${week}` : ''})`;
}

function find(issues, t) {
  return (issues || []).find(i => !i.pull_request && i.title === t);
}

module.exports = { title, find };
