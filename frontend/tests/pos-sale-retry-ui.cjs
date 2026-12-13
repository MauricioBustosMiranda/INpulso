/* Respuesta perdida después de confirmar: reintento con el identificador persistido. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const btn=(p,name)=>p.getByRole('button',{name,exact:true});
async function login(page){
 await page.getByLabel(/Correo/).fill(user.email);await page.getByLabel(/Contrase/).fill('temporary-test');await btn(page,'Entrar').click();
 await page.getByText('Resumen de inventario').waitFor();
}
async function main(){
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
  let dropped=false;
  await page.route('**/api/v1/pos/ventas?*',async route=>{
   if(!dropped&&route.request().method()==='POST'){
    const response=await route.fetch();assert.equal(response.status(),201);dropped=true;await route.abort('failed');
   }else await route.continue();
  });
  await page.goto('http://127.0.0.1:8003/');await login(page);
  await page.getByRole('button',{name:/Vender/}).click();await page.getByText('Nueva venta',{exact:true}).waitFor();
  await page.getByLabel('Buscar nombre o código').fill('SKU-001');await btn(page,'Agregar Arroz QA').click();
  await btn(page,'Continuar al pago').click();await btn(page,'Confirmar venta').click();
  await btn(page,'Recuperar venta pendiente').waitFor();
  await page.reload();await login(page);await page.getByRole('button',{name:/Vender/}).click();
  await page.getByText('Hay una venta pendiente de confirmar.').waitFor();
  await btn(page,'Recuperar venta pendiente').click();await page.getByText('Venta confirmada',{exact:true}).waitFor();
  const data=await page.evaluate(async()=>{
   const q='?empresa_id=bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb&sucursal_id=cccccccc-cccc-4ccc-8ccc-cccccccccccc';
   return (await fetch('/api/v1/productos'+q,{headers:{Authorization:'Bearer ui-test-token'}})).json();
  });
  assert.equal(data.find(x=>x.codigo==='SKU-001').stock,6);
  console.log('Venta recuperada tras perder respuesta y recargar: sin duplicación');
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
