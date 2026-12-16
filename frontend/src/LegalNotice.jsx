import React,{useEffect,useRef,useState} from 'react';
import notice from './disclaimer.json';
import './legal.css';

const acceptanceKey='map-accuracy-toolkit.disclaimer-acceptance';
// Compare the actual wording so an updated notice always requires fresh acceptance.
const noticeVersion=JSON.stringify(notice);
function previouslyAccepted(){try{return JSON.parse(localStorage.getItem(acceptanceKey))?.version===noticeVersion}catch{return false}}
function DisclaimerText(){return <><p>{notice.summary}</p>{notice.sections.map(section=><section key={section.title}><h3>{section.title}</h3><p>{section.text}</p></section>)}<a href={`${import.meta.env.BASE_URL}disclaimer.txt`} download>Download the disclaimer</a></>}
export default function LegalNotice(){return <section id="platform-disclaimer" className="panel disclaimer-page" aria-label={notice.title}><h2>{notice.title}</h2><DisclaimerText/></section>}

export function DisclaimerGate(){
 const [accepted,setAccepted]=useState(previouslyAccepted),dialog=useRef(null),title=useRef(null);
 useEffect(()=>{if(accepted)return;const modal=dialog.current,previous=document.activeElement,overflow=document.body.style.overflow;modal.showModal();title.current.focus();document.body.style.overflow='hidden';return()=>{modal.close();document.body.style.overflow=overflow;previous?.focus()}},[accepted]);
 function accept(){try{localStorage.setItem(acceptanceKey,JSON.stringify({version:noticeVersion,acceptedAt:new Date().toISOString()}))}catch{/* Acceptance still applies to this visit when browser storage is unavailable. */}setAccepted(true)}
 if(accepted)return null;
 return <dialog ref={dialog} className="legal-dialog" aria-labelledby="disclaimer-dialog-title" aria-describedby="disclaimer-intro" onCancel={event=>event.preventDefault()}>
  <div className="legal-dialog-header"><p className="eyebrow">MAP ACCURACY TOOLKIT · BETA</p><h2 id="disclaimer-dialog-title" ref={title} tabIndex={-1}>{notice.title}</h2><p id="disclaimer-intro">Please read and accept this disclaimer before using the online toolkit.</p></div>
  <div className="legal-dialog-body"><DisclaimerText/></div>
  <div className="legal-dialog-footer"><p>Acceptance is remembered in this browser. You can read the full notice at any time on the Disclaimer page after References.</p><button type="button" className="primary" onClick={accept}>I have read and accept</button></div>
 </dialog>
}
