"""The stand-in for the VW2 server in the browser tests of the approvals page (8 Dec 2026). Before: each test file stood in for the Claude app's
database and file store (`window.claude`).

The page file itself is untouched: `STUB` replaces the browser's `fetch` for the page's four addresses (`…/data`, `…/news`, `…/act`, `…/own`), so the
page's own code for saving, trying again, the news and Send runs in every test. The round is `window.__round`, the saved answers `window.__answers`
(by line id, as before), one small picture for every code `window.__pic`; `window.__zoom` gives a code its large picture or video, `window.__nopic`
lists codes with no picture. `window.__net` steers the stand-in:
  fail     a status for every call (401 = sign-in ended, 500 = server error, -1 = no connection); `failOn` the same for one address ({act: 500})
  message  the sentence of a refusal
  closed   a note: the film is not at the visuals step        busy   true: a helper holds the film
  stale    line ids whose answer is to something that changed since
  sent     the last Send's result (set by a Send)             calls  every call made, in order ('news', 'data', 'act:save', …)
`news(page)` makes the page look for news now (it does so by itself every 5 seconds and when its tab comes to the front).
"""
from pathlib import Path

PAGE = Path(__file__).resolve().parents[1] / 'app' / 'templates' / 'approvals.html'

STUB = """
window.__answers = window.__answers || window.__seed || {};   // `__seed`: answers saved before (a reload)
(function(){
  const real = window.fetch;
  const N = window.__net = Object.assign({fail: 0, failOn: {}, message: '', mark: 1, closed: '', busy: false, stale: [], sent: null, calls: [], who: 'Test operator', hold: null, ticket: null, ticketNote: ''}, window.__net || {});
  const json = (o, status) => Promise.resolve(new Response(JSON.stringify(o), {status: status || 200, headers: {'Content-Type': 'application/json'}}));
  const line = key => ((window.__round || {}).lines || []).find(l => l.key === key) || {line: key};
  const copy = o => JSON.parse(JSON.stringify(o));
  let owns = 0;
  function data(){
    if (N.closed) return {state: 'closed', note: N.closed, mark: String(N.mark)};
    if (N.busy) return {state: 'busy', mark: String(N.mark)};
    const R = copy(window.__round || {lines: []}), codes = new Set(), pictures = {};
    (function walk(o){ if (o && typeof o === 'object') { if (typeof o.code === 'string') codes.add(o.code); Object.values(o).forEach(walk); } })(R);
    codes.forEach(c => { pictures[c] = {thumb: (window.__nopic || []).includes(c) ? '' : (window.__pic || ''), zoom: (window.__zoom || {})[c] || ''}; });
    const mark = JSON.stringify([R.round, R.step, R.open, R.note, R.summary, (R.lines || []).map(l => [l.key, l.item, l.state, l.refused, l.kept])]);
    const out = {state: 'round', round: R, answers: copy(window.__answers), stale: N.stale, who: N.who, lines_mark: mark, sent: N.sent, mark: String(N.mark), pictures: pictures, videos: {}};
    if (N.ticket) { out.ticket = N.ticket; out.ticket_note = N.ticketNote; }
    return out;
  }
  window.fetch = function(url, opt){
    const u = String(url).split('?')[0], act = u.split('/').pop(); opt = opt || {};
    if (!/\\/(data|news|act|own)$/.test(u)) return real.apply(this, arguments);
    const b = typeof opt.body === 'string' ? JSON.parse(opt.body) : {};
    N.calls.push(act + (b.act ? ':' + b.act : ''));
    const f = N.fail || N.failOn[act] || N.failOn[b.act];
    if (f === -1) return Promise.reject(new TypeError('Failed to fetch'));
    if (f) return json({code: 'REFUSED', message: N.message}, f);
    const wait = N.hold ? new Promise(go => { N.release = go; }) : Promise.resolve();   // `hold`: the answer waits until the test calls __net.release()
    return wait.then(() => {
      if (act === 'news') return json({mark: String(N.mark)});
      if (act === 'data') return json(data());
      N.mark++;
      if (act === 'own') { const name = decodeURIComponent((opt.headers || {})['X-File-Name'] || '');
        if (/^fail/.test(name) && !window.__heal) return Promise.reject(new TypeError('Failed to fetch'));   // a file named fail-… does not arrive until the test heals the connection
        owns += 1; return json({id: window.__ownIds ? ('0' + owns).slice(-2).repeat(16) : 'a'.repeat(32), name: name, url: window.__pic}); }
      if (b.act === 'save') { window.__answers[line(b.answer.key).line] = copy(b.answer); return json({answer: b.answer, mark: String(N.mark)}); }
      if (b.act === 'undo') { delete window.__answers[line(b.key).line]; return json({mark: String(N.mark)}); }
      if (b.act === 'send') {
        if (N.ticket) return json({held_ticket: N.ticket, ticket_note: N.ticketNote, mark: String(N.mark)});
        const n = Object.keys(window.__answers).length;
        N.sent = Object.assign({id: 's' + N.mark, at: '2026-12-08T09:00:00+00:00', by: N.who, answers: n, recorded: n, stale: 0, refused: [], handed: false}, N.result || {});
        window.__sent = copy(window.__answers); window.__sentId = b.request_id; window.__answers = {};
        if (window.__after) window.__round = window.__after;   // the round as the server gives it after the Send
        return json(Object.assign({mark: String(N.mark)}, N.sent));
      }
      return json({code: 'BAD_REQUEST', message: 'Unknown action.'}, 400);
    });
  };
})();
"""


def news(page):
    """The page looks for news now, as it does every 5 seconds: used after a test changed the round or the saved answers behind the page's back."""
    page.evaluate("() => { window.__net.mark++; document.dispatchEvent(new Event('visibilitychange')); }")


def settle(page):
    """The round now arrives as the answer to a call (before: with the page itself), so a test that looks at once waits two frames for what the first
    drawing starts: the pictures that load when their row comes into view."""
    page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(r, 40))))")
