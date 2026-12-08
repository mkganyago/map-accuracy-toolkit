import { mkdirSync, copyFileSync } from 'node:fs';
const target = new URL('../frontend/public/python/', import.meta.url);
mkdirSync(target, { recursive: true });
copyFileSync(new URL('../backend/engine.py', import.meta.url), new URL('engine.py', target));

copyFileSync(new URL('../backend/toc.py', import.meta.url), new URL('toc.py', target));

for (const name of ['assessment','resampling']) copyFileSync(new URL(`../backend/${name}.py`,import.meta.url),new URL(`${name}.py`,target));
