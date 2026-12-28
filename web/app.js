import { $, state as s, api, refresh, toast, speak } from './ui.js'
import { pages, header, sidebar, home, stats, settings, trophy } from './dashboard.js'
import * as library from './library.js'
import * as review from './review.js'

let page,
  daily = false
function chrome() {
  document.documentElement.dataset.theme = s.settings.theme
  $('aside').innerHTML = sidebar(page)
  $('header').innerHTML = header(page)
}
async function route() {
  $('dialog').close()
  document.body.classList.remove('open')
  review.stop()
  const key = location.hash.slice(1)
  page = Object.hasOwn(pages, key) ? key : 'home'
  await refresh()
  chrome()
  window.scrollTo(0, 0)
  if (page === 'review') {
    const options = daily ? { limit: Math.max(0, s.settings.goal - (s.log[s.today]?.[1] || 0)) } : {}
    daily = false
    await review.begin(options)
  } else {
    $('main').innerHTML = {
      home,
      stats,
      settings,
      trophy,
      words: library.words,
      practice: review.practice,
    }[page]()
    if (page === 'words') library.rows()
  }
}
async function configure(values) {
  const { goal, limit, speak, sound, theme, mode } = values
  await api('configure', { goal, limit, speak: !!speak, sound: !!sound, theme, mode, name: values.name })
  await refresh()
  chrome()
}
async function click(e) {
  if (e.target.closest('aside a')) document.body.classList.remove('open')
  if (e.target.closest('nav a[aria-current]') && !$('.flash progress')) {
    e.preventDefault()
    return route()
  }
  if (document.body.classList.contains('open') && !e.target.closest('aside')) {
    document.body.classList.remove('open')
    return
  }
  const b = e.target.closest('button[data-action]')
  if (!b || b.disabled) return
  const { action, id } = b.dataset
  const word = s.words.find((w) => w.id === id)
  b.disabled = true
  try {
    switch (action) {
      case 'menu':
        document.body.classList.toggle('open')
        break
      case 'close':
        $('dialog').close()
        break
      case 'theme':
        await configure({
          ...s.settings,
          name: s.profile.name,
          theme: s.settings.theme === 'dark' ? 'light' : 'dark',
        })
        if ($('#settings')) $('#settings select[name=theme]').value = s.settings.theme
        break
      case 'daily':
        daily = true
        location.hash = 'review'
        break
      case 'practice':
        location.hash = 'practice'
        break
      case 'starter': {
        const { saved } = await api('starter')
        await route()
        toast(saved ? 'لغت‌های نمونه اضافه شدند.' : 'لغت‌ها از قبل ثبت شده‌اند.')
        break
      }
      case 'add':
        library.form()
        break
      case 'bulk':
        library.bulk()
        break
      case 'edit':
        library.form(word)
        break
      case 'sort':
        library.rows(id)
        break
      case 'detail':
        await library.detail(word)
        break
      case 'audio':
        speak(word.en)
        break
      case 'pronounce':
        speak($('#word input').value)
        break
      case 'online':
      case 'suggest':
        await library.suggest(action === 'online')
        break
      case 'reset':
      case 'delete':
        await library.change(action)
        chrome()
        break
      case 'startup':
        await api(action, { enabled: !s.startup })
        await route()
        break
      case 'notification':
      case 'shortcut':
      case 'folder':
        toast((await api(action)) || 'انجام شد.')
        break
      case 'backup': {
        const a = document.createElement('a')
        a.href = URL.createObjectURL(await api('backup'))
        a.download = 'vocab-' + s.today + '.sqlite3'
        a.click()
        setTimeout(() => URL.revokeObjectURL(a.href), 30000)
        break
      }
      case 'restore':
        $('#restore').click()
        break
      default:
        await review.action(action)
    }
  } finally {
    b.disabled = false
  }
}
async function submit(e) {
  e.preventDefault()
  const f = e.target
  if (f.dataset.busy) return
  f.dataset.busy = '1'
  try {
    const data = Object.fromEntries(new FormData(f))
    switch (f.id) {
      case 'word':
      case 'bulk':
        if (await library.save(f)) {
          await refresh()
          chrome()
          if (page === 'words') library.rows()
          if (page === 'home') $('main').innerHTML = home()
        }
        break
      case 'settings':
        await configure(data)
        toast('تنظیمات ذخیره شد.')
        break
      case 'practice':
        await review.begin({ ...data, practice: true })
        break
      case 'answer':
        await review.action('check')
        break
    }
  } finally {
    delete f.dataset.busy
  }
}
async function change(e) {
  if (e.target.id === 'all')
    document.querySelectorAll('tbody input').forEach((el) => (el.checked = e.target.checked))
  if (e.target.id === 'restore') {
    const file = e.target.files[0]
    e.target.value = ''
    if (file && confirm('اطلاعات فعلی با نسخه پشتیبان جایگزین شود؟')) {
      await api('restore', file)
      await route()
      toast('بازیابی انجام شد.')
    }
  }
}
document.addEventListener('keydown', (e) => {
  if ($('dialog').open) {
    if (e.target.matches('#word input[name=en]') && e.key === 'Enter') {
      e.preventDefault()
      library.suggest()
    }
    return
  }
  if (e.key === 'Escape') document.body.classList.remove('open')
  review.shortcut(e)
})
document.addEventListener('input', (e) => {
  if (e.target.id === 'search') library.rows()
  if (e.target.matches('#word input[name=en]')) {
    for (const input of document.querySelectorAll('#word [data-suggestion]')) {
      if (input.value === input.dataset.suggestion) input.value = ''
    }
  }
})
document.addEventListener('click', click)
document.addEventListener('change', change)
document.addEventListener('submit', submit)
document.addEventListener('progress-update', chrome)
window.addEventListener('hashchange', route)
window.addEventListener('unhandledrejection', (e) => toast(e.reason.message))
function heartbeat() {
  api('ping').catch(() => toast('ارتباط قطع شد. برنامه را دوباره اجرا کنید.'))
}
setInterval(heartbeat, 15000)
heartbeat()
route()
