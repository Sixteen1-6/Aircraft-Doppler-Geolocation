// Saves an answer as one file that needs nothing else: the scripts of answer.js in one piece, the styles, the two maps
// and the answer itself. It works because the scripts here keep to one simple form of import, one to a line.
const IMPORT = /^import \{([^}]+)\} from '([^']+)';.*$/gm;

async function scripts(entry) {
  const text = new Map(), wanted = new Map(), order = [];
  const load = async url => {
    if (text.has(url)) return;
    text.set(url, '');
    const source = await (await fetch(url)).text();
    text.set(url, source);
    for (const [, names, from] of source.matchAll(IMPORT)) {
      const to = new URL(from, url).href;
      if (!wanted.has(to)) wanted.set(to, new Set());
      for (const n of names.split(',')) wanted.get(to).add(n.trim().split(' as ')[0]);
      await load(to);
    }
    order.push(url);
  };
  wanted.set(entry, new Set(['show']));
  await load(entry);
  return order.map(url => {
    const body = text.get(url).replace(IMPORT, (_, names, from) => `const {${names.replace(/ as /g, ': ')}} = $[${order.indexOf(new URL(from, url).href)}];`)
      .replace(/^export (?=async function|function|const|class)/gm, '').replaceAll('import.meta.url', 'document.baseURI');
    return `$.push((() => {\n${body}\nreturn {${[...wanted.get(url)].join(', ')}};\n})());`;
  }).join('\n').replace(/<\/script/gi, '<\\/script').replace(/<!--/g, '<\\!--');
}

const inside = value => JSON.stringify(value).replace(/</g, '\\u003c');

/** The whole page as text. */
export async function standalone(answer) {
  const here = new URL('.', import.meta.url), read = async name => (await fetch(new URL(name, here))).text();
  const [code, us, states, common, own] = await Promise.all([scripts(new URL('answer.js', here).href), read('../how/data/us.json'), read('states.json'), read('../how/style.css'), read('page.css')]);
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Where the recording was made</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=B612:ital,wght@0,400;0,700;1,400&family=Jost:wght@500;600&display=swap">
<style>${common.replace(/@font-face \{[^}]*\}/, '')}
${own}</style>
</head>
<body>
<main id="answer"></main>
<script type="module">
const files = {'us.json': ${inside(JSON.parse(us))}, 'states.json': ${inside(JSON.parse(states))}};
const fetch = async url => ({ok: true, json: async () => files[String(url).split('/').pop()]});
const $ = [];
${code}
$.at(-1).show(document.getElementById('answer'), ${inside(answer)});
</script>
</body>
</html>
`;
}

export function download(name, content, type) {
  const url = URL.createObjectURL(content instanceof Blob ? content : new Blob([content], {type}));
  Object.assign(document.createElement('a'), {href: url, download: name}).click();
  setTimeout(() => URL.revokeObjectURL(url), 60e3);
}
