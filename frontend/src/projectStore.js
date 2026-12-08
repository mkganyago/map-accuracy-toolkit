import {useEffect,useRef} from 'react';
import packageInfo from '../package.json';
const sections=new Map(),registrationWaiters=new Map();
function waitForSection(name){if(sections.has(name))return Promise.resolve(sections.get(name));return new Promise((resolve,reject)=>{const timer=setTimeout(()=>{registrationWaiters.delete(name);reject(Error('The saved map could not finish loading. Retry the project restore while connected.'))},15000);registrationWaiters.set(name,api=>{clearTimeout(timer);registrationWaiters.delete(name);resolve(api)})})}
export function useProjectSection(name,snapshot,restore){const current=useRef({snapshot,restore});current.current={snapshot,restore};useEffect(()=>{const api={snapshot:()=>current.current.snapshot,restore:(state,files)=>current.current.restore(state,files)};sections.set(name,api);registrationWaiters.get(name)?.(api);return()=>{if(sections.get(name)===api)sections.delete(name)}},[name]);}
export function projectSection(name){return sections.get(name)?.snapshot()}
export function allProjectSections(){return Object.fromEntries([...sections].map(([name,api])=>[name,api.snapshot()]))}
export async function saveProject(includeSources=false){
 const {zip,strToU8}=await import('fflate'),state={},files={},attachments=[];let index=0;
 for(const [name,api] of sections){const snapshot=api.snapshot();const {sourceFiles={},...data}=snapshot;state[name]=data;if(includeSources)for(const [role,file] of Object.entries(sourceFiles)){if(!(file instanceof Blob))continue;const key='sources/'+index++;files[key]=new Uint8Array(await file.arrayBuffer());attachments.push({section:name,role,path:key,name:file.name||role,type:file.type});}}
 const manifest={format:'map-accuracy-toolkit-project',version:1,release:packageInfo.version,savedAt:new Date().toISOString(),includesSourceFiles:includeSources,attachments,sections:state};files['project.json']=strToU8(JSON.stringify(manifest));
 return await new Promise((resolve,reject)=>zip(files,{level:1},(e,bytes)=>e?reject(e):resolve(new Blob([bytes],{type:'application/zip'}))));
}
export async function readProject(file){
 if(!file||file.size>400*1024*1024)throw Error('Choose a toolkit project ZIP smaller than 400 MB.');const {unzipSync,strFromU8}=await import('fflate');let expanded=0;
 const archive=unzipSync(new Uint8Array(await file.arrayBuffer()),{filter:f=>{if(!/^project\.json$|^sources\/\d+$/.test(f.name))return false;expanded+=f.originalSize;if(expanded>500*1024*1024||f.originalSize>300*1024*1024)throw Error('The expanded project exceeds the browser project size limit.');return true}});
 if(!archive['project.json']||archive['project.json'].length>100*1024*1024)throw Error('This ZIP does not contain a valid toolkit project.');
 const manifest=JSON.parse(strFromU8(archive['project.json']));if(manifest.format!=='map-accuracy-toolkit-project'||manifest.version!==1||!manifest.sections?.main)throw Error('Unsupported toolkit project format or version.');return {manifest,archive};
}
export async function restoreProject({manifest,archive}){
 // Restore verified main analysis first; then restore feature-specific inputs/results.
 const priority=['main','raster','toc','sampleGenerator','report','basemapView','mapView'];const ordered=[...priority.filter(k=>manifest.sections[k]),...Object.keys(manifest.sections).filter(k=>!priority.includes(k))];
 for(const name of ordered){const needsMap=(name==='basemapView'&&manifest.sections.raster?.preview)||(name==='mapView'&&manifest.sections.basemapView?.basemap==='native');const api=needsMap?await waitForSection(name):sections.get(name);if(!api)continue;const files={};for(const a of manifest.attachments||[])if(a.section===name){if(!archive[a.path])throw Error('A source-file attachment is missing.');files[a.role]=new File([archive[a.path]],a.name,{type:a.type})}await api.restore(manifest.sections[name],files);await new Promise(resolve=>setTimeout(resolve,0));}
}
