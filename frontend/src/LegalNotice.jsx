import React from 'react';
import notice from './disclaimer.json';
import './legal.css';
export default function LegalNotice(){return <section id="platform-disclaimer" className="platform-disclaimer" aria-label={notice.title}>
 <h2>Beta release — independently validate all results</h2><p>{notice.summary}</p>
 <details><summary>Read the full disclaimer and limitation of liability</summary><div>{notice.sections.map(section=><section key={section.title}><h3>{section.title}</h3><p>{section.text}</p></section>)}<a href={`${import.meta.env.BASE_URL}disclaimer.txt`} download>Download the disclaimer</a></div></details>
 </section>}
