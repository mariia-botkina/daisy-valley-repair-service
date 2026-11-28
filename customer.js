'use strict';
let intakeSession = null;
let trackedKey = '';
let lastCreatedKey = '';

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
    button.type = 'button';
    button.disabled = !workshop.accepting_requests;
    button.onclick = async () => {
      button.disabled = true;
      try {
        intakeSession = await request('/customer/session', 'POST', {workshop: workshop.slug});
        $('ticketForm').reset();
        $('intakeTitle').textContent = 'Send a request to ' + workshop.name;
        $('photoHint').textContent = `Up to ${workshop.photo_limit} pictures, 1 MiB each. You can add more before review.`;
        $('intake').hidden = false;
        $('intake').scrollIntoView({block: 'start'});
        notice('Describe what happened. Your item stays with you until the workshop accepts it.');
      } catch (error) { notice(error.message, true); }
      finally { button.disabled = !workshop.accepting_requests; }
    };
    card.append(button);
    $('directory').append(card);
  }
}
$('changeWorkshop').onclick = () => {
  intakeSession = null;
  $('intake').hidden = true;
  notice('Choose a workshop above.');
};
$('ticketForm').onsubmit = async event => {
  event.preventDefault();
  if (!intakeSession) return;
  const session = intakeSession;
  const button = $('submitTicket');
  button.disabled = true;
  let ticket = null;
  let uploadError = null;
  try {
    checkFiles($('newPhotos').files, session.workshop.photo_limit);
    const data = Object.fromEntries(new FormData(event.target));
    ticket = await request('/tickets', 'POST', data, session.token);
    try { await uploadPictures(ticket.id, $('newPhotos').files, session.token); }
    catch (error) { uploadError = error; }
    lastCreatedKey = session.token;
    sessionStorage.setItem('daisy-customer-key', session.token);
    $('receiptKey').textContent = session.token;
    $('receiptWorkshop').textContent = session.workshop.name + ' will review your request.';
    $('receipt').hidden = false;
    $('intake').hidden = true;
    $('trackingKey').value = session.token;
    intakeSession = null;
    event.target.reset();
    await track(session.token);
    await loadDirectory();
    $('receipt').scrollIntoView({block: 'start'});
    notice(uploadError ? 'Request sent, but some pictures were not uploaded. Add them below. ' + uploadError.message : 'Request sent. Save your tracking key.', Boolean(uploadError));
  } catch (error) {
    notice(error.message, true);
  } finally { button.disabled = false; }
};
async function track(key) {
  const ticket = await request('/customer/request', 'GET', undefined, key.trim());
  trackedKey = key.trim();
  sessionStorage.setItem('daisy-customer-key', trackedKey);
  const card = el('article');
  const badge = el('p', labels[ticket.status], 'status customer-status');
  badge.dataset.status = ticket.status;
  card.append(el('h3', ticket.title), badge, el('p', 'Workshop: ' + ticket.workshop), el('p', 'Customer: ' + ticket.customer),
    el('p', ticket.description), el('h3', 'Repair updates'), historyList(ticket));
  const photos = el('div', undefined, 'customer-photos');
  card.append(photos);
  showPictures(photos, ticket, trackedKey);
  if (ticket.status === 'submitted' && ticket.photos.length < ticket.photo_limit) {
    const form = el('form');
    const label = el('label', 'Add pictures before review');
    const input = el('input');
    input.type = 'file'; input.multiple = true; input.required = true;
    input.accept = 'image/png,image/jpeg,image/webp';
    label.append(input); decorateFileInput(input);
    const button = el('button', 'Upload pictures');
    form.append(label, button);
    form.onsubmit = async event => {
      event.preventDefault(); button.disabled = true;
      const key = trackedKey;
      try {
        // The server enforces the workshop-specific photo allowance.
        checkFiles(input.files, ticket.photo_limit - ticket.photos.length);
        await uploadPictures(ticket.id, input.files, key);
        await track(key);
        notice('Pictures added.');
      } catch (error) { notice(error.message, true); }
      finally { button.disabled = false; }
    };
    card.append(form);
  }
  card.append(el('p', 'Only the workshop can accept, reject or update the repair status.', 'public-note'));
  $('customerTicket').replaceChildren(card);
}
$('trackingForm').onsubmit = async event => {
  event.preventDefault();
  const button = event.submitter; button.disabled = true;
  $('customerTicket').replaceChildren();
  try { await track($('trackingKey').value); notice('Your request is up to date.'); }
  catch (error) { notice(error.message, true); }
  finally { button.disabled = false; }
};
$('viewNewRequest').onclick = async () => {
  try {
    await track(lastCreatedKey);
    $('tracking').scrollIntoView({block: 'start'});
  } catch (error) { notice(error.message, true); }
};
decorateFileInput($('newPhotos'));
loadDirectory().catch(error => notice(error.message, true));
const savedKey = sessionStorage.getItem('daisy-customer-key');
if (savedKey) {
  $('trackingKey').value = savedKey;
  track(savedKey).catch(error => notice(error.message, true));
}
