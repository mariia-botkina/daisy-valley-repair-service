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
