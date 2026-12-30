// A made-up review factory's data, in the shapes of references/dashboard.md. Also what to publish to try the page out.
const ago = hours => new Date(Date.now() - hours * 36e5).toISOString();
const pr = n => `https://github.com/acme/shop/pull/${n}`;
module.exports = () => ({
  answers: {},
  page: {
    config: {title: 'Review factory', task: {one: 'PR', many: 'PRs'},
      layout: [{id: 'pace', zone: 'top'}, {id: 'board', zone: 'side'}, {id: 'finished', zone: 'side'}, {id: 'weeks', zone: 'main'}, {id: 'areas', zone: 'main'}]},
    status: {state: 'running', session: 'https://claude.ai/code/session_demo', wake: 'trig_demo', read: ago(1), lastPass: ago(0.4), nextPass: ago(-0.6)},
    board: {at: ago(0.4), moreNew: 0,
      stages: [{id: 'new', label: 'New', by: 'queue'}, {id: 'ready', label: 'Up next', by: 'queue'}, {id: 'review', label: 'Being reviewed', by: 'factory'}, {id: 'ok', label: 'Waits for your OK', by: 'you'}, {id: 'author', label: 'Waits for the author', by: 'others'}],
      tasks: [
        {id: '#52', title: 'Cart: keep the coupon after a reload', url: pr(52), stage: 'review', since: ago(0.5), what: 'Runs the tests it adds'},
        {id: '#48', title: 'Checkout: new address form', url: pr(48), stage: 'ok', since: ago(3)},
        {id: '#41', title: 'Orders API: add paging', url: pr(41), stage: 'ok', since: ago(1)},
        {id: '#37', title: 'Search: rank by stock', url: pr(37), stage: 'author', since: ago(150), over: true, what: 'Two comments without an answer. I asked again today', links: [{label: 'review', url: pr(37)}]},
        {id: '#44', title: 'Emails: one template for receipts', url: pr(44), stage: 'author', since: ago(20)},
        {id: '#53', title: 'Upgrade the date picker', url: pr(53), stage: 'ready', since: ago(2)},
        {id: '#54', title: 'Wishlist: share a list by link', url: pr(54), stage: 'new'}],
      closed: [
        {id: '#50', title: 'Fix the typo in the footer', url: pr(50), at: ago(0), result: 'done', why: 'Approved without comments'},
        {id: '#49', title: 'Bump eslint', url: pr(49), at: ago(26), result: 'skipped', why: 'A bot’s PR, which CI merges'},
        {id: '#45', title: 'Product page: lazy images', url: pr(45), at: ago(50), result: 'done', why: 'Merged after one round'},
        {id: '#40', title: 'Remove the old cart', url: pr(40), at: ago(75), result: 'done', why: 'Merged after two rounds'},
        {id: '#39', title: 'Stock badge', url: pr(39), at: ago(76), result: 'done', why: 'Approved'}]},
  },
  cards: {
    48: {type: 'decision', kind: 'Is this right?', status: 'open', askedAt: ago(3), priority: 1, task: '#48', url: pr(48), title: 'Checkout: new address form',
      context: 'The new form drops the second address line. 4% of last month’s orders used it, and couriers print it on the label.\n\nThe description doesn’t say whether that is on purpose.',
      question: 'Should the second address line stay?',
      options: [{id: 'keep', label: 'Ask them to keep it', detail: 'Blocks the merge until the field is back.', recommended: true}, {id: 'drop', label: 'It can go', detail: 'I approve the PR and mention it in the review.'}, {id: 'other', label: 'Something else', detail: 'Say what in a note.', needsNote: true}],
      images: [{src: '/_blob/before', caption: 'Today'}, {src: '/_blob/after', caption: 'After the change'}]},
    41: {type: 'decision', kind: 'Post a review', status: 'open', askedAt: ago(1), priority: 2, task: '#41', url: pr(41), title: 'Orders API: add paging',
      context: 'No bugs found. The tests cover the first and the last page. One thing to clear up: a page holds 50 orders here, and 100 everywhere else.',
      question: 'Post this review and approve?', draftLabel: 'The review',
      draft: 'Looks good, and the tests cover both ends.\n\nOne question: the page size is 50 here and 100 in the other endpoints. Is that on purpose?',
      options: [{id: 'send', label: 'Post it', detail: 'Approves the PR with this comment.', recommended: true}, {id: 'comment', label: 'Only comment', detail: 'Posts it without the approval.'}, {id: 'no', label: 'Don’t post it', detail: 'You review this one yourself.'}],
      rule: 'A clean review with questions only is posted without asking.'},
    'factory-drafts': {type: 'decision', kind: 'Setting', status: 'open', askedAt: ago(5), title: 'Draft PRs', context: 'Six draft PRs asked for your review this week. I left them alone until now.', question: 'Should I review draft PRs too?',
      options: [{id: 'no', label: 'Only when they are ready', recommended: true}, {id: 'yes', label: 'Yes, all of them', detail: 'About one more review a day.'}]},
    'note-flaky': {type: 'note', kind: 'Found', status: 'open', askedAt: ago(6), title: 'Three PRs failed on the same test, and none of them caused it', context: '`cart.spec.ts` fails about one run in five since Tuesday. I reran it for each PR and went on. Tell me if I should file an issue.', links: [{label: 'The failing run', url: 'https://github.com/acme/shop/actions'}]},
    'old-1': {type: 'decision', status: 'done', askedAt: ago(30), doneAt: ago(28), task: '#45', url: pr(45), title: 'Product page: lazy images', result: 'You picked “Post it”. Posted, and merged an hour later.'},
  },
  panels: {
    pace: {type: 'numbers', title: 'This week', items: [{name: 'Median wait', value: '1.4 h', detail: '3.1 h the week before'}, {name: 'Reviewed', value: 9, detail: '2 asked for changes'}, {name: 'Bugs caught', value: 3}, {name: 'Oldest open', value: '6 days', detail: '#37', url: pr(37)}]},
    weeks: {type: 'chart', title: 'Reviews by week', about: 'What each review asked for', series: ['Reviewed', 'Changes asked'], points: [{label: 'Nov 30', values: [4, 2]}, {label: 'Dec 7', values: [7, 1]}, {label: 'Dec 14', values: [6, 3]}, {label: 'This week', values: [9, 2]}]},
    areas: {type: 'table', title: 'Where the comments go', columns: ['Area', 'Comments', 'Latest'], rows: [['Checkout', 7, {text: '#48', url: pr(48)}], ['Search', 4, {text: '#37', url: pr(37)}], ['Orders API', 2, {text: '#41', url: pr(41)}]]},
  },
});
