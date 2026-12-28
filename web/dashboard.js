import { state as s, num, esc, date, offset, icon, button, select } from './ui.js'

const badges = {
  first_word: 'اولین لغت',
  ten_words: '۱۰ لغت',
  fifty_words: '۵۰ لغت',
  hundred_words: '۱۰۰ لغت',
  first_review: 'اولین مرور',
  reviews_100: '۱۰۰ مرور',
  streak_3: '۳ روز متوالی',
  streak_7: '۷ روز متوالی',
  streak_30: '۳۰ روز متوالی',
  perfect: '۵ مرور یا بیشتر بدون اشتباه',
  master: 'یک لغت در سطح ۵',
  goal: 'تکمیل هدف روزانه',
}
export const pages = {
  home: 'خانه',
  review: 'مرور',
  practice: 'تمرین',
  words: 'لغت‌ها',
  stats: 'آمار',
  trophy: 'دستاوردها',
  settings: 'تنظیمات',
}
const level = () => Math.floor(Math.sqrt(s.profile.xp / 50)) + 1
const title = () =>
  ['تازه‌کار', 'کنجکاو', 'کوشا', 'حرفه‌ای', 'استاد', 'اسطوره'][Math.min(5, level() - 1)]
export function sidebar(page) {
  return `<a href="#home" class="brand"><img width="42" src="/mark.svg" alt="">واژه‌یار</a>
    <nav>${Object.entries(pages)
      .map(
        ([key, label]) =>
          `<a href="#${key}" ${key === page ? 'aria-current="page"' : ''}>${icon(key)}${label}
      ${key === 'review' && s.forecast[0][1] ? `<small>${num(s.forecast[0][1])}</small>` : ''}</a>`,
      )
      .join('')}</nav>
    <a class="user" href="#settings"><strong>${esc(s.profile.name?.[0] || 'و')}</strong>
      <div>${esc(s.profile.name || 'پروفایل من')}<small>سطح ${num(level())} · ${title()}</small></div>${icon('more')}</a>`
}
export function header(page) {
  const name = s.profile.name
  return `<div class="line"><button class="mobile" data-action="menu" aria-label="فهرست">${icon('menu')}</button>
    <div><h1>${page === 'home' ? 'سلام' + (name ? '، ' + esc(name) : '') + '!' : pages[page]}</h1>
    <small>${icon('calendar')}${date(s.today, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })}</small></div></div>
    <div class="line"><button aria-label="تغییر پوسته" data-action="theme">${icon(s.settings.theme === 'dark' ? 'sun' : 'moon')}</button>
    ${button('add', 'افزودن لغت', 'primary', 'add')}</div>`
}
function metric(symbol, label, value, color = '') {
  return `<section class="metric line"><i class="${color}">${icon(symbol)}</i><div><small>${label}</small><b>${value}</b></div></section>`
}
function chart(data) {
  const max = Math.max(1, ...data.map((d) => d[1]))
  return `<div class="chart">${data
    .map(
      ([label, count]) =>
        `<div><b>${num(count)}</b><span style="height:${(count / max) * 95}px"></span><small>${label}</small></div>`,
    )
    .join('')}</div>`
}
const forecast = () =>
  chart(s.forecast.map(([, n], i) => [i ? date(offset(s.today, i), { weekday: 'short' }) : 'امروز', n]))
