/* FastAPI y PostgreSQL aislados; solo se simula autenticación. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
async function main(){
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    const page=await browser.newPage({viewport:{width:1440,height:900}});
    await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
    await page.goto('http://127.0.0.1:8003');
    await page.getByLabel(/Correo/).fill(user.email);
    await page.getByLabel(/Contrase/).fill('temporary-test');
    await page.getByRole('button',{name:'Entrar',exact:true}).click();
    await page.getByText('Resumen de inventario').waitFor();
    await page.getByRole('button',{name:/Productos/}).first().click();
    await page.getByRole('button',{name:'+ Nuevo producto'}).click();
    await page.getByLabel('Código de barras o interno').fill('SKU-001');
    await page.getByLabel('Nombre',{exact:true}).fill('Duplicado');
    await page.getByLabel('Costo unitario CLP').fill('10');
    await page.getByLabel('Precio de venta CLP').fill('20');
    await page.route('**/api/v1/productos?*',async(route,request)=>{
      if(request.method()==='POST'){
        const response=await route.fetch();
        await new Promise(resolve=>setTimeout(resolve,500));
        await route.fulfill({response});
      }else await route.continue();
    },{times:1});
    await page.getByRole('button',{name:'Guardar producto'}).click();
    await page.getByText('Procesando...').waitFor();
    await page.getByText('El código ya existe en esta empresa').waitFor();
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false);
    console.log('Carga y error de duplicado en 1440x900: OK');
    await page.evaluate(async()=>{
      const headers={Authorization:'Bearer ui-test-token','Content-Type':'application/json'};
      const company=await (await fetch('/api/v1/empresas',{method:'POST',headers,body:JSON.stringify({nombre:'AAA prueba vacía'})})).json();
      await fetch('/api/v1/sucursales?empresa_id='+company.id,{method:'POST',headers,body:JSON.stringify({codigo:'1',nombre:'Principal'})});
    });
    await page.goto('http://127.0.0.1:8003');
    await page.getByLabel(/Correo/).fill(user.email);
    await page.getByLabel(/Contrase/).fill('temporary-test');
    await page.getByRole('button',{name:'Entrar',exact:true}).click();
    await page.getByText('Resumen de inventario').waitFor();
    await page.getByRole('button',{name:/Productos/}).first().click();
    await page.getByText(/Aún no hay productos/).waitFor();
    console.log('Estado vacío con empresa nueva: OK');
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
