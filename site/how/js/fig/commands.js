// A Copy button for every command.
import {button} from '../lib/ui.js';

export default function mount(root) {
  for (const code of root.querySelectorAll('.cmd code')) {
    const b = button('Copy', async () => {
      try { await navigator.clipboard.writeText(code.textContent); b.textContent = 'Copied'; }
      catch { getSelection().selectAllChildren(code); b.textContent = 'Selected'; }
      setTimeout(() => { b.textContent = 'Copy'; }, 1800);
    });
    code.closest('.cmd').append(b);
  }
}
