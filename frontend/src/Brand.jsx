import React from 'react';
export const contactEmail='spatial-analytics@synthia.co.za';
export const contactURL=`mailto:${contactEmail}`;
export function BrandLogo({symbol=false,className=''}){
 return <svg className={`brand-logo ${className}`} viewBox={symbol?'65 190 475 345':'65 190 2050 345'} role="img" aria-label={symbol?'Map Accuracy Toolkit map and check symbol':'Map Accuracy Toolkit by SYNTHIA'}><image href={`${import.meta.env.BASE_URL}branding/map-accuracy-toolkit.png`} x="0" y="0" width="2172" height="724"/></svg>;
}
export default function Brand({className=''}){
 return <div className={`app-brand ${className}`}><BrandLogo/><span className="brand-beta">Beta</span></div>;
}
export function ContactLink({className=''}){return <a className={`contact-link ${className}`} href={contactURL}>{contactEmail}</a>}
