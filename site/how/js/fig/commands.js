// A Copy button for every command, and one command that grows with what the reader knows.
import {button, h} from '../lib/ui.js';

export default function mount(root) {
  for (const code of root.querySelectorAll('.cmd code')) {
    const b = button('Copy', async () => {
      try { await navigator.clipboard.writeText(code.textContent); b.textContent = 'Copied'; }
      catch { getSelection().selectAllChildren(code); b.textContent = 'Selected'; }
      setTimeout(() => { b.textContent = 'Copy'; }, 1800);
    });
    code.closest('.cmd').append(b);
  }

  const known = root.querySelector('.extras'), line = known.nextElementSibling.querySelector('code'), command = line.firstChild.data.trim();
  const boxes = [...known.querySelectorAll('input')], start = boxes.find(box => box.value.startsWith('--start')), hum = boxes.find(box => box.dataset.off);
  let wanted = hum.checked;
  known.onchange = () => {
    if (!hum.disabled) wanted = hum.checked;
    hum.disabled = start.checked;                             // the hum can't tell the time better than to 15 s, so the program doesn't ask it then
    hum.checked = wanted && !hum.disabled;
    const said = boxes.filter(box => !box.disabled).map(box => box === hum ? !box.checked && box.dataset.off : box.checked && box.value).filter(Boolean);
    line.replaceChildren(command, ...said.flatMap(words => words.split(/ (?=--)/)).flatMap(part => [' ', h('span', {}, part)]));
  };
}
