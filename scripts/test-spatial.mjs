/** Actual Terrio WASM I/O + independent geometric expectations. No mock file readers. */
import fs from 'node:fs';import assert from 'node:assert/strict';
import init,{open,fromGeoJSON,rasterFromArray,transformPoints} from '../frontend/node_modules/terrio-js/terrio.js';
import {pixelAt,sampleFeatures,matchedPairs} from '../frontend/src/spatialCore.js';
await init({module_or_path:fs.readFileSync(new URL('../frontend/node_modules/terrio-js/terrio_bg.wasm',import.meta.url))});
const out='/tmp/map-spatial-tests';fs.mkdirSync(out,{recursive:true});
function feature(x,y,ref=1,extra={}){return {type:'Feature',properties:{ref_class:ref===''?null:String(ref),...extra},geometry:{type:'Point',coordinates:[x,y]}}}
const transform=[10,1,0,12,0,-1];
const r=rasterFromArray(new Uint8Array([1,2,0,3,4,5,5,4,3,0,2,1]),3,2,new Float64Array(transform),'EPSG:4326',0);
assert.equal(r.count,2);
const bytes=r.toBytes('classes.tif',{compress:'DEFLATE'});fs.writeFileSync(out+'/classes.tif',bytes);
const raster=open(bytes,'classes.tif');
const fc={type:'FeatureCollection',features:[feature(10.5,11.5,1),feature(11.5,11.5,2),feature(12.5,11.5,1),feature(13,12,1),feature(10.5,10.5,''),{type:'Feature',properties:{ref_class:'1'},geometry:null},feature(11.5,10.5,4),feature(11.5,10.5,5)]};
for(const format of ['points.geojson','points.gpkg','points.shp.zip','points.fgb','points.parquet']){
 const ds=fromGeoJSON(fc,'points'),b=ds.toBytes(format,{});fs.writeFileSync(out+'/'+format,b);const reopened=open(b,format);const result=await sampleFeatures({raster,features:reopened.toGeoJSON(0).features,referenceField:'ref_class',sourceCRS:'EPSG:4326',targetCRS:'EPSG:4326',transformPoints});
 assert.equal(result.included,4,format);assert.equal(result.counts.nodata_or_masked,1,format);assert.equal(result.counts.outside_raster,1,format);assert.equal(result.counts.missing_reference,1,format);assert.equal(result.counts.not_a_point,1,format);assert.equal(result.duplicatePixels,1,format);assert.deepEqual(result.samples.map(s=>s.map_value),[1,2,4,4]);
 const next=await sampleFeatures({raster,features:reopened.toGeoJSON(0).features,referenceField:'ref_class',sourceCRS:'EPSG:4326',targetCRS:'EPSG:4326',transformPoints,band:2});assert.deepEqual(next.samples.map(s=>s.map_value),[5,4,3,2,2]);
 ds.free();reopened.free();
}
const zero=rasterFromArray(new Uint8Array([0,1]),2,1,new Float64Array([0,1,0,1,0,-1]),'EPSG:4326');
assert.equal((await sampleFeatures({raster:zero,features:[feature(.5,.5,0),feature(1.5,.5,1)],referenceField:'ref_class',sourceCRS:'EPSG:4326',targetCRS:'EPSG:4326',transformPoints})).included,2);
assert.equal((await sampleFeatures({raster:zero,features:[feature(.5,.5,0)],referenceField:'ref_class',sourceCRS:'EPSG:4326',targetCRS:'EPSG:4326',transformPoints,nodataOverride:0})).included,0);
const rot=[100,2,.4,200,.3,-2];for(let row=0;row<4;row++)for(let col=0;col<4;col++){const x=rot[0]+rot[1]*(col+.5)+rot[2]*(row+.5),y=rot[3]+rot[4]*(col+.5)+rot[5]*(row+.5);assert.deepEqual(pixelAt(rot,x,y,4,4),{col,row});}
assert.equal(pixelAt(transform,13,11,3,2),null);assert.equal(pixelAt(transform,10,10,3,2),null);assert.deepEqual(pixelAt(transform,10,12,3,2),{col:0,row:0});
assert.throws(()=>pixelAt([0,0,0,0,0,0],0,0,3,2),/invalid/);
await assert.rejects(()=>sampleFeatures({raster,features:fc.features,referenceField:'ref_class',sourceCRS:'',targetCRS:'EPSG:4326',transformPoints}),/coordinate systems/);
const projected=fromGeoJSON({type:'FeatureCollection',features:fc.features.slice(0,3)},'projected').toBytes('points.gpkg',{tSrs:'EPSG:3857'});fs.writeFileSync(out+'/projected.gpkg',projected);const pv=open(projected,'projected.gpkg');const transformed=await sampleFeatures({raster,features:pv.toGeoJSON(0).features,referenceField:'ref_class',sourceCRS:pv.crs,targetCRS:raster.crs,transformPoints});assert.deepEqual(transformed.samples.map(s=>s.map_value),[1,2]);
const pairs=matchedPairs([{id:1,map_value:1,ref_value:'Forest'},{id:2,map_value:2,ref_value:'Forest'},{id:3,map_value:2,ref_value:'Crop'}],{'1':'Forest','2':'Crop'},{});assert.deepEqual(pairs.names,['Crop','Forest']);assert.deepEqual(pairs.matrix,[[1,1],[0,1]]);assert.match(pairs.csv,/map_class/);assert.throws(()=>matchedPairs([{map_value:1,ref_value:1}],{'1':''},{}),/nonempty/);
const root=new URL('../frontend/public/examples/tinigua/',import.meta.url),real=open(fs.readFileSync(new URL('classified.tif',root)),'classified.tif'),points=open(fs.readFileSync(new URL('reference.gpkg',root)),'reference.gpkg');
const example=await sampleFeatures({raster:real,features:points.toGeoJSON(0).features,referenceField:'ref_class',sourceCRS:points.crs,targetCRS:real.crs,transformPoints});assert.equal(example.included,500);assert.equal(example.excluded,0);assert.deepEqual(matchedPairs(example.samples,{},{}).matrix,[[325,0,15],[0,17,0],[7,1,135]]);fs.writeFileSync(out+'/terrio-example-results.json',JSON.stringify(example));
console.log('Terrio GeoTIFF, GeoJSON, GeoPackage, zipped Shapefile, FlatGeobuf and GeoParquet I/O; band selection; NoData/zero; CRS reprojection; rotated affine; exclusions; duplicate pixels; crosswalk; and 500-point published example passed.');
