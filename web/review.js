import {
  $,
  state as s,
  num,
  esc,
  button,
  select,
  sources,
  api,
  ratings,
  speak,
  refresh,
  toast,
} from './ui.js'

let run,
  timer,
  audio,
  generation = 0
export function practice() {
  const refs = Object.fromEntries(sources(s.words).map((v) => [v, v]))
  return `<section><form id="practice">
    <h2>تمرین آزاد</h2><p>نتیجه در آمار ثبت می‌شود و زمان مرور لغت‌ها تغییر نمی‌کند.</p>
    <div class="pair">
    ${select('mode', 'نوع تمرین', s.modes, 'smart')}
    ${select('source', 'منبع', { '': 'همه', ...refs }, '')}
    ${select('group', 'سطح', { all: 'همه', weak: 'سخت یا فراموش‌شده', new: 'جدید', advanced: 'پیشرفته' })}
    ${select('seconds', 'زمان', { 0: 'آزاد', 30: '۳۰ ثانیه', 60: 'یک دقیقه', 120: 'دو دقیقه' })}
    </div><small>جای خالی به جمله‌ای شامل خود لغت و چندگزینه‌ای به دو معنی متفاوت نیاز دارد.</small>
    <button class="primary">شروع تمرین</button></form></section>`
}
export function stop() {
  generation++
  clearInterval(timer)
  window.speechSynthesis?.cancel()
  run = null
}
export async function begin(options = {}) {
  stop()
  const request = generation
  const seconds = Number(options.seconds || 0)
  delete options.seconds
  const queue = await api('start', { mode: s.settings.mode, ...options })
  if (request !== generation) return
  if (!queue.length) {
    if (options.practice) return toast('لغت کافی نیست. نوع تمرین یا فیلترها را تغییر دهید.')
    $('main').innerHTML =
      `<section class="empty"><h2>${s.forecast[0][1] ? 'برای این نوع مرور لغت کافی نیست.' : 'لغتی برای مرور باقی نمانده.'}</h2>
      <a href="#settings">تنظیم نوع مرور</a> · <a href="#practice">تمرین آزاد</a></section>`
    return
  }
  run = { queue, practice: !!options.practice, correct: 0, total: 0, gain: 0 }
  if (seconds) {
    run.end = Date.now() + seconds * 1000
    timer = setInterval(tick, 250)
  }
  return next()
}
function tick() {
  if (!run?.end) return
  const left = Math.ceil((run.end - Date.now()) / 1000)
  if (left <= 0 && !run.busy) return finish(true)
  if ($('#clock')) $('#clock').textContent = num(Math.max(0, left)) + ' ثانیه'
}
function next() {
  if (!run.queue.length) return finish()
  run.card = run.queue.shift()
  run.hints = 0
  run.stage = 'question'
  render()
  const { mode, word } = run.card
  if (mode === 'listen' || (mode === 'recall' && s.settings.speak)) speak(word.en)
}
async function finish(timed = false) {
  const { total, correct, gain } = run
  stop()
  $('main').innerHTML = `<section class="flash"><h2>${timed ? 'زمان تمام شد' : 'جلسه تمام شد!'}</h2>
    <h1>${num(correct)} پاسخ درست از ${num(total)}</h1><p>${num(gain)} امتیاز گرفتی.</p>
    <a href="#home">بازگشت به خانه</a></section>`
  const oldBadges = Object.keys(s.profile.badges).length
  await refresh()
  if (Object.keys(s.profile.badges).length > oldBadges) toast('نشان جدید گرفتی! دستاوردها رو ببین.')
  document.dispatchEvent(new Event('progress-update'))
}
function controls() {
  const { card, stage, hints, practice, ok } = run
  const { mode, options, intervals, retry } = card
  if (stage === 'result')
    return `<p>${ok ? 'درست بود!' : 'پاسخ اشتباه بود'}</p>${button('next', 'بعدی', 'primary')}`
  if (stage === 'answer')
    return `<div class="grades">${Object.entries(ratings)
      .map(([key, title], i) => {
        const days = intervals[(hints || retry) && i ? 'hard' : key]
        return button(
          key,
          num(i + 1) + ' · ' + title + (practice ? '' : '<small>' + num(days) + ' روز</small>'),
          key,
        )
      })
      .join('')}</div>`
  if (mode === 'choice')
    return `<div class="pair">${options.map((v, i) => button('option' + i, esc(v))).join('')}</div>`
  const hint = button('hint', 'راهنما', 'plain')
  if (mode === 'recall') return button('reveal', 'نمایش پاسخ', 'primary') + hint
  return `<form id="answer"><input dir="ltr" name="answer" aria-label="پاسخ" autocomplete="off" spellcheck="false" required>
    <div>${hint}<button class="primary">بررسی پاسخ</button>${button('skip', 'نمی‌دانم', 'plain')}</div></form>`
}
function render() {
  const { card, stage, queue, total, practice } = run
  const { mode, word: w, prompt } = card
  const question = stage === 'question'
  const text = question ? { listen: 'گوش کن و بنویس', type: w.fa, cloze: prompt }[mode] || w.en : w.en
  const size = total + queue.length + Number(stage !== 'result')
  $('main').innerHTML = `<section class="flash">
    <div class="row"><small>${practice ? 'تمرین' : 'مرور'} · ${s.modes[mode]} · ${num(Math.min(total + 1, size))} از ${num(size)}</small>
      <b id="clock"></b><a href="#home">خروج</a></div>
    <progress max="${size}" value="${total}"></progress>
    <h1 dir="auto">${esc(text)}</h1>
    ${!question || ['listen', 'recall', 'choice'].includes(mode) ? button('say', 'تلفظ', 'plain', 'audio') : ''}
    ${question ? '<p id="hint" dir="auto"></p>' : `<h2>${esc(w.fa)}</h2><p dir="ltr">${esc(w.example)}</p><p dir="ltr">${esc(w.ipa)} ${esc(w.definition)}</p>`}
    ${controls()}</section>`
  $('#answer input')?.focus()
  tick()
}
function sound(ok) {
  if (!s.settings.sound || !window.AudioContext) return
  audio ||= new AudioContext()
  const tone = audio.createOscillator(),
    volume = audio.createGain()
  tone.frequency.value = ok ? 760 : 240
  volume.gain.value = 0.06
  volume.gain.exponentialRampToValueAtTime(0.001, audio.currentTime + 0.16)
  tone.connect(volume).connect(audio.destination)
  tone.start()
  tone.stop(audio.currentTime + 0.17)
}
async function grade(rating) {
  const current = run
  const { card, practice, hints, total, correct, queue } = current
  const { word, mode, retry = false } = card
  const ok = rating !== 'again'
  const finishing = !queue.length && total >= 4 && (ok || retry)
  current.busy = true
  try {
    const result = await api('grade', {
      word,
      mode,
      rating,
      practice,
      hints,
      retry,
      finishing,
      perfect: correct === total,
    })
    if (current !== run) return
    if (result.retry) queue.splice(3, 0, { ...result.retry, retry: true })
    run.gain += result.gain
    run.total++
    run.ok = ok
    if (ok) run.correct++
    if (mode === 'recall') await next()
    else {
      run.stage = 'result'
      render()
      if (s.settings.speak) speak(word.en)
    }
    sound(ok)
  } finally {
    current.busy = false
  }
}
export async function action(key) {
  if (!run || run.busy) return
  if (run.end && Date.now() >= run.end) return finish(true)
  const { stage, card } = run
  const { mode, word } = card
  if (key === 'say') return speak(word.en)
  if (stage === 'result' && key === 'next') return next()
  if (stage === 'answer' && Object.hasOwn(ratings, key)) return grade(key)
  if (stage !== 'question') return
  if (key === 'hint') {
    const text = mode === 'recall' ? word.fa : word.en
    run.hints = Math.min(run.hints + 1, Math.max(1, text.length - 1))
    $('#hint').textContent = text.slice(0, run.hints) + '…'
    $('#answer input')?.focus()
  }
  if (key === 'reveal') {
    run.stage = 'answer'
    render()
  }
  if (key === 'skip') return grade('again')
  if (key === 'check')
    return grade(
      $('#answer input').value.trim().toLowerCase() === word.en.toLowerCase() ? 'good' : 'again',
    )
  if (key.startsWith('option'))
    return grade(card.options[Number(key.slice(6))] === word.fa ? 'good' : 'again')
}
export function shortcut(e) {
  if (!run || e.target.matches('input,select,textarea') || e.repeat || e.ctrlKey || e.altKey) return
  const digit = '1234۱۲۳۴'.indexOf(e.key)
  if (digit >= 0 && run.stage === 'answer') return action(Object.keys(ratings)[digit % 4])
  if (
    [' ', 'Enter'].includes(e.key) &&
    (run.stage === 'result' || (run.stage === 'question' && run.card.mode === 'recall'))
  ) {
    e.preventDefault()
    return action(run.stage === 'result' ? 'next' : 'reveal')
  }
}
