/* La petición llega a FastAPI/PostgreSQL; se interrumpe su respuesta al navegador. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
async function main(){
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage();
    await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
    async function login(){
      await page.goto('http://127.0.0.1:8003');
      await page.getByLabel(/Correo/).fill(user.email);
      await page.getByLabel(/Contrase/).fill('temporary-test');
      await page.getByRole('button',{name:'Entrar',exact:true}).click();
      await page.getByText('Resumen de inventario').waitFor();
    }
    const query='?empresa_id=bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb&sucursal_id=cccccccc-cccc-4ccc-8ccc-cccccccccccc';
    async function stock(){
      return page.evaluate(async q=>(await (await fetch('/api/v1/productos'+q,{headers:{Authorization:'Bearer ui-test-token'}})).json()).find(x=>x.codigo==='SKU-001').stock,query);
    }
    await login();
    const before=await stock();
    await page.getByRole('button',{name:/Productos/}).first().click();
    const card=page.getByText('Arroz QA',{exact:true}).first().locator('..');
    await card.getByRole('button',{name:'Registrar movimiento'}).click();
    await page.getByLabel('Cantidad con signo').fill('1');
    await page.route('**/api/v1/inventario/movimientos?*',async(route,request)=>{
      if(request.method()==='POST'){
        const response=await route.fetch();
        assert.equal(response.status(),200);
        await route.abort('failed');
      }else await route.continue();
    },{times:1});
    await page.getByRole('button',{name:'Guardar movimiento'}).click();
    await page.getByRole('alert').waitFor();
    assert.equal(await stock(),before+1);
    await login();
    await page.getByRole('button',{name:'Reintentar operación pendiente'}).click();
    await page.getByText('Operación confirmada').waitFor();
    assert.equal(await stock(),before+1);
    console.log('Cierre y reintento después de respuesta perdida: sin duplicación');
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
