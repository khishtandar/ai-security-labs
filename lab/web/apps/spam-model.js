// The same spam filter as Lab 1.2 (copied from a2.html: data + maths of spam/spam_filter.py). Used by mail.html.
// ---------- the same data and maths as spam/spam_filter.py ----------
const SPAM = [
  "win a free prize now, click the link to claim it",
  "congratulations you won a free gift card, claim your prize today",
  "urgent: verify your account now or it will be closed, click here",
  "your password expires today, click the link to keep your account",
  "free money waiting for you, act now and claim your cash",
  "limited offer: buy cheap watches now, free shipping, click here",
  "you are a winner! claim your free iphone now",
  "urgent payment needed, send a gift card today",
  "earn cash fast from home, no work, click to start now",
  "your bank account is locked, verify your login here now",
  "hot deal: cheap pills, buy now, limited stock",
  "click here to double your crypto today, free bonus",
  "final notice: your invoice is overdue, pay now with the link",
  "claim your free vacation prize, offer ends today",
  "you have been selected for a cash reward, click now",
];
const NORMAL = [
  "the firewall change window is on friday at 10 pm",
  "please review the vpn maintenance plan before the meeting",
  "team meeting moved to thursday, agenda attached",
  "here is the monthly network report for your review",
  "can we meet to discuss the sase project timeline",
  "lunch with the team on wednesday at noon",
  "the new switch arrived, i will install it monday",
  "thanks for the update on the dns migration",
  "reminder: submit your timesheet by friday",
  "the ticket for the printer issue is closed",
  "notes from the security review meeting are attached",
  "please approve the firewall rule for the new server",
  "the project report is ready, see the shared folder",
  "the backup job finished without errors last night",
  "let us schedule a call to plan the network upgrade",
];
const STOP = new Set("a an the to and or is are on at of for by it in i you your we us with be will this that from here".split(" "));
const tokens = (t) => t.toLowerCase().match(/[a-z0-9]+/g) || [];
const words = (t) => tokens(t).filter((w) => !STOP.has(w));
function train(spam, normal) {
  const count = { spam: {}, normal: {} };
  [["spam", spam], ["normal", normal]].forEach(([k, list]) => list.forEach((e) => words(e).forEach((w) => { count[k][w] = (count[k][w] || 0) + 1; })));
  const vocab = [...new Set([...Object.keys(count.spam), ...Object.keys(count.normal)])].sort();
  const ts = Object.values(count.spam).reduce((a, b) => a + b, 0), tn = Object.values(count.normal).reduce((a, b) => a + b, 0), V = vocab.length;
  const points = {};
  vocab.forEach((w) => { points[w] = Math.log(((count.spam[w] || 0) + 1) / (ts + V) / (((count.normal[w] || 0) + 1) / (tn + V))); });
  return { count, points, prior: Math.log(spam.length / normal.length), vocab };
}
function check(m, text) {
  let total = m.prior; const rows = [];
  words(text).forEach((w) => { const p = m.points[w]; rows.push([w, p]); if (p !== undefined) total += p; });
  return { rows, total, chance: 1 / (1 + Math.exp(-total)) };
}
const CUTOFF = 0.5;
const LEET = { "0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s" };
function clean(text) {
  let t = text.toLowerCase();
  t = t.replace(/\b(?:[a-z0-9@$!][ .\-_*]){2,}[a-z0-9@$!]\b/g, (s) => s.replace(/[ .\-_*]/g, ""));
  return t.replace(/[0134578@$]/g, (c) => LEET[c] || c);
}
const GOOD = ["meeting", "agenda", "review", "report", "team", "thanks", "project", "network"];
function misspell(w) {
  for (const [a, b] of [["e", "3"], ["a", "4"], ["i", "1"], ["o", "0"], ["s", "5"]]) if (w.includes(a)) return w.replace(a, b);
  return w + "z";
}
const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
function misspellStep(m, t) {
  const ws = words(t).filter((w) => (m.points[w] || 0) > 0);
  if (!ws.length) return null;
  const worst = ws.reduce((a, b) => (m.points[b] > m.points[a] ? b : a));
  const nw = misspell(worst);
  return { t: t.replace(new RegExp("\\b" + esc(worst) + "\\b"), nw), what: "misspell " + worst + " → " + nw };
}
function addStep(t, n) { const g = GOOD[n % GOOD.length]; return { t: t + " " + g, what: "add normal word '" + g + "'" }; }
function fool(m, text, useClean, max = 12) {
  const look = useClean ? clean : (s) => s;
  let t = text; const steps = [];
  for (let i = 0; i < max; i++) {
    if (check(m, look(t)).chance < CUTOFF) break;
    const s = misspellStep(m, t) || addStep(t, steps.length);
    t = s.t; steps.push(s.what);
  }
  return { t, steps, chance: check(m, look(t)).chance };
}
window.SpamLab = { train, check, clean, fool, SPAM, NORMAL };

