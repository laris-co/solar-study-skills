import type {RoofLayout} from '../site.js';

type Selection = {date: Date; time: number; heading: number; photo: RoofLayout};
const dayMs = 86_400_000;

export function mountSunControls(root: HTMLElement, onChange: (selection: Selection) => void) {
  const date = root.querySelector<HTMLInputElement>('#date');
  const day = root.querySelector<HTMLInputElement>('#day');
  const time = root.querySelector<HTMLInputElement>('#time');
  const heading = root.querySelector<HTMLInputElement>('#heading');
  const play = root.querySelector<HTMLButtonElement>('#play');
  const timeOut = root.querySelector('#timeOut');
  const headingOut = root.querySelector('#headingOut');
  const photos = root.querySelectorAll<HTMLInputElement>('[name=photo]');
  if (!(date && day && time && heading && play && timeOut && headingOut && photos.length === 3)) {
    throw new Error('Incomplete sun controls');
  }
  let timer: number | undefined;
  const update = () => {
    if (!date.value) return;
    const [y,m,d] = date.value.split('-').map(Number);
    day.max = String((Date.UTC(y+1,0,1)-Date.UTC(y,0,1))/dayMs);
    day.value = String(1+(Date.UTC(y,m-1,d)-Date.UTC(y,0,1))/dayMs);
    const minutes = time.valueAsNumber;
    timeOut.textContent = [Math.floor(minutes/60), minutes%60].map(n=>String(n).padStart(2,'0')).join(':');
    headingOut.textContent = heading.value + '°';
    const selected = Array.from(photos).find(radio => radio.checked)?.value;
    const photo: RoofLayout = selected === '1' ? 1 : selected === '2' ? 2 : 'birthday';
    onChange({date: new Date(y,m-1,d), time: minutes, heading: heading.valueAsNumber, photo});
  };
  const stop = () => {
    window.clearInterval(timer);
    timer = undefined;
    play.textContent = '▶ Play day';
  };
  play.onclick = () => {
    if (timer !== undefined) return stop();
    time.valueAsNumber = 300;
    update();
    play.textContent = 'Ⅱ Pause';
    timer = window.setInterval(() => {
      time.valueAsNumber += 5;
      update();
      if (time.valueAsNumber >= 1140) stop();
    }, 90);
  };
  day.oninput = () => {
    const y = Number(date.value.slice(0,4)) || 2026;
    date.value = new Date(Date.UTC(y,0,day.valueAsNumber)).toISOString().slice(0,10);
    update();
  };
  time.oninput = () => {stop(); update();};
  date.oninput = heading.oninput = update;
  for (const radio of photos) radio.onchange = update;
  update();
  return update;
}
