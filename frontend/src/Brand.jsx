import React from 'react';
import brand from './brandConfig.json';
export const contactEmail=brand.contact;
export const contactURL=`mailto:${contactEmail}`;
export function BrandLogo({symbol=false,className=''}){
 return <svg className={`brand-logo ${className}`} viewBox={(symbol?brand.symbolViewBox:brand.logoViewBox).join(' ')} role="img" aria-label={symbol?`${brand.name} map and check symbol`:`${brand.name} ${brand.byline}`}><image href={`${import.meta.env.BASE_URL}branding/${brand.logoFile}`} x="0" y="0" width={brand.logoWidth} height={brand.logoHeight}/></svg>;
}
export default function Brand({className=''}){
 return <div className={`app-brand ${className}`}><BrandLogo/><span className="brand-beta">{brand.release}</span></div>;
}
export function ContactLink({className=''}){return <a className={`contact-link ${className}`} href={contactURL}>{contactEmail}</a>}
