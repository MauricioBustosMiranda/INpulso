/* Identidad simulada; cajas y turnos usan FastAPI y PostgreSQL aislados. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const button=(p,name)=>p.getByRole('button',{name,exact:true});

async function main(){
  const browser=await chromium.launch({channel:'msedge',headless:true});
  try{
    for(const [width,height] of [[1440,900],[1280,720],[768,1024],[390,844],[360,800]]){
      const page=await browser.newPage({viewport:{width,height}});
      await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
      await page.goto('http://127.0.0.1:8003/');
      await page.getByLabel(/Correo/).fill(user.email);
      await page.getByLabel(/Contrase/).fill('temporary-test');
      await button(page,'Entrar').click();
      await page.getByText('Resumen de inventario').waitFor();
      await page.getByRole('button',{name:/Caja POS/}).click();
      const create=page.getByRole('button',{name:/Crear (mi primera|otra) caja/});
      await create.click();
      await button(page,'Cancelar').click();
      assert.equal(await page.getByLabel('Nombre de la caja').count(),0);
      await create.click();
      await page.getByLabel('Nombre de la caja').fill('Caja QA '+width);
      await button(page,'Crear caja').click();
      await page.getByText('Caja creada').waitFor();
      if(await button(page,'Caja QA '+width).count()) await button(page,'Caja QA '+width).click();
      else await button(page,'Caja QA '+width+' · Seleccionada').waitFor();
      await page.getByLabel('Fondo inicial en pesos').fill('20000');
      await button(page,'Abrir caja').click();
      await page.getByText('Caja abierta',{exact:true}).waitFor();
      for(const [label,amount] of [['Registrar ingreso','1000'],['Registrar retiro','500']]){
        await page.getByLabel('Monto de movimiento en pesos').fill(amount);
        await page.getByLabel('Motivo del movimiento').fill('QA');
        await button(page,label).click();
        await page.getByText('Movimiento registrado').waitFor();
      }
      await page.getByLabel('Efectivo contado en pesos').fill('20400');
      await button(page,'Revisar cierre de caja').click();
      await button(page,'Cancelar cierre').click();
      await page.getByText('Turno abierto').waitFor();
      await button(page,'Revisar cierre de caja').click();
      await button(page,'Confirmar cierre').click();
      await page.getByText(/Turno cerrado. Diferencia/).waitFor();
      await button(page,'Configurar Caja QA '+width).click();
      await button(page,'Caja activa').click();await button(page,'Guardar caja').click();
      await page.getByText('Caja actualizada').waitFor();await page.getByText(/Esta caja está inactiva/).waitFor();
      await button(page,'Configurar Caja QA '+width).click();
      await button(page,'Caja inactiva').click();await button(page,'Guardar caja').click();
      await page.getByText('Caja actualizada').waitFor();
      await button(page,'Ver historial de turnos').click();
      await page.getByText('Historial de turnos').waitFor();
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false,`Desbordamiento ${width}`);
      console.log(`Caja, apertura, movimientos, cancelación, cierre e historial ${width}x${height}: OK`);
      await page.close();
    }
  }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
