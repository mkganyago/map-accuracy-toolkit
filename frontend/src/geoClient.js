let worker,next=0;const pending=new Map();
export function spatialAPI(command,payload,onProgress=()=>{}){
 if(!worker){worker=new Worker(new URL('./geo.worker.js',import.meta.url),{type:'module'});worker.onmessage=({data})=>{const request=pending.get(data.id);if(!request)return;if(data.progress){request.progress(data.progress);return;}pending.delete(data.id);data.error?request.reject(Error(data.error)):request.resolve(data.result);};worker.onerror=e=>{for(const r of pending.values())r.reject(Error('The geospatial worker stopped. Reload the files and retry. '+(e.message||'')));pending.clear();worker.terminate();worker=null;};}
 return new Promise((resolve,reject)=>{const id=++next;pending.set(id,{resolve,reject,progress:onProgress});worker.postMessage({id,command,payload});});
}
export function cancelSpatial(){worker?.terminate();worker=null;for(const r of pending.values())r.reject(Error('Geospatial processing cancelled. Reload the files to continue.'));pending.clear();}
