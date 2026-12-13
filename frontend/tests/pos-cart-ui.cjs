/* Los productos y existencias se consultan en FastAPI y PostgreSQL aislados. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
async function main(){
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  for(const [width,height] of [[1440,900],[1280,720],[768,1024],[390,844],[360,800]]){
   const page=await browser.newPage({viewport:{width,height}});
   await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
   await page.goto('http://127.0.0.1:8003/');
   await page.getByLabel(/Correo/).fill(user.email);
   await page.getByLabel(/Contrase/).fill('temporary-test');
   await page.getByRole('button',{name:'Entrar',exact:true}).click();
   await page.getByText('Resumen de inventario').waitFor();
   await page.getByRole('button',{name:/Vender/}).click();
   await page.getByText('Nueva venta',{exact:true}).waitFor();
   await page.getByLabel('Buscar nombre o código').fill('SKU-001');
   try{await page.getByRole('button',{name:'Agregar Arroz QA'}).click({timeout:10000})}catch(error){console.log('Pantalla carrito:',await page.locator('body').innerText());throw error}
   await page.getByText('Carrito · 1 unidades',{exact:true}).waitFor();
   await page.getByRole('button',{name:'+ Arroz QA',exact:true}).click();
   await page.getByText('Carrito · 2 unidades',{exact:true}).waitFor();
   await page.getByRole('button',{name:/Inicio/}).first().click();
   await page.getByRole('button',{name:/Vender/}).click();
   await page.getByText('Carrito · 2 unidades',{exact:true}).waitFor();
   await page.getByRole('button',{name:'− Arroz QA',exact:true}).click();
   await page.getByText('Carrito · 1 unidades',{exact:true}).waitFor();
   await page.getByRole('button',{name:'Quitar Arroz QA',exact:true}).click();
   await page.getByText('Agrega productos para comenzar.').waitFor();
   await page.getByRole('button',{name:'Agregar Arroz QA'}).click();
   await page.getByRole('button',{name:'Cancelar carrito',exact:true}).click();
   await page.getByRole('button',{name:'Seguir con la venta',exact:true}).click();
   await page.getByText('Carrito · 1 unidades',{exact:true}).waitFor();
   await page.getByRole('button',{name:'Cancelar carrito',exact:true}).click();
   await page.getByRole('button',{name:'Confirmar cancelación',exact:true}).click();
   await page.getByText('Agrega productos para comenzar.').waitFor();
   assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false,`Desbordamiento ${width}`);
   console.log(`Carrito: búsqueda, cantidades, navegación y eliminación ${width}x${height}: OK`);
   await page.close();
  }
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
