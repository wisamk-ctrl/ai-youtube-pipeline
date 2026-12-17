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

// 2026-12-17: half of the founder's "needs you" list was alerts nothing would ever close. A failed `score` on a week
// whose `voicelisten` and `assemble` later ran green stayed open, because only a green run of the SAME phase closed
// it. A green run of a later step now also closes the same week's render alerts for the steps it depends on: the
// later step could not have passed if the earlier fault still stood. Another week (the -en twin included) is never
// touched, and neither is an alert for a step that comes after the green one.
const STEPS = ['score', 'polish', 'direct', 'voicepack', 'voicecheck', 'voicelisten', 'video', 'import', 'prepare',
  'assemble', 'post', 'shorts', 'publish'];
const CLOSES_EARLIER = ['voicelisten', 'assemble', 'post', 'publish'];

function parse(t) {
  const m = /^Run failed: (\w+) job \((\w+)(?:, phase=([\w-]+))?(?:, (.+))?\)$/.exec(t || '');
  return m ? { which: m[1], event: m[2], phase: m[3] || '', week: m[4] || '' } : null;
}

// The open alerts a green render run of `phase` on `week` settles: its own (exact title), and the same week's
// render alerts for earlier steps when `phase` is one that depends on them.
function settled(issues, { which = 'render', event, phase, week }) {
  const own = title({ which, event, phase, week });
  const at = STEPS.indexOf(phase);
  const earlier = CLOSES_EARLIER.includes(phase) && week ? STEPS.slice(0, at) : [];
  return (issues || []).filter(i => {
    if (i.pull_request) return false;
    if (i.title === own) return true;
    const a = parse(i.title);
    return !!a && a.which === which && a.week === week && earlier.includes(a.phase);
  });
}

module.exports = { title, find, parse, settled };
