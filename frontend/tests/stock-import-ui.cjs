/* La autenticación se simula; los productos usan FastAPI y PostgreSQL aislados. */
const {chromium}=require('playwright-core');
const path=require('node:path');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
async function main(){
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage();
    await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
    await page.goto('http://127.0.0.1:8003');
    await page.getByLabel(/Correo/).fill(user.email);
    await page.getByLabel(/Contrase/).fill('temporary-test');
    await page.getByRole('button',{name:'Entrar',exact:true}).click();
    await page.getByText('Resumen de inventario').waitFor();
    await page.getByRole('button',{name:/Productos/}).first().click();
    async function choose(files){
      const pending=page.waitForEvent('filechooser');
      await page.getByRole('button',{name:'Importar productos CSV o Excel'}).click();
      await (await pending).setFiles(files);
      await page.getByText('Vista previa de importación').waitFor();
    }
    await choose({name:'productos.csv',mimeType:'text/csv',buffer:Buffer.from('codigo,nombre,costo,precio\nCSV-001,Harina QA,100,200\nCSV-001,Duplicado QA,100,200')});
    await page.getByText(/Código repetido en el archivo/).waitFor();
    await page.getByRole('button',{name:'Confirmar filas válidas'}).click();
    await page.getByText('Productos importados: 1').waitFor();
    await choose(path.join(process.env.TEMP,'inpulso-prueba.xlsx'));
    await page.getByText(/Código repetido en el archivo/).waitFor();
    await page.getByRole('button',{name:'Confirmar filas válidas'}).click();
    await page.getByText('Productos importados: 1').waitFor();
    const data=await page.evaluate(async()=>{
      const q='?empresa_id=bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb&sucursal_id=cccccccc-cccc-4ccc-8ccc-cccccccccccc';
      return (await fetch('/api/v1/productos'+q,{headers:{Authorization:'Bearer ui-test-token'}})).json();
    });
    if(!data.some(x=>x.codigo==='CSV-001')||!data.some(x=>x.codigo==='003333'))throw Error('Productos importados ausentes');
    console.log('CSV y Excel: vista previa, duplicados y confirmación persistente OK');
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
