import { mkdirSync, copyFileSync } from 'node:fs';
const target = new URL('../frontend/public/python/', import.meta.url);
mkdirSync(target, { recursive: true });
copyFileSync(new URL('../backend/engine.py', import.meta.url), new URL('engine.py', target));
