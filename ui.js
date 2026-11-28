'use strict';
const $ = id => document.getElementById(id);
const labels = {
  submitted: 'Awaiting review', accepted: 'Accepted', picked_up: 'Picked up',
  repairing: 'Being repaired', ready: 'Ready to return', returned: 'Returned', rejected: 'Rejected'
};
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function notice(text, error = false) {
  $('message').textContent = text;
  $('message').classList.toggle('error', error);
}
async function request(path, method = 'GET', data, token = '') {
  const headers = {'Content-Type': 'application/json'};
  if (token) headers.Authorization = 'Bearer ' + token;
  const response = await fetch(path, {method, headers, credentials: 'same-origin', body: data === undefined ? undefined : JSON.stringify(data)});
  const result = await response.json();
  if (!response.ok) {
    const messages = {
      invalid_token: 'This staff token is not valid.',
      sign_in_required: 'Please sign in to your account first.',
      incorrect_email_or_password: 'Email or password is incorrect.',
      email_already_registered: 'This email already has an account. Please sign in.',
      valid_email_name_and_password_10_to_128_required: 'Enter your name, a valid email and a password of 10 to 128 characters.',
      invalid_intake_session: 'This request form has expired. Choose a workshop again.',
      choose_workshop_first: 'Choose a workshop before submitting.',
      staff_access_required: 'This action is only available to workshop staff.',
      ticket_not_found: 'This request was not found in your account.',
      workshop_not_accepting_requests: 'This workshop is not accepting new requests. Please choose another one.',
      valid_plan_required: 'Choose Basic or Plus.',
      plan_downgrade_blocked: `This workshop has ${result.used} active requests. The selected plan allows ${result.limit}. Finish or reject requests before switching.`,
      plan_limit_reached: 'The workshop’s request allowance is full. No request was created.',
      intake_already_submitted: 'This form has already been submitted. Check My requests.',
      photo_limit_reached: 'The picture allowance for this request has been reached.',
      photos_only_before_review: 'Pictures can only be added before the workshop reviews the request.',
      invalid_status_transition: 'This stage is no longer available. Refresh the list.',
      rejection_reason_required: 'Please explain why the repair cannot be accepted.'
    };
    const error = Error(messages[result.error] || result.error || 'Request failed');
    error.status = response.status;
    throw error;
  }
  return result;
}
function decorateFileInput(input) {
  const wrap = el('span', undefined, 'file-picker');
  const summary = el('span', 'No images selected', 'file-summary');
  wrap.append(el('span', 'Choose images', 'choose-files'), summary);
  input.parentNode.insertBefore(wrap, input);
  wrap.append(input);
  input.setAttribute('aria-label', 'Choose pictures');
  input.onchange = () => {
    summary.textContent = input.files.length ? Array.from(input.files).map(f => f.name).join(', ') : 'No images selected';
  };
}
function checkFiles(files, remaining) {
  if (files.length > remaining) throw Error('Pictures you can still add: ' + remaining);
  for (const file of files) {
    if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type) || file.size > 1024 * 1024 || !file.size) {
      throw Error('Use PNG, JPEG or WebP files up to 1 MiB each.');
    }
  }
}
async function uploadPictures(ticketId, files, token) {
  for (const file of files) {
    const data = await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(',')[1]);
      reader.onerror = () => reject(Error('Could not read the image'));
      reader.readAsDataURL(file);
    });
    await request(`/tickets/${ticketId}/photos`, 'POST', {name: file.name, mime_type: file.type, data_base64: data}, token);
  }
}
async function showPictures(parent, ticket, token) {
  for (const photo of ticket.photos) {
    try {
      const data = await request(`/tickets/${ticket.id}/photos/${photo.id}`, 'GET', undefined, token);
      const img = el('img');
      img.className = 'photo';
      img.alt = data.name;
      img.src = `data:${data.mime_type};base64,${data.data_base64}`;
      parent.append(img);
    } catch (error) {
      parent.append(el('p', 'Picture unavailable: ' + error.message));
    }
  }
}
function historyList(ticket) {
  const list = el('ol', undefined, 'customer-history');
  for (const item of ticket.history) {
    list.append(el('li', `${new Date(item.created_at).toLocaleString('en-GB')} — ${labels[item.status]}${item.note ? ': ' + item.note : ''}`));
  }
  return list;
}
document.addEventListener('reset', () => queueMicrotask(() => {
  document.querySelectorAll('.file-summary').forEach(node => node.textContent = 'No images selected');
}));

