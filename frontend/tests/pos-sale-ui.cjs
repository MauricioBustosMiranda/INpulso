/* Identidad simulada; venta, pagos e inventario en PostgreSQL aislado. */
const {chromium}=require('playwright-core');
const assert=require('node:assert/strict');
const user={id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const btn=(p,name)=>p.getByRole('button',{name,exact:true});
async function main(){
 const browser=await chromium.launch({channel:'msedge',headless:true});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:900}});
  await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user}:user}));
  await page.goto('http://127.0.0.1:8003/');
  await page.getByLabel(/Correo/).fill(user.email);await page.getByLabel(/Contrase/).fill('temporary-test');await btn(page,'Entrar').click();
  await page.getByText('Resumen de inventario').waitFor();
  await page.getByRole('button',{name:/Caja POS/}).click();
  await page.getByRole('button',{name:/Crear (mi primera|otra) caja/}).click();
  await page.getByLabel('Nombre de la caja').fill('Caja venta QA');await btn(page,'Crear caja').click();await page.getByText('Caja creada').waitFor();
  if(await btn(page,'Caja venta QA').count())await btn(page,'Caja venta QA').click();
  await page.getByLabel('Fondo inicial en pesos').fill('1000');await btn(page,'Abrir caja').click();await page.getByText('Caja abierta',{exact:true}).waitFor();
  await page.getByRole('button',{name:/Promociones POS/}).click();
  await page.getByLabel('Nombre de promoción').fill('Oferta QA');
  await btn(page,'Arroz QA').click();await btn(page,'Guardar promoción').click();await page.getByText('Promoción guardada').waitFor();
  await page.getByRole('button',{name:/Vender/}).click();await page.getByText('Nueva venta',{exact:true}).waitFor();
  await page.getByLabel('Buscar nombre o código').fill('SKU-001');await btn(page,'Agregar Arroz QA').click();
  await btn(page,'+ Arroz QA').click();await btn(page,'Promoción Oferta QA').click();
  await page.getByLabel('Buscar nombre o código').fill('SKU-002');await btn(page,'Agregar Leche QA').click();
  await btn(page,'Continuar al pago').click();await page.getByText('Registrar pago').waitFor();
  await page.getByLabel('Monto aplicado 1').fill('120');await page.getByLabel('Efectivo recibido 1').fill('150');
  await page.getByText('Vuelto: $30',{exact:true}).waitFor();
  await btn(page,'Agregar medio de pago').click();await page.getByLabel('Monto aplicado 2').fill('500');
  await btn(page,'Agregar medio de pago').click();await btn(page,'Quitar pago 3').click();
  await btn(page,'Confirmar venta').click();await page.getByText('Venta confirmada',{exact:true}).waitFor();
  await btn(page,'Nueva venta').click();
  await page.getByRole('button',{name:/Ventas POS/}).click();await page.getByText('Historial de ventas').waitFor();
  await page.getByRole('button',{name:/Ver comprobante POS-/}).first().click();
  await page.getByText('Comprobante interno sin validez tributaria').waitFor();
  await btn(page,'Registrar devolución').click();
  await page.getByLabel('Motivo',{exact:true}).fill('Prueba de devolución');
  await page.getByLabel('Cantidad a devolver Arroz QA').fill('1');
  await btn(page,'No apto para venta · Arroz QA').click();
  await btn(page,'Confirmar devolución').click();
  await page.getByText(/Operación registrada · Importe reintegrado/).waitFor();
  const data=await page.evaluate(async()=>{
    const q='?empresa_id=bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb&sucursal_id=cccccccc-cccc-4ccc-8ccc-cccccccccccc';
    return (await fetch('/api/v1/productos'+q,{headers:{Authorization:'Bearer ui-test-token'}})).json();
  });
  assert.equal(data.find(x=>x.codigo==='SKU-001').stock,7);
  await page.getByRole('button',{name:/Vender/}).click();await page.getByText('Nueva venta',{exact:true}).waitFor();
  await page.getByLabel('Buscar nombre o código').fill('SKU-002');await btn(page,'Agregar Leche QA').click();
  await btn(page,'Continuar al pago').click();await page.getByText('Registrar pago').waitFor();
  await btn(page,'debito').click();await btn(page,'Confirmar venta').click();await page.getByText('Venta confirmada',{exact:true}).waitFor();
  await btn(page,'Nueva venta').click();await page.getByRole('button',{name:/Ventas POS/}).click();
  await page.getByText('Historial de ventas').waitFor();await page.getByRole('button',{name:/Ver comprobante POS-/}).first().click();
  await btn(page,'Anular venta').click();await page.getByLabel('Motivo',{exact:true}).fill('Prueba de anulación');
  await btn(page,'debito').click();await btn(page,'Confirmar anulación').click();
  await page.getByText(/Operación registrada · Importe reintegrado/).waitFor();
  console.log('Promoción 2x1, pago mixto, devolución parcial, anulación y comprobante: OK');
 }finally{await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
