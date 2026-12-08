import {copyFileSync,mkdirSync} from 'node:fs';
const root=new URL('../frontend/node_modules/terrio-js/',import.meta.url),out=new URL('../frontend/public/third-party/terrio/',import.meta.url);mkdirSync(out,{recursive:true});
for(const file of ['LICENSE','NOTICE','LICENSE-THIRD-PARTY.md'])copyFileSync(new URL(file,root),new URL(file,out));
