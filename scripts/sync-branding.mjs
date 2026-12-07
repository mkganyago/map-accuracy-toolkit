import {readFileSync,mkdirSync,copyFileSync,writeFileSync} from 'node:fs';
const source=new URL('../branding/',import.meta.url);
const brand=JSON.parse(readFileSync(new URL('brand.json',source),'utf8'));
const png=readFileSync(new URL(brand.logoFile,source));
const icon=`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="${brand.symbolViewBox.join(' ')}"><image x="0" y="0" width="${brand.logoWidth}" height="${brand.logoHeight}" xlink:href="data:image/png;base64,${png.toString('base64')}"/></svg>`;
for(const directory of ['../frontend/public/branding/','../qgis/map_accuracy_toolkit/branding/']){
 const target=new URL(directory,import.meta.url);mkdirSync(target,{recursive:true});
 for(const file of ['brand.json',brand.logoFile])copyFileSync(new URL(file,source),new URL(file,target));
 writeFileSync(new URL('symbol.svg',target),icon);
}
writeFileSync(new URL('../frontend/public/favicon.svg',import.meta.url),icon);
writeFileSync(new URL('../qgis/map_accuracy_toolkit/icon.svg',import.meta.url),icon);

writeFileSync(new URL('../frontend/src/brandConfig.json',import.meta.url),JSON.stringify(brand,null,2)+'\n');
