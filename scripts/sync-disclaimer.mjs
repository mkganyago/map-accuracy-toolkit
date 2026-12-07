import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
const source=JSON.parse(readFileSync(new URL('../frontend/src/disclaimer.json',import.meta.url),'utf8'));
const body=source.title+'\n\n'+source.summary+'\n\n'+source.sections.map(s=>s.title+'\n\n'+s.text).join('\n\n')+'\n';
writeFileSync(new URL('../frontend/public/disclaimer.txt',import.meta.url),body);
mkdirSync(new URL('../docs/',import.meta.url),{recursive:true});
writeFileSync(new URL('../docs/DISCLAIMER.md',import.meta.url),'<!-- Generated from frontend/src/disclaimer.json by scripts/sync-disclaimer.mjs. -->\n# '+source.title+'\n\n'+source.summary+'\n\n'+source.sections.map(s=>'## '+s.title+'\n\n'+s.text).join('\n\n')+'\n');
