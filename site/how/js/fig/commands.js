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
  known.onchange = () => line.replaceChildren(command, ...[...known.querySelectorAll(':checked')]
    .flatMap(box => box.value.split(/ (?=--)/)).flatMap(part => [' ', h('span', {}, part)]));
}
