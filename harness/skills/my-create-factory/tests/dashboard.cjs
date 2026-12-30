// Drives assets/dashboard.html in a headless browser over a fake database, as a user would.
//   node tests/dashboard.cjs [folder for screenshots]
// Needs `playwright` or `playwright-core`, with its own Chromium or an installed Chrome. test_dashboard.py runs it.
const assert = require('assert'), fs = require('fs'), path = require('path');
const load = name => { try { return require(name); } catch { return null; } };
const {chromium} = load('playwright') ?? load('playwright-core');
const PAGE = fs.readFileSync(path.join(__dirname, '../assets/dashboard.html'), 'utf8'), OUT = process.argv[2];
const demo = require('./demo.cjs');

const fake = () => { // the part of claude.ai that the page uses
  const store = window.__store = {cards: {}, answers: {}, panels: {}, page: {}}, subs = [];
  const snap = name => ({docs: Object.keys(store[name]).map(id => ({id, data: () => store[name][id]})), metadata: {fromCache: false}});
  window.__fire = () => subs.forEach(sub => sub());
  window.__calls = [];
  const write = change => new Promise((done, fail) => setTimeout(() => { if (window.__offline) return fail({code: 'unavailable'}); change(); window.__fire(); done(); }, 10));
  const db = {
    collection: name => ({onSnapshot: next => { const sub = () => next(snap(name)); subs.push(sub); setTimeout(sub, 5); }}),
    doc: where => { const [name, id] = where.split('/'); return {set: data => write(() => { store[name][id] = data; }), delete: () => write(() => { delete store[name][id]; })}; },
  };
  window.claude = {use: async name => name === 'db' ? db : {callTool: async (...call) => { window.__calls.push(call); if (window.__noWake) throw {code: 'server_not_connected'}; }}};
};

