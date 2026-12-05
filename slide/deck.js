const stage = document.querySelector('.stage');
const slides = [...stage.querySelectorAll('.slide')];
const fill = stage.querySelector('.fill');
const count = stage.querySelector('.count');
const prevBtn = stage.querySelector('[data-prev]');
const nextBtn = stage.querySelector('[data-next]');
let at = 0, step = 0;

const fit = () => stage.style.setProperty('--scale', Math.min(innerWidth / 1920, innerHeight / 1080));
const steps = i => [...slides[i].querySelectorAll('[data-step]')];

function show(i, s = 0) {
  const changed = !slides[i].classList.contains('is-on');
  at = i; step = s;
  slides.forEach((el, n) => {
    el.classList.toggle('is-on', n === i);
    if (n !== i) el.querySelectorAll('video').forEach(v => v.pause());
  });
  steps(i).forEach((el, n) => el.classList.toggle('is-shown', n < s));
  if (changed) {
    slides[i].querySelectorAll('.slot video, .gallery video').forEach(v => v.play().catch(() => {}));
  }
  fill.style.transform = `scaleX(${(i + 1) / slides.length})`;
  count.textContent = `${i + 1}/${slides.length}`;
  prevBtn.disabled = i === 0 && s === 0;
  nextBtn.disabled = i === slides.length - 1 && s === steps(i).length;
  history.replaceState(null, '', `#${i + 1}`);
}
const next = () => step < steps(at).length ? show(at, step + 1) : at < slides.length - 1 && show(at + 1);
const prev = () => step > 0 ? show(at, step - 1) : at > 0 && show(at - 1, steps(at - 1).length);

/* Slide 1: wall of vertical carousels. Only the clips on screen play. */
const CLIPS = [
  ['talk-1', '@warodomdotcom'], ['motion-5', '@scroll.engineer'], ['ai-3', 'Fox-Funnels'],
  ['yolk-1', 'IG @datayolk.official'], ['motion-2', '@promptkub'], ['motion-3', 'Bologu'],
  ['motion-1', 'IG @peterpan.oun'], ['ai-4', 'Fox-Funnels'], ['talk-2', '@warodomdotcom'],
  ['yolk-2', 'IG @datayolk.official'], ['motion-4', 'Bologu'], ['motion-6', '@scroll.engineer'],
  ['ai-5', 'Fox-Funnels'],
];
const COLS = 6, PER_COL = 3;
const wall = document.querySelector('.wall');
const watch = new IntersectionObserver(list => list.forEach(({ target, isIntersecting }) => {
  if (isIntersecting) target.play().catch(() => {}); else target.pause();
}));
for (let c = 0; c < COLS; c++) {
  const cards = Array.from({ length: PER_COL }, (_, r) => {
    const [file, who] = CLIPS[(c * PER_COL + r) % CLIPS.length];
    return `<figure class="card clip"><div class="screen"><video data-src="media/hook-${file}.mp4" muted loop playsinline preload="auto"></video></div><figcaption class="card__cap"><span>${who}</span></figcaption></figure>`;
  }).join('');
  /* the set is repeated so the loop has no seam */
  wall.insertAdjacentHTML('beforeend', `<div class="col">${cards}${cards}</div>`);
}
wall.querySelectorAll('video').forEach(v => watch.observe(v));

/* Drop any media whose file is missing, so the placeholder label shows */
document.querySelectorAll('.slot img, .slot video, .screen video').forEach(m => {
  const drop = () => m.remove();
  m.addEventListener('error', drop);
  m.src = m.dataset.src;
});

addEventListener('keydown', e => {
  if (e.metaKey || e.ctrlKey) return;
  if (['ArrowRight', 'ArrowDown'].includes(e.key)) { e.preventDefault(); next(); }
  else if (['ArrowLeft', 'ArrowUp'].includes(e.key)) { e.preventDefault(); prev(); }
  else if (e.key === 'f') document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
  else if (e.key === 'h') stage.classList.toggle('is-clean');
});
/* only the on-screen arrows change slide; drop focus after a mouse click so Space/Enter do not repeat it */
stage.addEventListener('click', e => {
  const button = e.target.closest('[data-prev], [data-next]');
  if (!button) return;
  button.hasAttribute('data-prev') ? prev() : next();
  if (e.detail) button.blur();
});
addEventListener('resize', fit);
fit();
show(Math.min(Math.max((parseInt(location.hash.slice(1), 10) || 1) - 1, 0), slides.length - 1));
