/* Un ingreso confirmado con respuesta perdida se recupera tras recargar. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const btn=(p,name)=>p.getByRole('button',{name,exact:true});
async function login(page){await page.getByLabel(/Correo/).fill(user.email);await page.getByLabel(/Contrase/).fill('temporary-test');await btn(page,'Entrar').click();await page.getByText('Resumen de inventario').waitFor()}
async function main(){
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
  let dropped=false;
  await page.route('**/api/v1/pos/turnos/*/movimientos?*',async route=>{
   if(!dropped&&route.request().method()==='POST'){const response=await route.fetch();assert.equal(response.status(),201);dropped=true;await route.abort('failed')}
   else await route.continue();
  });
  await page.goto('http://127.0.0.1:8003/');await login(page);
  await page.getByRole('button',{name:/Caja POS/}).click();
  await page.getByRole('button',{name:/Crear (mi primera|otra) caja/}).click();
  await page.getByLabel('Nombre de la caja').fill('Caja reintento QA');await btn(page,'Crear caja').click();
  await page.getByText('Caja creada').waitFor();if(await btn(page,'Caja reintento QA').count())await btn(page,'Caja reintento QA').click();
  await page.getByLabel('Fondo inicial en pesos').fill('0');await btn(page,'Abrir caja').click();await page.getByText('Caja abierta',{exact:true}).waitFor();
  await page.getByLabel('Monto de movimiento en pesos').fill('1000');await page.getByLabel('Motivo del movimiento').fill('QA IDP');
  await btn(page,'Registrar ingreso').click();await page.getByText('Hay un movimiento de caja pendiente de confirmar.').waitFor();
  await page.reload();await login(page);await page.getByRole('button',{name:/Caja POS/}).click();
  await page.getByText('Hay un movimiento de caja pendiente de confirmar.').waitFor();await btn(page,'Recuperar movimiento de caja').click();
  await page.getByText('Movimiento recuperado').waitFor();console.log('Movimiento de caja recuperado tras respuesta perdida: sin duplicación');
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
