import fs from 'node:fs';import assert from 'node:assert/strict';
import init,{rasterFromArray} from '../frontend/node_modules/terrio-js/terrio.js';
import {previewRaster} from '../frontend/src/geoOperations.js';import {mapPreview,projectCoordinates} from '../frontend/src/mapOperations.js';
await init({module_or_path:fs.readFileSync(new URL('../frontend/node_modules/terrio-js/terrio_bg.wasm',import.meta.url))});
const n=40,values=Uint8Array.from({length:n*n},(_,i)=>i%n<20?1:2),t=[25,.01,.003,-25,.002,-.01],r=rasterFromArray(values,n,n,new Float64Array([25,.01,0,-25,0,-.01]),'EPSG:4326');
const p={...await previewRaster(r),transform:t},m=mapPreview({preview:p,crs:'EPSG:4326'});assert.equal(m.rgba.length,m.width*m.height*4);assert.equal(p.legend.length,2);
for(const [col,row] of [[5,5],[30,5],[5,30],[30,30]]){const lon=t[0]+t[1]*(col+.5)+t[2]*(row+.5),lat=t[3]+t[4]*(col+.5)+t[5]*(row+.5),x=6378137*lon*Math.PI/180,y=6378137*Math.log(Math.tan(Math.PI/4+lat*Math.PI/360)),a=Math.floor((x-m.extent[0])/(m.extent[2]-m.extent[0])*m.width),b=Math.floor((m.extent[3]-y)/(m.extent[3]-m.extent[1])*m.height),color=m.rgba.slice((b*m.width+a)*4,(b*m.width+a)*4+4);assert.deepEqual(color,p.legend.find(l=>l.value===(col<20?1:2)).color)}
const native=projectCoordinates({coordinates:[[25,-25]],sourceCRS:'EPSG:4326',targetCRS:'EPSG:3857'});assert(Math.abs(native[0][0]-6378137*25*Math.PI/180)<.001);
const transparent=mapPreview({preview:{...p,rgba:p.rgba.map((v,i)=>i%4===3?0:v)},crs:'EPSG:4326'});assert(transparent.rgba.every((v,i)=>i%4!==3||v===0));
assert.throws(()=>mapPreview({preview:p,crs:''}),/coordinate system/);assert.throws(()=>mapPreview({preview:{...p,transform:[0,.01,0,89,0,-.01]},crs:'EPSG:4326'}),/latitude range/);
console.log('Real Terrio display reprojection: rotated affine alignment, analytic Mercator coordinates, class colours, alpha transparency and invalid/polar CRS handling passed.');