export function home() {
  const due = s.forecast[0][1],
    done = s.log[s.today]?.[1] || 0,
    goal = s.settings.goal
  const empty = !s.words.length,
    pct = Math.min(100, Math.floor((done / goal) * 100))
  return `<div class="hero-grid">
    <section class="hero">
      <small>${icon('review')} مرور روزانه</small>
      <h2>${empty ? 'اولین لغتت رو اضافه کن' : due ? num(due) + ' لغت برای مرور داری' : 'مرور امروز تموم شد!'}</h2>
      <p>${empty ? 'با ۱۲ لغت نمونه هم می‌تونی شروع کنی.' : due ? 'با چند دقیقه مرور، لغت‌ها رو به خاطر بسپار.' : 'برای یادگیری بیشتر، تمرین آزاد رو امتحان کن.'}</p>
      ${button(empty ? 'starter' : due ? 'daily' : 'practice', (empty ? 'افزودن لغت‌های نمونه' : due ? 'شروع مرور' : 'شروع تمرین') + icon('arrow'), 'primary')}
    </section>
    <section class="goal"><div class="row"><h2>هدف روزانه</h2><a href="#settings" aria-label="ویرایش هدف">${icon('edit')}</a></div>
      <div class="ring" style="--pct:${pct}%"><strong>${num(pct)}٪</strong></div>
      <div><b>${num(done)}</b> از ${num(goal)} مرور</div></section></div>
    <div class="metrics">
      ${metric('words', 'کل لغت‌ها', num(s.words.length) + ' لغت')}
      ${metric('flame', 'روزهای متوالی', num(s.streak) + ' روز', 'orange')}
      ${metric('star', 'امتیاز کل', num(s.profile.xp) + ' امتیاز', 'purple')}
    </div>
    <div class="pair">
      <section><div class="row"><h2>برنامه مرور</h2><small>۷ روز آینده</small></div>${forecast()}</section>
      <section><div class="row"><h2>آخرین لغت‌ها</h2><a href="#words">مشاهده همه ${icon('more')}</a></div>
      ${
        s.words
          .slice(-4)
          .reverse()
          .map(
            (w) => `<div class="recent">
        <button data-action="audio" data-id="${esc(w.id)}" aria-label="تلفظ ${esc(w.en)}">${icon('audio')}</button>
        <button data-action="detail" data-id="${esc(w.id)}"><b dir="ltr">${esc(w.en)}</b><span dir="rtl">${esc(w.fa)}</span></button>
      </div>`,
          )
          .join('') || '<p class="empty">هنوز لغتی اضافه نکردی.</p>'
      }
      </section>
    </div>`
}
export function stats() {
  const [correct, total] = Object.values(s.log).reduce(([a, b], [x, y]) => [a + x, b + y], [0, 0])
  const days = Array.from({ length: 91 }, (_, i) => offset(s.today, i - 90))
  return `<div class="metrics">${metric('review', 'کل مرورها', num(total))}
    ${metric('tick', 'دقت پاسخ‌ها', total ? num(Math.round((100 * correct) / total)) + '٪' : '—', 'purple')}
    ${metric('flame', 'بهترین زنجیره', num(s.profile.best_streak) + ' روز', 'orange')}</div>
    <section><h2>فعالیت ۱۳ هفته اخیر</h2><div class="calendar">
    ${days
      .map((d) => {
        const n = s.log[d]?.[1] || 0
        return `<span title="${date(d)} · ${num(n)} مرور" style="--intensity:${Math.min(1, 0.24 + n / 15)}" class="${n ? 'active' : ''}"></span>`
      })
      .join('')}</div></section>
    <div class="pair"><section><h2>مرورهای هفته گذشته</h2>
    ${chart(days.slice(-7).map((d) => [date(d, { weekday: 'short' }), s.log[d]?.[1] || 0]))}</section>
    <section><h2>تعداد لغت‌ها در هر سطح</h2>${chart(Array.from({ length: 7 }, (_, i) => [num(i), s.words.filter((w) => w.level === i).length]))}</section></div>
    <section><h2>برنامه مرور</h2>${forecast()}</section>`
}
export function trophy() {
  const p = s.profile
  return `<section><h2>سطح ${num(level())} · ${title()}</h2>
    ${num(p.xp)} امتیاز · ${num(50 * level() ** 2 - p.xp)} امتیاز تا سطح بعد</section>
    <div class="metrics">${Object.entries(badges)
      .map(([k, v]) =>
        metric('trophy', v, p.badges[k] ? date(p.badges[k]) : 'قفل', p.badges[k] ? 'orange' : 'muted'),
      )
      .join('')}</div>`
}
export function settings() {
  const c = s.settings
  return `<section><form id="settings"><div class="pair">
    <label>نام<input name="name" value="${esc(s.profile.name)}"></label>
    ${select('theme', 'پوسته', { light: 'روشن', dark: 'تیره' }, c.theme)}
    <label>هدف روزانه<input name="goal" type="number" min="1" max="10000" required value="${Number(c.goal)}"></label>
    <label>تعداد لغت در جلسه (۰ یعنی همه)<input name="limit" type="number" min="0" max="10000" required value="${Number(c.limit)}"></label>
    ${select('mode', 'نوع مرور', s.modes, c.mode)}
    <div>${[
      ['sound', 'صدای پاسخ'],
      ['speak', 'تلفظ خودکار'],
    ]
      .map(
        ([k, l]) =>
          `<label class="line"><input type="checkbox" name="${k}" ${c[k] ? 'checked' : ''}>${l}</label>`,
      )
      .join('')}</div>
    </div><button class="primary">ذخیره تنظیمات</button></form></section>
    ${s.desktop ? `<section><h2>یادآوری و میانبر</h2><div class="line wrap">
    ${button('startup', s.startup ? 'غیرفعال کردن یادآوری ورود' : 'فعال کردن یادآوری ورود')}
    ${button('notification', 'تست نوتیف')}${button('shortcut', 'ساخت میانبر')}</div></section>` : ''}
    <section><h2>پشتیبان‌گیری و بازیابی</h2><p dir="ltr">${esc(s.folder)}</p><div class="line wrap">
    ${s.desktop ? button('folder', 'پوشه') : ''}${button('backup', 'ذخیره نسخه پشتیبان')}${button('restore', 'بازیابی')}
    <input type="file" id="restore" accept=".sqlite3" hidden></div></section>`
}
