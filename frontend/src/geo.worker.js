import init,{open,openUrl,transformPoints,fromGeoJSON} from 'terrio-js';
import wasmURL from 'terrio-js/terrio_bg.wasm?url';
import {sampleFeatures} from './spatialCore';
import {mapPreview,projectCoordinates} from './mapOperations';
import {rasterSummary,previewRaster,countPopulation,generateSamples} from './geoOperations';
let runtime,raster,vector,rasterName,vectorName,remoteURL='';
async function ready(){if(!runtime)runtime=init({module_or_path:wasmURL}).catch(e=>{runtime=null;throw e});await runtime;}
async function dataset(file){if(!file||file.size>150*1024*1024)throw Error('Select a local geospatial file smaller than 150 MB, or use a remote COG URL. Zip Shapefile components together.');return open(new Uint8Array(await file.arrayBuffer()),file.name);}
function crsText(info){return info?.epsg?'EPSG:'+info.epsg:info?.wkt||'';}
function layerInfo(layer){if(!vector)throw Error('Open the reference vector first.');const info=vector.info(),name=vector.layerNames()[layer];if(!name)throw Error('Select an existing vector layer.');const fc=vector.toGeoJSON(layer);if(fc.features.length>100000)throw Error('Use no more than 100,000 reference features.');const meta=info.layers.find(l=>l.name===name)||info.layers[layer];return {name,index:layer,count:fc.features.length,crs:crsText(meta?.crs),geometry:meta?.geometry_type,fields:[...new Set(fc.features.flatMap(f=>Object.keys(f.properties||{})))],preview:fc.features.slice(0,5).map(f=>f.properties)};}
self.onmessage=async({data:{id,command,payload}})=>{try{await ready();let result;const progress=(done,total)=>self.postMessage({id,progress:{done,total}});
 if(command==='map-preview')result=mapPreview(payload);
 else if(command==='map-transform')result=projectCoordinates(payload);
 else if(command==='raster'||command==='raster-url'){
  let next;
  if(command==='raster-url'){const url=new URL(payload.url);if(!['https:','http:'].includes(url.protocol)||url.username||url.password)throw Error('Enter an HTTP(S) raster URL without embedded login credentials.');next=await openUrl(url.href,{cacheSize:32*1024*1024,fetch:async(input,options)=>{const response=await fetch(input,options);const range=new Headers(options?.headers).get('range');if(range&&response.status===200)throw Error('The server ignored a byte-range request. Use a COG server with HTTP Range and CORS support.');return response;}});if(next.info().type!=='raster'){next.free();throw Error('The URL must identify a georeferenced raster.');}remoteURL=url.href;rasterName=url.href;}
  else{next=await dataset(payload.file);if(next.kind!=='raster'){next.free();throw Error('The classified map must be a raster.');}remoteURL='';rasterName=payload.file.name;}
  raster?.free();raster=next;result={...rasterSummary(raster,rasterName),remoteURL};
 }
 else if(command==='status'){if(!raster)throw Error('Open a classified raster on Classification Raster Analysis first.');result={...rasterSummary(raster,rasterName),remoteURL};}
 else if(command==='vector'){const next=await dataset(payload.file);if(next.kind!=='vector'){next.free();throw Error('The reference file must contain point features.');}vector?.free();vector=next;vectorName=payload.file.name;result={name:vectorName,layers:vector.layerNames(),layer:layerInfo(0)};}
 else if(command==='layer')result=layerInfo(Number(payload.layer));
 else if(command==='preview'){if(!raster)throw Error('Open a raster first.');result=await previewRaster(raster,Number(payload.band)||1,!!payload.continuous,payload.window||null);}
 else if(command==='population'){if(!raster)throw Error('Open a raster first.');result=await countPopulation(raster,payload,progress);}
 else if(command==='generate'){if(!raster)throw Error('Open a raster first.');result=await generateSamples(raster,payload,transformPoints,progress);}
 else if(command==='vector-export'){const ds=fromGeoJSON(payload.points,'reference_samples');try{result=ds.toBytes('reference_samples.gpkg',{});}finally{ds.free();}}
 else if(command==='sample'){
  if(!raster||!vector)throw Error('Open both a raster and reference point file.');const layer=layerInfo(Number(payload.layer)),features=vector.toGeoJSON(Number(payload.layer)).features,bands=payload.continuous?(payload.bands||[payload.band]):[payload.band],draws=[];
  if(!bands.length||bands.length>6)throw Error('Select one to six score bands.');
  for(const band of bands)draws.push(await sampleFeatures({raster,features,referenceField:payload.referenceField,sourceCRS:payload.sourceCRS||layer.crs,targetCRS:payload.targetCRS||raster.crs,transformPoints,band:Number(band),nodataOverride:payload.nodataOverride,continuous:!!payload.continuous,stratumField:payload.stratumField||'',blockField:payload.blockField||'',onProgress:progress}));
  result=draws[0];
  if(payload.continuous&&new Set(result.samples.map(s=>s.ref_value)).size>100)throw Error('Select a binary or categorical reference class field, not a unique ID.');
  if(payload.continuous){result.audit=result.audit.map((r,i)=>{const failed=draws.find(d=>d.audit[i].status!=='included');return {...r,status:failed?failed.audit[i].status:'included',scores:Object.fromEntries(bands.map((b,j)=>['score_band_'+b,draws[j].audit[i].map_value]))};});result.samples=result.audit.filter(r=>r.status==='included');result.included=result.samples.length;result.excluded=result.total-result.included;result.counts={};for(const r of result.audit)result.counts[r.status]=(result.counts[r.status]||0)+1;result.scoreBands=bands;}
  else if(new Set(result.samples.map(s=>s.map_value)).size>100||new Set(result.samples.map(s=>s.ref_value)).size>100)throw Error('More than 100 map or reference codes were found. Select a categorical band and class field, or choose continuous scores for TOC.');
  result.files={raster:rasterName,vector:vectorName,layer:layer.name};result.reader='terrio-js 0.12.0';result.remoteURL=remoteURL;result.rasterMetadata={width:raster.width,height:raster.height,transform:Array.from(raster.transform),detectedCRS:raster.crs||null,selectedBand:Number(payload.band),nodata:raster.info().bands.find(b=>b.band===Number(payload.band))?.nodata??null};result.vectorMetadata={detectedCRS:layer.crs,geometry:layer.geometry,count:layer.count};
 }
 else throw Error('Unknown geospatial request.');self.postMessage({id,result});
 }catch(error){self.postMessage({id,error:String(error?.message||error)});}};
