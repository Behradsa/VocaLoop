export const $ = (selector) => document.querySelector(selector)
export const num = (n) => Number(n).toLocaleString('fa-IR')
export const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
export const date = (day, options = { month: 'long', day: 'numeric' }) =>
  new Date(day + 'T12:00:00').toLocaleDateString('fa-IR', options)
export function offset(day, n) {
  const d = new Date(day)
  d.setUTCDate(d.getUTCDate() + n)
  return d.toISOString().slice(0, 10)
}

const paths = {
  home: 'M3 10 12 3l9 7v10H15v-7H9v7H3z',
  review: 'M4 10a8 8 0 1 1 1 7M4 4v6h6M12 8v5l3 2',
  practice: 'M21 12a9 9 0 1 1-9-9M17 12a5 5 0 1 1-5-5M12 12 21 3M17 3v4h4',
  words: 'M3 4q6-1 9 2 3-3 9-2v15q-6-1-9 2-3-3-9-2zM12 6v15',
  stats: 'M4 20v-7h3v7zM11 20V4h3v16zM18 20V9h3v11z',
  trophy: 'M6 3h12v5a6 6 0 0 1-12 0zM6 5H2q0 7 6 7M18 5h4q0 7-6 7M12 14v6M7 21h10',
  settings:
    'M4 7h3m4 0h9M4 17h9m4 0h3M11 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
  add: 'M5 12h14M12 5v14',
  arrow: 'M20 12H4m7-7-7 7 7 7',
  close: 'M5 5l14 14M5 19 19 5',
  audio: 'M3 9h4l5-5v16l-5-5H3zM16 9q3 3 0 6M19 5q6 7 0 14',
  calendar: 'M4 5h16v16H4zM4 10h16M8 3v4M16 3v4',
  moon: 'M21 13A9 9 0 1 1 11 3a8 8 0 0 0 10 10z',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  flame: 'M12 2q2 6-3 10L6 8C-4 24 25 27 19 12Q18 7 12 2zM12 15q-5 6 0 6 5 0 0-6z',
  star: 'M12 2l3 6 7 1-5 5 1 7-6-3-6 3 1-7-5-5 7-1z',
  tick: 'M4 12l5 5L20 6',
  menu: 'M3 6h18M3 12h18M3 18h18',
  edit: 'M4 16 17 3l4 4-13 13H4zM14 6l4 4',
  more: 'M15 5l-7 7 7 7',
}
export function icon(name) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`
}
export const button = (action, label, cls = '', symbol = '') =>
  `<button type="button" class="${cls}" data-action="${action}">${symbol ? icon(symbol) : ''}${label}</button>`
export const select = (name, label, items, current) =>
  `<label>${label}<select name="${name}">${Object.entries(items)
    .map(([v, t]) => `<option value="${esc(v)}" ${v === current ? 'selected' : ''}>${esc(t)}</option>`)
    .join('')}</select></label>`
export const sources = (words) => [...new Set(words.map((w) => w.source).filter(Boolean))]
export const ratings = { again: 'دوباره', hard: 'سخت', good: 'خوب', easy: 'آسان' }
export const state = {}
export async function api(action, data = {}) {
  const response = await fetch('/api/' + action, {
    method: 'POST',
    headers: { 'X-Vocab': '1' },
    body: data instanceof File ? data : JSON.stringify(data),
  })
  if (!response.ok)
    throw Error(
      action === 'restore'
        ? 'فایل پشتیبان معتبر نیست.'
        : 'عملیات انجام نشد. اطلاعات را بررسی و صفحه را تازه کنید.',
    )
  return action === 'backup' ? response.blob() : response.json()
}
export async function refresh() {
  Object.assign(state, await api('state'))
}
let timeout
export function toast(message) {
  const box = $('dialog[open] output') || $('#toast')
  $('#toast').textContent = ''
  box.textContent = message
  clearTimeout(timeout)
  timeout = setTimeout(() => (box.textContent = ''), 4000)
}
export function modal(title, content) {
  const d = $('dialog')
  d.innerHTML = `<div class="row"><h2>${esc(title)}</h2>${button('close', 'بستن', 'plain', 'close')}</div>${content}<output role="status"></output>`
  d.showModal()
}
export function speak(term) {
  if (!window.speechSynthesis) return toast('مرورگر از پخش صدا پشتیبانی نمی‌کند.')
  speechSynthesis.cancel()
  const utterance = new SpeechSynthesisUtterance(term)
  utterance.lang = 'en-US'
  utterance.onerror = (e) => {
    if (!['interrupted', 'canceled'].includes(e.error)) toast('امکان پخش تلفظ نیست.')
  }
  speechSynthesis.speak(utterance)
}
