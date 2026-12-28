import {
  $,
  state as s,
  num,
  esc,
  date,
  button,
  sources,
  api,
  modal,
  toast,
  ratings,
  refresh,
} from './ui.js'

let sortKey = 'added',
  direction = -1
const labels = {
  en: 'لغت',
  fa: 'معنی فارسی',
  source: 'منبع',
  level: 'سطح',
  next_review: 'مرور بعدی',
  added: 'تاریخ ثبت',
}
export function words() {
  return `<section><div class="line wrap"><input type="search" id="search" placeholder="جستجو در لغت‌ها، معنی و منبع…">
    ${button('bulk', 'افزودن گروهی')}${button('reset', 'بازنشانی')}${button('delete', 'حذف', 'danger')}</div>
    <div class="scroll"><table><thead><tr><th><input type="checkbox" id="all" aria-label="انتخاب همه"></th>
    ${Object.entries(labels)
      .map(([k, v]) => `<th><button data-action="sort" data-id="${k}">${v}</button></th>`)
      .join('')}
    </tr></thead><tbody></tbody></table></div><small id="count"></small></section>`
}
export function rows(key) {
  if (key) {
    direction = key === sortKey ? -direction : 1
    sortKey = key
  }
  const query = $('#search').value.toLowerCase().trim()
  const items = s.words.filter((w) =>
    [w.en, w.fa, w.source, w.example].join(' ').toLowerCase().includes(query),
  )
  items.sort(
    (a, b) => direction * String(a[sortKey] ?? '').localeCompare(String(b[sortKey] ?? ''), 'fa'),
  )
  $('#all').checked = false
  $('tbody').innerHTML = items
    .map(
      (w) => `<tr>
    <td><input type="checkbox" value="${esc(w.id)}" aria-label="${esc(w.en)}"></td>
    <td><button class="plain" dir="ltr" data-action="detail" data-id="${esc(w.id)}">${esc(w.en)}</button></td>
    <td>${esc(w.fa)}</td><td>${esc(w.source || '—')}</td><td>${num(w.level)}</td>
    <td>${w.next_review <= s.today ? 'امروز' : date(w.next_review)}</td><td>${w.added ? date(w.added) : '—'}</td></tr>`,
    )
    .join('')
  $('#count').textContent = num(items.length) + ' لغت'
}
export async function change(action) {
  const ids = [...document.querySelectorAll('tbody :checked')].map((e) => e.value)
  if (!ids.length) return toast('ابتدا لغت‌ها را انتخاب کنید.')
  if (
    !confirm(
      action === 'delete'
        ? 'لغت‌های انتخابی حذف شوند؟'
        : 'سطح و زمان مرور لغت‌های انتخابی بازنشانی شود؟',
    )
  )
    return
  await api('change', { action, ids })
  await refresh()
  rows()
}
export function form(word = {}) {
  const field = (k, label) => `<label>${label}<input name="${k}" value="${esc(word[k])}"
    dir="${k === 'fa' ? 'rtl' : k === 'source' ? 'auto' : 'ltr'}" ${k === 'source' ? 'list="sources"' : ''}
    ${k === 'en' ? 'required autofocus' : ''}></label>`
  modal(
    word.id ? 'ویرایش لغت' : 'افزودن لغت',
    `
    <form id="word" data-id="${esc(word.id)}">
      ${field('en', 'لغت انگلیسی')}
      <div class="line wrap">${button('suggest', 'پیشنهاد محلی')}${button('online', 'جستجوی آنلاین')}
      ${button('pronounce', 'تلفظ', 'plain', 'audio')}</div>
      ${field('fa', 'معنی فارسی')}${field('example', 'مثال')}${field('source', 'منبع')}
      <datalist id="sources">${sources(s.words)
        .map((v) => `<option value="${esc(v)}">`)
        .join('')}</datalist>
      <details><summary>اطلاعات دیکشنری</summary>
      ${Object.entries(s.fields)
        .slice(2)
        .map(([k, v]) => field(k, v))
        .join('')}</details>
      <div class="row"><button class="primary">${word.id ? 'ذخیره' : 'افزودن'}</button>
      ${word.id ? '' : button('bulk', 'افزودن گروهی', 'plain')}</div>
    </form>`,
  )
}
export async function suggest(online = false, quiet = false) {
  const f = $('#word')
  const term = f.elements.en.value.trim()
  if (!term) return toast('لغت انگلیسی را بنویسید.')
  if (online) toast('در حال جستجو…')
  const { fields, failed } = await api('lookup', { term, online })
  if (!f.isConnected || term !== f.elements.en.value.trim()) return
  for (const key of Object.keys(s.fields)) {
    const input = f.elements[key]
    if (fields[key] && (!input.value || input.value === input.dataset.suggestion)) {
      input.value = fields[key]
      input.dataset.suggestion = fields[key]
    }
  }
  if (!quiet)
    toast(
      failed
        ? 'نتیجه آنلاین دریافت نشد.'
        : Object.keys(fields).length
          ? 'پیشنهادها درج شد.'
          : 'پیشنهادی پیدا نشد.',
    )
}
export function bulk() {
  modal(
    'افزودن گروهی',
    `<form id="bulk">
    <label>منبع<input name="source"></label>
    <label>هر لغت در یک سطر<textarea dir="ltr" name="content" rows="6" placeholder="apple = سیب | I eat an apple."></textarea></label>
    <label>یا فایل CSV با ستون‌های لغت، معنی، مثال و منبع<input type="file" accept=".csv" name="csv"></label>
    <button class="primary">افزودن</button></form>${button('starter', 'افزودن ۱۲ لغت نمونه', 'plain')}`,
  )
}
export async function save(f) {
  let result
  if (f.id === 'word') {
    if (!f.dataset.id && !f.elements.fa.value.trim()) await suggest(false, true)
    const row = Object.fromEntries(new FormData(f))
    result = await api('save', { entries: [row], edit: f.dataset.id })
  } else {
    const { csv, source, content } = Object.fromEntries(new FormData(f))
    if (csv.name)
      result = await api('import_csv', {
        source: source || csv.name.replace(/\.csv$/i, ''),
        content: await csv.text(),
      })
    else {
      const entries = content
        .split('\n')
        .filter((l) => l.trim())
        .map((line) => {
          const [en, ...rest] = line.split('=')
          const [fa, ...example] = rest.join('=').split('|')
          return { en, fa, example: example.join('|'), source }
        })
      result = await api('save', { entries })
    }
  }
  if (!result.saved) return toast(result.duplicates ? 'لغت تکراری است.' : 'لغت و معنی را وارد کنید.')
  $('dialog').close()
  toast(
    f.id === 'word'
      ? 'لغت ذخیره شد.'
      : `${num(result.saved)} ثبت شد، ${num(result.duplicates)} تکراری، ${num(result.invalid)} نامعتبر`,
  )
  return true
}
export async function detail(w) {
  const history = await api('history', { id: w.id })
  modal(
    w.en,
    `<div class="row"><h3>${esc(w.fa)}</h3><div class="line">
    <button data-action="audio" data-id="${esc(w.id)}">تلفظ</button>
    <button data-action="edit" data-id="${esc(w.id)}">ویرایش</button></div></div>
    ${Object.entries(s.fields)
      .slice(1)
      .filter(([k]) => w[k])
      .map(([k, label]) => `<p>${label}<br><bdi dir="ltr">${esc(w[k])}</bdi></p>`)
      .join('')}
    <h3>تاریخچه مرور</h3><p>سختی ${num(w.difficulty ?? 5)} از ۱۰ · ${num(w.lapses || 0)} بار فراموشی</p>
    ${
      history
        .map(
          ([time, mode, rating, practice, hints, next]) =>
            `<p>${date(time.slice(0, 10))} · ${practice ? 'تمرین' : 'مرور'} · ${esc(s.modes[mode])} · ${esc(ratings[rating])} · ${num(hints)} راهنما · بعدی ${date(next)}</p>`,
        )
        .join('') || 'هنوز مروری ثبت نشده است.'
    }`,
  )
}