(async () => {
  const browser = await chromium.launch().catch(() => chromium.launch({channel: 'chrome'}));
  const open = async (seed, options = {}) => {
    const page = await (await browser.newContext({viewport: {width: 1280, height: 1000}, ...options})).newPage();
    page.on('pageerror', error => { console.error('PAGE ERROR', error.message); process.exitCode = 1; });
    await page.addInitScript(fake);
    await page.route('**/*', route => route.request().url() === 'http://factory/' ? route.fulfill({contentType: 'text/html', body: PAGE})
      : /_blob/.test(route.request().url()) ? route.fulfill({contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="300"><rect width="640" height="300" fill="#9bb"/></svg>'}) : route.abort());
    await page.goto('http://factory/');
    await page.evaluate(data => { Object.assign(window.__store, data); window.__fire(); }, seed);
    await page.waitForTimeout(40);
    return page;
  };
  const text = (page, where) => page.textContent(where), settle = page => page.waitForTimeout(60);
  const answers = page => page.evaluate(() => window.__store.answers), calls = page => page.evaluate(() => window.__calls);
  const change = (page, name, id, data) => page.evaluate(([n, i, d]) => { window.__store[n][i] = {...window.__store[n][i], ...d}; window.__fire(); }, [name, id, data]);
  const ids = (page, where) => page.$$eval(where + ' article', all => all.map(one => one.id));
  const shot = async (page, name, full = true) => { if (OUT) await page.screenshot({path: path.join(OUT, name + '.png'), fullPage: full}); };

  // The whole page: decisions first by priority, then notifications.
  const first = demo();
  let page = await open(first);
  assert.equal(await text(page, '#title'), '3 decisions wait for you');
  assert.equal(await text(page, '#name'), 'Review factory');
  assert.deepEqual(await ids(page, '#decisions'), ['card-48', 'card-41', 'card-factory-drafts']);
  assert.deepEqual(await ids(page, '#notes'), ['card-note-flaky']);
  assert.match(await text(page, '#state'), /within about two minutes/);
  await shot(page, 'desktop');

  // An answer carries the edited draft, the note and the rule, moves the focus on, and wakes the factory once.
  await page.fill('#draft-41', 'Looks good. One question: <b>why</b> 50?');
  await page.click('#card-41 .check input');
  await page.click('#card-41 .options button >> nth=0'); await settle(page);
  let a = (await answers(page))['41'];
  assert.deepEqual([a.choice, a.draft, a.remember, a.asked], ['send', 'Looks good. One question: <b>why</b> 50?', true, first.cards['41'].askedAt]);
  assert.equal(await page.evaluate(() => document.activeElement.id), 'card-factory-drafts');
  assert.match(await text(page, '#sent'), /Post it · remember it/);
  let made = await calls(page);
  assert.deepEqual([made.length, made[0][1], made[0][2].trigger_id, made[0][2].enabled], [1, 'update_trigger', 'trig_demo', true]);
  assert.match(await text(page, '#wake'), /within about two minutes/);
  await page.click('#card-factory-drafts .options button >> nth=0'); await settle(page);
  assert.equal((await calls(page)).length, 1, 'a run that is still ahead reads the second answer too');

  // It can be changed until the factory applied it, with what was typed.
  await page.click('#sent .item:has-text("paging") button'); await settle(page);
  assert.equal(await page.inputValue('#draft-41'), 'Looks good. One question: <b>why</b> 50?');
  assert.equal('41' in await answers(page), false);

  // The factory applied it, or asks again: a new `askedAt` voids the old answer and what was typed.
  await change(page, 'cards', 'factory-drafts', {status: 'done', result: 'Drafts stay on.', doneAt: new Date().toISOString()});
  assert.match(await text(page, '#past'), /Drafts stay on\./);
  await change(page, 'cards', '41', {askedAt: '2026-02-01T00:00:00Z', draft: 'A new draft'}); await settle(page);
  assert.equal(await page.inputValue('#draft-41'), 'A new draft');

  // An option that needs a note asks for it first. A card is never redrawn under the user's hands.
  await page.click('#card-48 .options button:has-text("Something else")');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'note-48');
  assert.equal('48' in await answers(page), false);
  await page.keyboard.type('Ask them to split it');
  await change(page, 'cards', '48', {context: 'New words'});
  assert.equal(await page.inputValue('#note-48'), 'Ask them to split it');
  assert.equal(await page.evaluate(() => document.activeElement.id), 'note-48');
  await page.evaluate(() => { window.__offline = true; });
  await page.click('#card-48 .options button:has-text("Something else")'); await settle(page);
  assert.match(await text(page, '#card-48 .error'), /Not saved/);
  await page.evaluate(() => { window.__offline = false; });
  await page.click('#card-48 .options button:has-text("Something else")'); await settle(page);
  assert.deepEqual([(await answers(page))['48'].choice, (await answers(page))['48'].note], ['other', 'Ask them to split it']);

  // "OK" on a notification closes it and wakes nobody; feedback does wake the factory.
  page = await open(demo());
  await page.click('#card-note-flaky button:has-text("OK")'); await settle(page);
  assert.deepEqual([(await calls(page)).length, await page.locator('#sent').isVisible(), await page.locator('#notes').isVisible()], [0, false, false]);
  await page.click('#past summary'); await page.click('#past button'); await settle(page);
  await page.fill('#note-note-flaky', 'File an issue'); await page.click('#card-note-flaky button:has-text("OK")'); await settle(page);
  assert.equal((await calls(page)).length, 1);
  assert.match(await text(page, '#sent'), /“File an issue”/);

  // A wake that fails says so and can be tried again; a factory without one reads at its next pass.
  page = await open(demo()); await page.evaluate(() => { window.__noWake = true; });
  await page.click('#card-41 .options button >> nth=0'); await settle(page);
  assert.match(await text(page, '#wake'), /not read yet/);
  assert.equal((await page.evaluate(() => window.__store.page.wake)).code, 'server_not_connected');
  const status = more => { const seed = demo(); Object.assign(seed.page.status, more); return seed; };
  page = await open(status({wake: undefined})); assert.match(await text(page, '#state'), /at its next pass, at/);
  page = await open(status({state: 'paused'})); assert.match(await text(page, '#state'), /paused/);
  page = await open(status({nextPass: new Date(Date.now() - 3 * 36e5).toISOString()})); assert.match(await text(page, '#state'), /should have run at .* didn’t/);

  // The tasks: by stage, with a way to the card, and as columns when the layout says so.
  page = await open(demo());
  const stages = () => page.$$eval('#panel-board .stage h3', all => all.map(one => one.textContent));
  assert.deepEqual(await stages(), ['Being reviewed 1', 'Waits for your OK 2', 'Waits for the author 2', 'Up next 1', 'New 1']);
  assert.match(await text(page, '#panel-board .over'), /longer than usual/);
  await page.click('#panel-board a:has-text("Go to the card") >> nth=0');
  assert.match(await page.evaluate(() => document.activeElement.id), /^card-4/);
  const wide = demo(); wide.page.config.layout = [{id: 'board', zone: 'bottom', view: 'columns', title: 'The line'}];
  page = await open(wide);
  assert.deepEqual(await stages(), ['New 1', 'Up next 1', 'Being reviewed 1', 'Waits for your OK 2', 'Waits for the author 2']);
  assert.equal(await text(page, '#panel-board h2'), 'The line');
  assert.equal(await page.locator('#panel-finished').count(), 0, 'a layout names the built-in panels it wants');
  assert.equal(await page.locator('#side > section').count(), 3, 'a panel without a place still shows');
  await shot(page, 'columns');

  // Panels of every type, a chart whose numbers can also be read, and an unknown type that says so.
  page = await open(demo());
  assert.match(await text(page, '#panel-pace'), /Median wait1\.4 h/);
  assert.equal(await page.locator('#top #panel-pace').count(), 1);
  assert.match(await text(page, '#panel-weeks .key'), /This week:Reviewed 9/);
  await page.hover('#panel-weeks .bars > div >> nth=0'); assert.match(await text(page, '#panel-weeks .key'), /Reviewed 4Changes asked 2/);
  await page.click('#panel-weeks summary'); assert.equal(await page.locator('#panel-weeks tbody tr').count(), 4);
  assert.match(await text(page, '#panel-finished .key'), /Today:Done 1Skipped 0/);
  await change(page, 'panels', 'odd', {type: 'map', title: 'Odd'}); await settle(page);
  assert.match(await text(page, '#panel-odd'), /can’t show a panel of type “map”/);

  // Whatever a stranger wrote into a task stays text: no markup, no script link, no picture from elsewhere.
  const hostile = demo(), evil = '<img src=x onerror="window.__hacked=1">';
  Object.assign(hostile.page.board.tasks[0], {title: evil, what: evil, url: 'javascript:alert(1)', links: [{label: evil, url: 'javascript:alert(1)'}]});
  Object.assign(hostile.cards['41'], {title: evil, context: evil, draft: evil, question: evil, url: 'javascript:alert(1)', images: [{src: 'https://evil.example/x.png', caption: evil}]});
  hostile.panels.areas.rows.push([evil, {text: evil, url: 'javascript:alert(1)'}]);
  page = await open(hostile);
  assert.deepEqual(await page.evaluate(() => [window.__hacked, document.querySelectorAll('[href^=javascript], img:not([src^="/_blob/"])').length]), [undefined, 0]);
  assert.match(await text(page, '#card-41 h3'), /^<img src=x/);

  // Before the first pass, dark, and on a phone: nothing breaks, nothing scrolls sideways.
  page = await open({}); assert.equal(await text(page, '#title'), 'Nothing waits for you'); assert.match(await text(page, '#state'), /not run yet/);
  for (const [name, options] of [['dark', {colorScheme: 'dark'}], ['phone', {viewport: {width: 360, height: 780}}], ['phone-dark', {viewport: {width: 360, height: 780}, colorScheme: 'dark'}]]) {
    page = await open(demo(), options);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), page.viewportSize().width, name);
    await shot(page, name);
  }
  await browser.close();
  console.log('ok');
})().catch(error => { console.error(error); process.exit(1); });
