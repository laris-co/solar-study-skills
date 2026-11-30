import type {ArrayLayout} from '../site.js';

export type ShadeSummary = {group: ArrayLayout; shaded: number};

export function renderShade(container: HTMLElement, results: ShadeSummary[], daylight: boolean) {
  container.replaceChildren(...results.map(({group,shaded}) => {
    const item = document.createElement('div');
    item.className = 'indicator';
    item.style.borderColor = '#637f91';
    const title = document.createElement('b');
    title.textContent = group.label;
    const state = document.createElement('small');
    const total = group.panels.length;
    state.textContent = daylight
      ? `${shaded === 0 ? 'Clear · ' : ''}${shaded} / ${total} in shade`
      : 'Night · no direct sun';
    item.append(title, state);
    return item;
  }));
}
