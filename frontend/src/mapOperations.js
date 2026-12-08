/** Display-only reprojection. Original raster values remain untouched. */
import {rasterFromArray,warp,transformPoints} from 'terrio-js';
export function projectCoordinates({coordinates,sourceCRS,targetCRS}){
 if(!sourceCRS?.trim()||!targetCRS?.trim())throw Error('Declare the raster coordinate system to align it with a basemap.');
 const xs=Float64Array.from(coordinates,p=>p[0]),ys=Float64Array.from(coordinates,p=>p[1]);
 const [x,y]=transformPoints(xs,ys,sourceCRS,targetCRS,undefined,{});
 return Array.from(x,(v,i)=>Number.isFinite(v)&&Number.isFinite(y[i])?[v,y[i]]:null);
}
export function mapPreview({preview,crs}){
 if(!crs?.trim())throw Error('Declare the raster coordinate system to align it with a basemap.');
 const w=preview.width,h=preview.height,n=w*h,t=preview.transform,region=preview.imageWindow||[0,0,preview.rasterWidth,preview.rasterHeight];
 const gt=[t[0]+t[1]*region[0]+t[2]*region[1],t[1]*region[2]/w,t[2]*region[3]/h,t[3]+t[4]*region[0]+t[5]*region[1],t[4]*region[2]/w,t[5]*region[3]/h];
 const corners=projectCoordinates({coordinates:[[0,0],[w,0],[w,h],[0,h]].map(([x,y])=>[gt[0]+x*gt[1]+y*gt[2],gt[3]+x*gt[4]+y*gt[5]]),sourceCRS:crs,targetCRS:'EPSG:4326'});
 if(corners.some(p=>!p||Math.abs(p[1])>85.05112878)||Math.max(...corners.map(p=>p[0]))-Math.min(...corners.map(p=>p[0]))>180)throw Error('This preview crosses the date line or lies outside the Web Mercator latitude range. Use the native raster grid view.');
 const planar=new Uint8Array(n*4);for(let i=0;i<n;i++)for(let b=0;b<4;b++)planar[b*n+i]=preview.rgba[i*4+b];
 const rotated=gt[2]!==0||gt[4]!==0,grid=new Float64Array([0,1,0,h,0,-1]);
 const source=rasterFromArray(planar,w,h,rotated?grid:new Float64Array(gt),rotated?undefined:crs);let output,xGrid,yGrid;
 let geolocation;
 if(rotated){const xs=new Float64Array(n),ys=new Float64Array(n);for(let row=0;row<h;row++)for(let col=0;col<w;col++){const i=row*w+col;xs[i]=gt[0]+gt[1]*(col+.5)+gt[2]*(row+.5);ys[i]=gt[3]+gt[4]*(col+.5)+gt[5]*(row+.5)}xGrid=rasterFromArray(xs,w,h,grid);yGrid=rasterFromArray(ys,w,h,grid);geolocation={x:xGrid,y:yGrid,srs:crs,pixelCenter:true};}
 try{output=warp(source,{tSrs:'EPSG:3857',ts:[768,768],resampling:'near',srcAlpha:'last',dstAlpha:'last',...(geolocation?{geolocation}:{})});const a=output.readResampled({size:[output.width,output.height],bands:[1,2,3,4],resampling:'nearest'}),rgba=new Uint8Array(output.width*output.height*4),size=output.width*output.height,ot=Array.from(output.transform);for(let i=0;i<size;i++)for(let b=0;b<4;b++)rgba[i*4+b]=a[b*size+i];return {width:output.width,height:output.height,rgba:Array.from(rgba),extent:[ot[0],ot[3]+ot[5]*output.height,ot[0]+ot[1]*output.width,ot[3]]};}
 finally{output?.free();source.free();xGrid?.free();yGrid?.free();}
}
