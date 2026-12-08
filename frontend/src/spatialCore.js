/** Deterministic containing-pixel sampling. Coordinates always use x/y order. */
export function pixelAt(transform,x,y,width,height){
 const [x0,a,b,y0,c,d]=transform,det=a*d-b*c;
 if(![...transform,x,y].every(Number.isFinite)||!Number.isFinite(det)||det===0)throw Error('Raster geotransform is missing, singular or invalid.');
 const col=(d*(x-x0)-b*(y-y0))/det,row=(-c*(x-x0)+a*(y-y0))/det;
 // Half-open footprint: right and bottom boundaries are outside; no coordinate clamping.
 if(col<0||row<0||col>=width||row>=height)return null;
 return {col:Math.floor(col)+0,row:Math.floor(row)+0};
}
export const csvText=rows=>rows.map(row=>row.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\n');
export function matchedPairs(samples,mapLabels,refLabels){
 const label=(dictionary,value)=>String(Object.hasOwn(dictionary,String(value))?dictionary[String(value)]:value).trim();
 const records=samples.map(s=>({...s,map_class:label(mapLabels,s.map_value),ref_class:label(refLabels,s.ref_value)}));
 if(records.some(s=>!s.map_class||!s.ref_class))throw Error('Every map and reference value needs a nonempty matching class label.');
 const names=[...new Set(records.flatMap(s=>[s.map_class,s.ref_class]))].sort();
 if(names.length>100)throw Error('The toolkit supports at most 100 classes. Select a categorical class field or combine codes in the legend.');
 const lookup=new Map(names.map((n,i)=>[n,i])),matrix=names.map(()=>names.map(()=>0));
 for(const r of records)matrix[lookup.get(r.map_class)][lookup.get(r.ref_class)]++;
 return {names,matrix,records,csv:csvText([['map_class','ref_class','source_id','x','y','raster_x','raster_y','column','row','map_value','reference_value','stratum','stratum_population','block_id','sampling_design'],...records.map(s=>[s.map_class,s.ref_class,s.id,s.x,s.y,s.raster_x,s.raster_y,s.col,s.row,s.map_value,s.ref_value,s.stratum??'',s.stratum_population??'',s.block_id??'',s.sampling_design??''])])};
}
export async function sampleFeatures({raster,features,referenceField,sourceCRS,targetCRS,transformPoints,band=1,nodataOverride=null,continuous=false,stratumField='',blockField='',onProgress=()=>{}}){
 if(!sourceCRS?.trim()||!targetCRS?.trim())throw Error('Both raster and point coordinate systems are required. Supply a CRS only if you know the original coordinate system.');
 if(!Number.isInteger(band)||band<1||band>raster.count)throw Error('Select an existing raster band.');
 if(!features.length||features.length>100000)throw Error('Use between 1 and 100,000 point features.');
 if(!features.some(f=>Object.hasOwn(f.properties||{},referenceField)))throw Error('Select an existing reference class field.');
 const transform=Array.from(raster.transform);pixelAt(transform,transform[0],transform[3],raster.width,raster.height);
 const audit=[],samples=[],cache=new Map(),pixels=new Set();let duplicatePixels=0;
 const getPixel=async(col,row)=>{
  const left=Math.floor(col/128)*128,top=Math.floor(row/128)*128,key=left+','+top;
  if(!cache.has(key)){
   const w=Math.min(128,raster.width-left),h=Math.min(128,raster.height-top);
   const value=await raster.readResampledWithMasks({size:[w,h],window:[left,top,w,h],bands:[band],resampling:'nearest',overview:'NONE'});
   cache.set(key,{...value,w});if(cache.size>64)cache.delete(cache.keys().next().value);
  }
  const tile=cache.get(key),i=(row-top)*tile.w+(col-left);return {value:Number(tile.data[i]),valid:tile.masks[i]!==0};
 };
 for(let i=0;i<features.length;i++){
  const f=features[i],geometry=f.geometry,ref=f.properties?.[referenceField],r={id:String(f.id??f.properties?.id??i+1),status:'included',x:null,y:null,raster_x:null,raster_y:null,map_value:null,ref_value:ref??null,col:null,row:null,stratum_population:f.properties?.stratum_population??'',sampling_design:f.properties?.design??'',stratum:stratumField?String(f.properties?.[stratumField]??'').trim():'',block_id:blockField?String(f.properties?.[blockField]??'').trim():''};
  if(geometry?.type!=='Point'||!Array.isArray(geometry.coordinates)||geometry.coordinates.length<2){r.status='not_a_point';}
  else{
   [r.x,r.y]=geometry.coordinates;
   if(![r.x,r.y].every(v=>typeof v==='number'&&Number.isFinite(v))){r.status='invalid_coordinate';}
   else if(ref==null||typeof ref==='object'||String(ref).trim()===''||(typeof ref==='number'&&!Number.isFinite(ref))){r.status='missing_reference';}
   else{
    // Transform separately so an invalid point is audited instead of dropping the entire batch.
    try{const [xs,ys]=transformPoints(new Float64Array([r.x]),new Float64Array([r.y]),sourceCRS,targetCRS,undefined,{});r.raster_x=xs[0];r.raster_y=ys[0];}catch(error){throw Error('Point reprojection failed. Check both CRS definitions: '+String(error.message||error));}
    if(![r.raster_x,r.raster_y].every(Number.isFinite)){r.status='invalid_coordinate';}
    else{
     const pixel=pixelAt(transform,r.raster_x,r.raster_y,raster.width,raster.height);
     if(!pixel)r.status='outside_raster';
     else{Object.assign(r,pixel);const {value,valid}=await getPixel(pixel.col,pixel.row);r.map_value=value;
      if(!valid||!Number.isFinite(value)||(nodataOverride!==null&&value===nodataOverride))r.status='nodata_or_masked';
      else if(!continuous&&!Number.isSafeInteger(value))r.status='noninteger_map_value';
      else if(stratumField&&!r.stratum)r.status='missing_stratum';
      else if(blockField&&!r.block_id)r.status='missing_block';
      else{r.ref_value=String(ref).trim();samples.push({...r});const key=pixel.col+','+pixel.row;if(pixels.has(key))duplicatePixels++;pixels.add(key);}
     }
    }
   }
  }
  audit.push(r);if(i%250===0)onProgress(i,features.length);
 }
 onProgress(features.length,features.length);
 const counts={};for(const r of audit)counts[r.status]=(counts[r.status]||0)+1;
 return {samples,audit,counts,duplicatePixels,total:features.length,included:samples.length,excluded:features.length-samples.length,sourceCRS,targetCRS,band,referenceField,stratumField,blockField,nodataOverride,continuous,method:'Full-resolution containing pixel; no interpolation or resampling of class values.'};
}