// Small, self-contained character portraits keep the Smeshariki reference in the UI.
function characterAvatar(character) {
  const portraits = {
    pin: `<svg viewBox="0 0 100 100" aria-hidden="true">
      <g stroke="#493d35" stroke-width="1.7" stroke-linejoin="round">
        <ellipse cx="50" cy="59" rx="34" ry="35" fill="#283e46"/>
        <ellipse cx="50" cy="66" rx="23" ry="25" fill="#fffaf0" stroke="none"/>
        <path d="M17 43Q16 14 46 12Q76 9 83 40L76 48L67 34Q46 28 29 40L23 51Z" fill="#a9623f"/>
        <path d="M20 39L30 40L27 62L18 62Z M74 39L83 40L83 60L75 61Z" fill="#a9623f"/>
        <path d="M28 22Q48 10 66 24" fill="none" stroke="#d49665" stroke-width="4"/>
        <path d="M27 29L75 27" stroke="#5c4133" stroke-width="7"/>
        <rect x="28" y="22" width="20" height="15" rx="5" fill="#d9e8e7" stroke="#77573d" stroke-width="3"/>
        <rect x="53" y="21" width="20" height="15" rx="5" fill="#d9e8e7" stroke="#77573d" stroke-width="3"/>
        <path d="M48 28H53" stroke="#77573d" stroke-width="3"/>
        <ellipse cx="40" cy="47" rx="8" ry="12" fill="#fffaf0"/>
        <ellipse cx="58" cy="46" rx="8" ry="12" fill="#fffaf0"/>
        <ellipse cx="43" cy="49" rx="3" ry="5" fill="#283e46" stroke="none"/>
        <ellipse cx="58" cy="48" rx="3" ry="5" fill="#283e46" stroke="none"/>
        <path d="M36 59Q49 49 65 58L53 71Q46 74 36 59Z" fill="#e9a544"/>
        <path d="M41 59H60" stroke="#b87b35"/>
        <path d="M43 77Q50 82 58 75" fill="none" stroke-linecap="round"/>
      </g></svg>`,
    kopatych: `<svg viewBox="0 0 100 100" aria-hidden="true">
      <g stroke="#6e492d" stroke-width="1.7" stroke-linejoin="round">
        <circle cx="22" cy="35" r="11" fill="#b98049"/><circle cx="79" cy="35" r="11" fill="#b98049"/>
        <circle cx="22" cy="35" r="6" fill="#e2ac75" stroke="none"/><circle cx="79" cy="35" r="6" fill="#e2ac75" stroke="none"/>
        <circle cx="50" cy="59" r="34" fill="#bf874f"/>
        <path d="M18 59L14 66L20 65L18 72L25 69 M82 59L87 66L80 65L82 72L75 69" fill="#bf874f"/>
        <path d="M30 25L34 12Q49 8 62 15L66 28Z" fill="#7c9360"/>
        <path d="M26 27Q47 19 72 29Q61 35 29 33Z" fill="#8da36e"/>
        <path d="M38 16Q48 13 58 18" fill="none" stroke="#a9ba86" stroke-width="3"/>
        <ellipse cx="39" cy="51" rx="8" ry="12" fill="#fffaf0"/>
        <ellipse cx="60" cy="50" rx="8" ry="12" fill="#fffaf0"/>
        <ellipse cx="42" cy="53" rx="3" ry="5" fill="#473a2b" stroke="none"/>
        <ellipse cx="58" cy="52" rx="3" ry="5" fill="#473a2b" stroke="none"/>
        <path d="M31 38L42 36 M57 35L68 38" fill="none" stroke="#6e492d" stroke-width="3" stroke-linecap="round"/>
        <ellipse cx="51" cy="70" rx="18" ry="15" fill="#e1b075" stroke="none"/>
        <ellipse cx="50" cy="64" rx="8" ry="6" fill="#62452f"/>
        <path d="M50 70V76 M39 75Q50 87 63 74" fill="none" stroke-linecap="round"/>
      </g></svg>`
  };
  const names = {pin: 'Pin', kopatych: 'Kopatych'};
  const avatar = el('span', undefined, 'character-avatar character-avatar--' + character);
  if (portraits[character]) {
    avatar.setAttribute('role', 'img');
    avatar.setAttribute('aria-label', names[character] + ' from Smeshariki');
    // Only fixed illustrations above are inserted; no user data goes into markup.
    avatar.innerHTML = portraits[character];
  }
  return avatar;
}
function workshopCredit(name) {
  const line = el('div', undefined, 'workshop-credit');
  const character = name.startsWith('Pin') ? 'pin' : name.startsWith('Kopatych') ? 'kopatych' : null;
  if (character) line.append(characterAvatar(character));
  line.append(el('span', name));
  return line;
}
