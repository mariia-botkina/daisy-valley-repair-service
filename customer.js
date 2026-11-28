'use strict';
let account = null;
let authVersion = 0;
let intakeSession = null;
let pendingWorkshop = null;
let myRequests = [];

function toggleAuth(registering) {
  $('loginForm').hidden = registering;
  $('registerForm').hidden = !registering;
  $('showLogin').setAttribute('aria-pressed', String(!registering));
  $('showRegister').setAttribute('aria-pressed', String(registering));
}
$('showLogin').onclick = () => toggleAuth(false);
$('showRegister').onclick = () => toggleAuth(true);

async function beginRequest(workshop) {
  if (!account) {
    pendingWorkshop = workshop;
    $('account-area').scrollIntoView({block: 'start'});
    notice('Sign in or create an account to send a request.');
    return;
  }
  const version = authVersion;
  const session = await request('/customer/session', 'POST', {workshop: workshop.slug});
  if (version !== authVersion || !account) return;
  intakeSession = session;
  $('ticketForm').reset();
  $('ticketForm').elements.customer.value = account.name;
  $('ticketForm').elements.contact.value = account.email;
  $('intakeTitle').textContent = 'Send a request to ' + workshop.name;
  $('photoHint').textContent = `Up to ${workshop.photo_limit} pictures, 1 MiB each. You can add more before review.`;
  $('intake').hidden = false;
  $('intake').scrollIntoView({block: 'start'});
  notice('Describe what happened. Your item stays with you until the workshop accepts it.');
}
async function loadDirectory() {
  const data = await request('/workshops');
  $('directory').replaceChildren();
  for (const workshop of data.workshops) {
    const card = el('article');
    const descriptions = {
      pin: 'Scooters, torches and small gadgets. Show Pin the problem before carrying anything over.',
      kopatych: 'Garden tools, household items and small repairs. Kopatych will review your request first.'
    };
    card.append(el('h3', workshop.name), el('p', descriptions[workshop.slug]),
      el('p', workshop.accepting_requests ? 'Accepting repair requests' : 'Not accepting new requests right now', 'availability'));
    const button = el('button', 'Start a request');
    button.type = 'button'; button.disabled = !workshop.accepting_requests;
    button.onclick = async () => {
      button.disabled = true;
      try { await beginRequest(workshop); }
      catch (error) { notice(error.message, true); }
      finally { button.disabled = !workshop.accepting_requests; }
    };
    card.append(button); $('directory').append(card);
  }
}
function showAccount() {
  $('guestAccount').hidden = Boolean(account);
  $('accountDashboard').hidden = !account;
  $('accountProfile').textContent = account ? `${account.name} · ${account.email}` : '';
}
async function loadRequests() {
  const version = authVersion;
  const result = await request('/account/requests');
  if (version !== authVersion || !account) return;
  myRequests = result.tickets;
  renderRequests();
}
function renderRequests() {
  const filter = $('accountFilter').value;
  const visible = myRequests.filter(t => filter === 'all' || (filter === 'active'
    ? ['accepted', 'picked_up', 'repairing', 'ready'].includes(t.status) : t.status === filter));
  $('myRequests').replaceChildren();
  if (!visible.length) $('myRequests').append(el('p', myRequests.length ? 'No requests in this view.' : 'No repair requests yet. Choose a workshop above to send your first one.'));
  for (const ticket of visible) {
    const card = el('article'); card.id = 'request-' + ticket.id;
    const badge = el('p', labels[ticket.status], 'status customer-status');
    badge.dataset.status = ticket.status;
    card.append(el('h3', ticket.title), badge,
      el('p', 'Workshop: ' + ticket.workshop),
      el('p', 'Reference: DVR-' + ticket.id.slice(0, 8).toUpperCase(), 'request-reference'),
      el('p', ticket.description, 'request-body'));
    const details = el('details');
    details.append(el('summary', 'Contact and pickup details'), el('p', 'Customer: ' + ticket.customer),
      el('p', 'Contact: ' + ticket.contact), el('p', 'Address: ' + ticket.address));
    card.append(details, el('h3', 'Repair updates'), historyList(ticket));
    const photos = el('div', undefined, 'customer-photos'); card.append(photos);
    showPictures(photos, ticket, '');
    if (ticket.status === 'submitted' && ticket.photos.length < ticket.photo_limit) {
      const form = el('form');
      const label = el('label', 'Add pictures before review');
      const input = el('input'); input.type = 'file'; input.multiple = true; input.required = true;
      input.accept = 'image/png,image/jpeg,image/webp'; label.append(input); decorateFileInput(input);
      const button = el('button', 'Upload pictures'); form.append(label, button);
      form.onsubmit = async event => {
        event.preventDefault(); button.disabled = true;
        const version = authVersion;
        try {
          checkFiles(input.files, ticket.photo_limit - ticket.photos.length);
          await uploadPictures(ticket.id, input.files, '');
          if (version !== authVersion) return;
          await loadRequests(); notice('Pictures added.');
        } catch (error) { if (version === authVersion) notice(error.message, true); }
        finally { button.disabled = false; }
      };
      card.append(form);
    }
    $('myRequests').append(card);
  }
}
async function importEarlierRequest() {
  const key = sessionStorage.getItem('daisy-customer-key');
  if (!key) return false;
  try {
    await request('/account/claim', 'POST', {tracking_key: key});
    sessionStorage.removeItem('daisy-customer-key');
    return true;
  } catch (error) {
    if (error.status === 404) sessionStorage.removeItem('daisy-customer-key');
    else throw error;
    return false;
  }
}
async function authenticate(form, path) {
  const button = form.querySelector('button'); button.disabled = true;
  try {
    const result = await request(path, 'POST', Object.fromEntries(new FormData(form)));
    account = result.account; authVersion++;
    form.reset(); showAccount();
    const imported = await importEarlierRequest();
    await loadRequests();
    notice(imported ? 'Signed in. Your earlier repair request is now in your account.' : 'You are signed in. Your repair requests are saved here.');
    if (pendingWorkshop) {
      const workshop = pendingWorkshop; pendingWorkshop = null;
      await beginRequest(workshop);
    }
  } catch (error) { notice(error.message, true); }
  finally { button.disabled = false; }
}
$('loginForm').onsubmit = event => { event.preventDefault(); authenticate(event.target, '/account/login'); };
$('registerForm').onsubmit = event => { event.preventDefault(); authenticate(event.target, '/account/register'); };
$('signOut').onclick = async () => {
  $('signOut').disabled = true;
  try {
    await request('/account/logout', 'POST');
    authVersion++; account = null; intakeSession = null; pendingWorkshop = null; myRequests = [];
    $('myRequests').replaceChildren(); $('receipt').hidden = true; $('intake').hidden = true;
    $('ticketForm').reset(); showAccount(); notice('You have signed out.');
  } catch (error) { notice(error.message, true); }
  finally { $('signOut').disabled = false; }
};
$('refreshAccount').onclick = async () => {
  try { await loadRequests(); notice('Your requests are up to date.'); }
  catch (error) { notice(error.message, true); }
};
$('accountFilter').onchange = renderRequests;
$('changeWorkshop').onclick = () => { intakeSession = null; $('intake').hidden = true; notice('Choose a workshop above.'); };
$('ticketForm').onsubmit = async event => {
  event.preventDefault();
  if (!intakeSession || !account) return;
  const session = intakeSession, version = authVersion;
  const button = $('submitTicket'); button.disabled = true;
  try {
    checkFiles($('newPhotos').files, session.workshop.photo_limit);
    const ticket = await request('/tickets', 'POST', Object.fromEntries(new FormData(event.target)), session.token);
    let uploadError = null;
    try { await uploadPictures(ticket.id, $('newPhotos').files, ''); }
    catch (error) { uploadError = error; }
    if (version !== authVersion || !account) return;
    $('receiptWorkshop').textContent = `${session.workshop.name} will review your request. Reference: DVR-${ticket.id.slice(0, 8).toUpperCase()}.`;
    $('receipt').hidden = false; $('intake').hidden = true; intakeSession = null;
    event.target.reset(); $('accountFilter').value = 'all';
    await loadRequests(); await loadDirectory();
    $('receipt').scrollIntoView({block: 'start'});
    notice(uploadError ? 'Request sent. You can add any missing pictures in My requests. ' + uploadError.message : 'Request sent. You can follow it in My requests.', Boolean(uploadError));
  } catch (error) { if (version === authVersion) notice(error.message, true); }
  finally { button.disabled = false; }
};
$('viewNewRequest').onclick = () => $('account-area').scrollIntoView({block: 'start'});
decorateFileInput($('newPhotos'));
async function initialiseCustomerPage() {
  await loadDirectory();
  try {
    const result = await request('/account');
    account = result.account; authVersion++; showAccount();
    await importEarlierRequest(); await loadRequests();
  } catch (error) {
    if (error.status !== 401) notice(error.message, true);
    showAccount();
  }
}
initialiseCustomerPage().catch(error => notice(error.message, true));
