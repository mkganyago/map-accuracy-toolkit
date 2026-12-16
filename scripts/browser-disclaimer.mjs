// Complete the real first-use flow before exercising the rest of the workspace.
export async function acceptDisclaimer(page){
 await page.locator('.shell').waitFor();
 const modal=page.locator('dialog.legal-dialog');
 if(await modal.count())await modal.getByRole('button',{name:'I have read and accept',exact:true}).click();
}
