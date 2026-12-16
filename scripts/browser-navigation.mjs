export async function navigateWorkspace(page,name){
 const close=page.getByRole('button',{name:'Close save project',exact:true});
 if(await close.isVisible())await close.click();
 // Historical test workflows use Projects for the source-attachment save options.
 if(name==='Projects')return page.getByRole('button',{name:'Save project',exact:true}).click();
 return page.locator('aside').getByRole('button',{name,exact:true}).click();
}
