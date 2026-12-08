/** Bounded window processing shared by local rasters and remote COGs. */
export function rasterSummary(raster,name){const info=raster.info();return {name,width:raster.width,height:raster.height,count:raster.count,dtype:raster.dtype,crs:raster.crs||'',transform:Array.from(raster.transform),bands:(info.bands||[]).map(b=>({band:b.band,type:b.data_type,nodata:b.nodata,description:b.description})),driver:info.driver||'remote raster'};}
export async function previewRaster(raster,band=1,continuous=false,window=null){
 const region=window||[0,0,raster.width,raster.height];if(region[2]*region[3]>50000000&&!(raster.overviews?.length))return {width:1,height:1,rasterWidth:raster.width,rasterHeight:raster.height,rgba:[0,0,0,0],transform:Array.from(raster.transform),continuous,note:'This large raster has no preview overviews. Zoom to a smaller extent and load that map view, or use a COG with overviews. Point sampling still uses full-resolution windows.'};
 const size=[Math.max(1,Math.round(384*region[2]/Math.max(region[2],region[3]))),Math.max(1,Math.round(384*region[3]/Math.max(region[2],region[3])))];
 const {data,masks}=await raster.readResampledWithMasks({size,window:region,bands:[band],resampling:'nearest'}),rgba=new Uint8ClampedArray(size[0]*size[1]*4),info=raster.info();
 const palette=info.bands?.find(b=>b.band===band)?.colorTable?.entries;
 let min=Infinity,max=-Infinity;if(continuous)for(let i=0;i<data.length;i++)if(masks[i]&&Number.isFinite(Number(data[i]))){min=Math.min(min,Number(data[i]));max=Math.max(max,Number(data[i]));}
 const legend=new Map();
 for(let i=0;i<data.length;i++){const value=Number(data[i]);if(!masks[i]||!Number.isFinite(value))continue;let color;
  if(continuous){const t=max>min?(value-min)/(max-min):.5;color=[Math.round(240-235*t),Math.round(219-90*t),Math.round(171-45*t),255];}
  else{if(!legend.has(value)){const hue=((value*137.508)%360+360)%360;const c=.55,x=c*(1-Math.abs((hue/60)%2-1)),m=.23;const pairs=[[c,x,0],[x,c,0],[0,c,x],[0,x,c],[x,0,c],[c,0,x]][Math.floor(hue/60)];legend.set(value,pairs.map(v=>Math.round((v+m)*255)).concat(255));}color=palette?.[value]||legend.get(value);}
  rgba.set(color.slice(0,4),i*4);
 }
 return {crs:raster.crs||'',legend:continuous?[]:[...legend].slice(0,100).map(([value,color])=>({value,color:palette?.[value]||color})),imageWindow:region,width:size[0],height:size[1],rasterWidth:raster.width,rasterHeight:raster.height,rgba:Array.from(rgba),transform:Array.from(raster.transform),continuous,min:continuous?min:null,max:continuous?max:null};
}
export function scanWindow(raster,requested){const w=requested||[0,0,raster.width,raster.height];if(w.length!==4||w.some(v=>!Number.isSafeInteger(v))||w[0]<0||w[1]<0||w[2]<1||w[3]<1||w[0]+w[2]>raster.width||w[1]+w[3]>raster.height)throw Error('The sampling extent must be a valid whole-pixel window within the raster.');if(w[2]*w[3]>50000000)throw Error('This scan is limited to 50 million pixels. Zoom to a smaller map extent and use that extent, especially for remote rasters.');return w;}
export async function visitPixels(raster,{band=1,window,nodata=null},visitor,onProgress=()=>{}){
 const [left,top,width,height]=scanWindow(raster,window);let done=0;
 for(let row=top;row<top+height;row+=512)for(let col=left;col<left+width;col+=512){const w=Math.min(512,left+width-col),h=Math.min(512,top+height-row),tile=await raster.readResampledWithMasks({window:[col,row,w,h],size:[w,h],bands:[band],resampling:'nearest',overview:'NONE'});
  for(let i=0;i<tile.data.length;i++){const value=Number(tile.data[i]);if(tile.masks[i]&&Number.isSafeInteger(value)&&!(nodata!==null&&value===nodata))visitor(value,col+i%w,row+Math.floor(i/w));}
  done+=w*h;onProgress(done,width*height);
 }
}
export async function countPopulation(raster,options,onProgress){const counts=new Map();await visitPixels(raster,options,value=>counts.set(String(value),(counts.get(String(value))||0)+1),onProgress);if(counts.size>100)throw Error('More than 100 classes were found. Choose a categorical band.');if(!counts.size)throw Error('The selected extent contains no valid categorical pixels.');return {window:scanWindow(raster,options.window),band:options.band||1,counts:Object.fromEntries([...counts].sort(([a],[b])=>Number(a)-Number(b))),total:[...counts.values()].reduce((a,b)=>a+b,0)};}
export function seededRandom(seed){if(!Number.isSafeInteger(seed)||seed<0||seed>4294967295)throw Error('Use a whole-number random seed between 0 and 4294967295.');let s=seed>>>0;return ()=>{s=(s+0x6D2B79F5)>>>0;let t=Math.imul(s^(s>>>15),1|s);t^=t+Math.imul(t^(t>>>7),61|t);return ((t^(t>>>14))>>>0)/4294967296;};}
export async function generateSamples(raster,options,transformPoints,onProgress){
 const population=await countPopulation(raster,options,onProgress),random=seededRandom(Number(options.seed)),stratified=options.design==='strat',allocation=stratified?options.allocation:{all:Number(options.n)},reservoir={},seen={};
 if(stratified&&(Object.keys(allocation).length!==Object.keys(population.counts).length||Object.keys(population.counts).some(k=>!Object.hasOwn(allocation,k))))throw Error('Supply sample counts for every class in the selected population extent.');
 for(const [key,n0] of Object.entries(allocation)){const n=Number(n0),N=stratified?population.counts[key]:population.total;if(!Number.isSafeInteger(n)||n<1||n>N)throw Error('Each sample count must be a positive whole number no greater than its stratum population.');reservoir[key]=[];seen[key]=0;}
 if(Object.values(allocation).reduce((a,b)=>a+Number(b),0)>10000)throw Error('Generate at most 10,000 points per project.');
 await visitPixels(raster,options,(value,col,row)=>{const key=stratified?String(value):'all',n=Number(allocation[key]);seen[key]++;const cell={value,col,row};if(reservoir[key].length<n)reservoir[key].push(cell);else{const j=Math.floor(random()*seen[key]);if(j<n)reservoir[key][j]=cell;}},onProgress);
 const t=Array.from(raster.transform),features=[];let id=1;
 for(const [stratum,cells] of Object.entries(reservoir))for(const cell of cells){const x=t[0]+t[1]*(cell.col+.5)+t[2]*(cell.row+.5),y=t[3]+t[4]*(cell.col+.5)+t[5]*(cell.row+.5),[xs,ys]=transformPoints(new Float64Array([x]),new Float64Array([y]),options.crs||raster.crs,'EPSG:4326',undefined,{}),N=stratified?population.counts[stratum]:population.total,n=Number(allocation[stratum]);
  if(!Number.isFinite(xs[0])||!Number.isFinite(ys[0]))throw Error('Cannot transform generated sample locations to WGS84. Check the raster CRS.');
  features.push({type:'Feature',id,properties:{sample_id:id++,ref_class:'',map_code:String(cell.value),stratum:stratified?stratum:'all',stratum_population:N,inclusion_probability:n/N,expansion_weight:N/n,design:stratified?'stratified random pixels':'simple random pixels',seed:Number(options.seed),column:cell.col,row:cell.row},geometry:{type:'Point',coordinates:[xs[0],ys[0]]}});
 }
 return {points:{type:'FeatureCollection',features},population,design:options.design,seed:Number(options.seed),allocation,method:'Seeded reservoir sampling without replacement over valid full-resolution pixels. Points placed at pixel centres; inclusion probabilities refer to pixels, not land area.'};
}
