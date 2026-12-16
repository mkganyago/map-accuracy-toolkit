import React,{useRef,useState} from 'react';
import {Plus,FolderOpen,Save,X} from 'lucide-react';
import {saveProject,readProject,restoreProject} from './projectStore';

export default function ProjectActions({download,onNotice}){
 const [include,setInclude]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
 const file=useRef(null),saveDialog=useRef(null),newDialog=useRef(null),openDialog=useRef(null);
 async function save(){setBusy(true);setError('');onNotice({busy:true,text:'Saving the project…'});try{download(await saveProject(include),'map_accuracy_project.zip');saveDialog.current.close();onNotice({text:'Project saved. Keep this ZIP to resume the assessment on this or another computer.'})}catch(e){setError(e.message);onNotice({error:true,text:'Could not save the project: '+e.message})}finally{setBusy(false)}}
 async function open(input){if(!input)return;saveDialog.current.close();setBusy(true);setError('');onNotice({busy:true,text:'Opening the project…'});openDialog.current.showModal();window.scrollTo(0,0);try{await restoreProject(await readProject(input));onNotice({text:'Project restored. Completed matrix and TOC analyses were recalculated. If source files were not attached, reopen them before sampling or generating new points.'})}catch(e){onNotice({error:true,text:'Could not restore the project: '+e.message})}finally{openDialog.current.close();setBusy(false)}}
 function startNew(){window.history.replaceState(null,'','#new-project');window.location.reload()}
 return <div className="project-actions" role="group" aria-label="Project actions">
  <button type="button" aria-label="New project" disabled={busy} onClick={()=>newDialog.current.showModal()}><Plus size={16}/>New</button>
  <button type="button" aria-label="Open project" disabled={busy} onClick={()=>file.current.click()}><FolderOpen size={16}/>Open</button>
  <button type="button" aria-label="Save project" disabled={busy} onClick={()=>{setError('');saveDialog.current.showModal()}}><Save size={16}/>Save</button>
  <input ref={file} type="file" accept=".zip" aria-label="Open toolkit project" hidden disabled={busy} onChange={e=>{open(e.target.files[0]);e.target.value=''}}/>
  <dialog ref={saveDialog} className="metric-dialog project-dialog" aria-labelledby="save-project-title" onCancel={e=>{if(busy)e.preventDefault()}}>
   <div className="metric-dialog-header"><h2 id="save-project-title">Save project</h2><button type="button" className="metric-dialog-close" aria-label="Close save project" disabled={busy} autoFocus onClick={()=>saveDialog.current.close()}><X size={20}/></button></div>
   <div className="metric-dialog-body"><p>Keep the confusion matrix, paired observations, class labels, sampling design, figure settings, TOC analysis, generated sample locations and assessment report settings together.</p><label className="project-source-choice"><input type="checkbox" checked={include} disabled={busy} onChange={e=>setInclude(e.target.checked)}/>Include the original local raster and vector files</label><p className="muted">Without source files, results and settings can still be restored, but sampling requires reopening the originals. Remote raster URLs are saved as entered; review them before sharing the ZIP. Projects stay on your device.</p><button type="button" className="primary" disabled={busy} onClick={save}>Save complete project</button>{busy&&<p role="status">Saving the project…</p>}{error&&<p className="alert" role="alert">{error}</p>}</div>
  </dialog>
  <dialog ref={openDialog} className="metric-dialog project-dialog" aria-labelledby="open-project-title" onCancel={e=>e.preventDefault()}><div className="metric-dialog-header"><h2 id="open-project-title">Opening project</h2></div><div className="metric-dialog-body"><p role="status">Restoring assessment inputs, source files and completed analyses…</p></div></dialog>
  <dialog ref={newDialog} className="metric-dialog project-dialog" aria-labelledby="new-project-title">
   <div className="metric-dialog-header"><h2 id="new-project-title">Start a new project?</h2><button type="button" className="metric-dialog-close" aria-label="Cancel new project" autoFocus onClick={()=>newDialog.current.close()}><X size={20}/></button></div>
   <div className="metric-dialog-body"><p>This clears the current assessment, including loaded source files, TOC inputs and generated samples. Save the current project first if you want to keep it.</p><div className="toolbar"><button type="button" onClick={()=>newDialog.current.close()}>Keep current project</button><button type="button" className="primary" onClick={startNew}>Start new project</button></div></div>
  </dialog>
 </div>
}
