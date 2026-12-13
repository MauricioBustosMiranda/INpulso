/* Se ejecuta contra test_ui_server y una base PostgreSQL aislada. */
const {chromium} = require('playwright-core');
const assert = require('node:assert/strict');
const fs = require('node:fs');

const base = process.env.INPULSO_UI_URL || 'http://127.0.0.1:8003';
const company = 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb';
const branch = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc';
const authUser = {id:'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const button = (page,name) => page.getByRole('button',{name,exact:true});

async function login(page) {
  await page.goto(base);
  await page.getByLabel(/Correo/).fill(authUser.email);
  await page.getByLabel(/Contrase/).fill('temporary-test');
  await button(page,'Entrar').click();
  await page.getByText('Resumen de inventario').waitFor();
}

async function addProduct(page, code, name, cost, price) {
  await button(page,'+ Nuevo producto').click();
  await page.getByLabel('Código de barras o interno').fill(code);
  await page.getByLabel('Nombre',{exact:true}).fill(name);
  await page.getByLabel('Costo unitario CLP').fill(cost);
  await page.getByLabel('Precio de venta CLP').fill(price);
  await button(page,'Guardar producto').click();
  await page.getByText('Producto guardado').waitFor();
}

async function main() {
  const browser = await chromium.launch({channel:'msedge',headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1440,height:900}});
    await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>{
      const data = route.request().url().includes('/token') ?
        {access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user:authUser} : authUser;
      return route.fulfill({json:data});
    });
    await login(page);
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth),false,'Desbordamiento horizontal 1440');
    await page.getByRole('button',{name:/Productos/}).first().click();
    await addProduct(page,'SKU-001','Arroz QA','100','200');
    await addProduct(page,'SKU-002','Leche QA','200','400');
    await page.getByLabel('Nombre de categoría').fill('Abarrotes QA');
    await button(page,'Guardar categoría').click();
    await page.getByText('Categoría guardada').waitFor();
    await button(page,'Abarrotes QA').click();
    await page.getByLabel('Nombre de categoría').fill('Granos QA');
    await button(page,'Guardar categoría').click();
    await page.getByText('Categoría guardada').waitFor();
    const firstCard=page.getByText('Arroz QA',{exact:true}).first().locator('..');
    await firstCard.getByRole('button',{name:'Editar producto'}).click();
    await button(page,'Cerrar formulario').click();
    await button(page,'+ Nuevo producto').click();
    assert.equal(await page.getByLabel('Nombre',{exact:true}).inputValue(),'','Cancelar edición debe limpiar la ficha');
    await button(page,'Cerrar formulario').click();
    await firstCard.getByRole('button',{name:'Editar producto'}).click();
    await page.getByLabel('Costo unitario CLP').fill('110');
    await page.getByLabel('Precio de venta CLP').fill('220');
    await button(page,'Guardar producto').click();
    await page.getByText('Producto guardado').waitFor();
    await firstCard.getByRole('button',{name:'Ver historial de costos y precios'}).click();
    await page.getByText(/Costo \$110/).first().waitFor();
    await firstCard.getByRole('button',{name:'Registrar movimiento'}).click();
    await page.getByLabel('Cantidad con signo').fill('10');
    await button(page,'Guardar movimiento').click();
    await page.getByText('Movimiento registrado').waitFor();
    await page.getByLabel('Stock mínimo').fill('4');
    await button(page,'Guardar mínimo').click();
    await page.getByText('Stock mínimo actualizado').waitFor();
    await page.getByLabel('Cantidad con signo').fill('-2');
    await page.getByLabel('Motivo').fill('Merma QA');
    await button(page,'Guardar movimiento').click();
    await page.getByText('Movimiento registrado').waitFor();
    await page.getByLabel('Unidades contadas').fill('7');
    await button(page,'Registrar conteo físico').click();
    await page.getByText(/Conteo registrado/).waitFor();
    await button(page,'Norte').click();
    await page.getByLabel('Cantidad con signo').fill('2');
    await button(page,'Transferir unidades').click();
    await page.getByText('Transferencia realizada').waitFor();
    await page.getByRole('button',{name:/Proveedores/}).first().click();
    await page.getByLabel('Nombre del proveedor').fill('Proveedor QA');
    await button(page,'Guardar proveedor').click();
    await page.getByText('Proveedor guardado').waitFor();
    await button(page,'Editar proveedor').click();
    await button(page,'Cancelar edición de proveedor').click();
    assert.equal(await page.getByLabel('Nombre del proveedor').inputValue(),'');
    await button(page,'Editar proveedor').click();
    await page.getByLabel('Contacto del proveedor').fill('contacto QA');
    await button(page,'Guardar proveedor').click();
    await page.getByText('Proveedor guardado').waitFor();
    await page.getByRole('button',{name:/Compras/}).first().click();
    await button(page,'Proveedor QA').click();
    await page.getByRole('button',{name:/^Arroz QA/}).click();
    await page.getByLabel('Cantidad comprada').fill('3');
    await page.getByLabel('Costo unitario de compra').fill('120');
    await button(page,'Agregar producto a la compra').click();
    await button(page,'Leche QA').click();
    await page.getByLabel('Cantidad comprada').fill('2');
    await page.getByLabel('Costo unitario de compra').fill('230');
    await button(page,'Agregar producto a la compra').click();
    await button(page,'Guardar compra').click();
    await page.getByText('Compra registrada').waitFor();
    await button(page,'Confirmar recepción').click();
    await page.getByText('Recepción confirmada').waitFor();
    const api = await page.evaluate(async ({company,branch})=>{
      const r=await fetch('/api/v1/productos?empresa_id='+company+'&sucursal_id='+branch,{headers:{Authorization:'Bearer ui-test-token'}});
      return r.json();
    },{company,branch});
    assert.equal(api.find(x=>x.codigo==='SKU-001').stock,8);
    assert.equal(api.find(x=>x.codigo==='SKU-001').costo,120);
    assert.equal(api.find(x=>x.codigo==='SKU-002').stock,2);
    await page.getByRole('button',{name:/Configuraci/}).first().click();
    await button(page,'Cerrar sesión').click();
    await login(page);
    await page.getByRole('button',{name:/Productos/}).first().click();
    await page.getByText('Arroz QA',{exact:true}).waitFor();
    console.log('Productos, categorias, historial, movimientos, proveedor, compra y persistencia: OK');
    await page.close();
    for(const [width,height] of [[1280,720],[768,1024],[390,844],[360,800]]){
      const p=await browser.newPage({viewport:{width,height}});
      await p.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:route.request().url().includes('/token')?{access_token:'ui-test-token',refresh_token:'qa',expires_in:3600,token_type:'bearer',user:authUser}:authUser}));
      await login(p);
      await p.getByRole('button',{name:/Productos/}).first().click();
      await p.getByText('Mis productos').waitFor();
      const overflow=await p.evaluate(()=>document.documentElement.scrollWidth>window.innerWidth);
      assert.equal(overflow,false,'Desbordamiento horizontal en '+width);
      console.log('Navegacion sin desbordamiento '+width+'x'+height+': OK');
      await p.close();
    }
  } finally {await browser.close()}
}
main().catch(error=>{console.error(error);process.exitCode=1});
