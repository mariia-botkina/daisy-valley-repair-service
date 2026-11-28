'use strict';
let token = '';
let tickets = [];
let plan = null;
const actions = {
  accepted: 'Accept repair', rejected: 'Reject request', picked_up: 'Mark as picked up',
  repairing: 'Start repair', ready: 'Repair finished', returned: 'Mark as returned'
};
async function refresh() {
  const current = token;
  const nextPlan = await request('/me', 'GET', undefined, current);
  const result = await request('/tickets', 'GET', undefined, current);
  const stats = await request('/visits', 'GET', undefined, current);
  if (current !== token) return;
  plan = nextPlan; tickets = result.tickets;
  $('organisation').textContent = plan.name;
  $('staffCharacter').replaceChildren(characterAvatar(plan.id === 'A' ? 'pin' : 'kopatych'));
  $('plan').replaceChildren(...[plan.plan.toUpperCase(), `Active requests: ${plan.used} / ${plan.allowance}`, `Saved requests: ${plan.stored}`,
    `Pictures per request: ${plan.photo_limit}`, `Visit history: ${plan.visit_history_limit}`]
    .map(text => el('span', text, 'plan-chip')));
  $('planSelect').value = plan.plan;
  $('usage').value = plan.used; $('usage').max = plan.allowance;
  $('visitCount').textContent = `Total visits: ${stats.total}. Saved: ${stats.visits.length} of the last ${stats.history_limit}.`;
  $('visits').replaceChildren(...stats.visits.map(v => el('li', new Date(v.created_at).toLocaleString('en-GB'))));
  render();
}
function render() {
  const filter = $('filter').value;
  const visible = tickets.filter(t => filter === 'all' || (filter === 'active'
    ? ['submitted', 'accepted', 'picked_up', 'repairing', 'ready'].includes(t.status) : t.status === filter));
  $('tickets').replaceChildren();
  if (!visible.length) $('tickets').append(el('p', 'No requests in this view yet.'));
  for (const ticket of visible) {
    const current = token;
    const card = el('article');
    const badge = el('p', labels[ticket.status], 'status');
    badge.dataset.status = ticket.status;
    const cardHeading = el('div', undefined, 'request-heading');
    cardHeading.append(el('h3', ticket.title), badge);
    card.append(cardHeading, el('p', ticket.customer, 'ticket-customer'),
      el('p', ticket.description.split('\n')[0], 'ticket-summary'));
    const last = ticket.history[ticket.history.length - 1];
    if (last && last.note) card.append(el('p', 'Workshop note: ' + last.note, 'last-note'));
    const details = el('details');
    details.append(el('summary', 'Request details and history'), el('p', 'Customer: ' + ticket.customer),
      el('p', 'Contact: ' + ticket.contact), el('p', 'Pickup and return: ' + ticket.address),
      el('pre', ticket.description), el('small', 'ID: ' + ticket.id), historyList(ticket));
    card.append(details);
    const photos = el('div', undefined, 'staff-photos'); card.append(photos);
    showPictures(photos, ticket, current);
    if (ticket.next_statuses.length) {
      const form = el('form');
      const label = el('label', 'Repair note (required for rejection)');
      const note = el('input'); note.maxLength = 1000; label.append(note);
      const row = el('div', undefined, 'row');
      const buttons = [];
      for (const status of ticket.next_statuses) {
        const button = el('button', actions[status]);
        button.type = 'button'; button.dataset.status = status; buttons.push(button);
        button.onclick = async () => {
          if (status === 'rejected' && !note.value.trim()) {
            notice('Explain why this repair cannot be accepted.', true); note.focus(); return;
          }
          buttons.forEach(b => b.disabled = true);
          try {
            await request('/tickets/' + ticket.id, 'PATCH', {status, note: note.value}, current);
            await refresh(); notice('Status updated.');
          } catch (error) {
            notice(error.message, true); buttons.forEach(b => b.disabled = false);
          }
        };
        row.append(button);
      }
      form.onsubmit = event => event.preventDefault();
      form.append(label, row); card.append(form);
    }
    $('tickets').append(card);
  }
}
async function enter(value) {
  token = value.trim();
  await refresh();
  sessionStorage.setItem('daisy-staff-token', token);
  $('login').hidden = true; $('workspace').hidden = false;
  notice('Workshop desk opened. Customer requests appear below.');
}
$('demo').onchange = () => $('token').value = $('demo').value;
$('loginForm').onsubmit = async event => {
  event.preventDefault(); const button = event.submitter; button.disabled = true;
  try { await enter($('token').value); }
  catch (error) { token = ''; notice(error.message, true); }
  finally { button.disabled = false; }
};
$('logout').onclick = () => {
  token = ''; tickets = []; plan = null;
  sessionStorage.removeItem('daisy-staff-token'); sessionStorage.removeItem('pin-demo-token');
  $('tickets').replaceChildren(); $('visits').replaceChildren();
  $('workspace').hidden = true; $('login').hidden = false;
  notice('Choose another workshop.');
};
$('refresh').onclick = async () => {
  try { await refresh(); notice('List refreshed.'); }
  catch (error) { notice(error.message, true); }
};
$('filter').onchange = render;
const saved = sessionStorage.getItem('daisy-staff-token') || sessionStorage.getItem('pin-demo-token');
if (saved) enter(saved).catch(error => {
  token = ''; sessionStorage.removeItem('daisy-staff-token'); notice(error.message, true);
});

$('planForm').onsubmit = async event => {
  event.preventDefault();
  const current = token;
  $('changePlan').disabled = true;
  try {
    await request('/plan', 'PATCH', {plan: $('planSelect').value}, current);
    await refresh();
    notice('Workshop plan updated.');
  } catch (error) { notice(error.message, true); }
  finally { $('changePlan').disabled = false; }
};
