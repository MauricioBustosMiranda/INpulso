/* Prueba de la pantalla de recuperación con proveedor simulado. */
const {chromium}=require('playwright-core');
const encode=value=>Buffer.from(JSON.stringify(value)).toString('base64url');
const user={id:'12345678-1234-4234-8234-123456789abc',email:'qa@example.invalid',aud:'authenticated',role:'authenticated',user_metadata:{}};
const token=encode({alg:'HS256',typ:'JWT'})+'.'+encode({sub:user.id,exp:Math.floor(Date.now()/1000)+3600})+'.signature';
(async()=>{
  const browser=await chromium.launch({channel:'msedge'});
  try{
    const page=await browser.newPage();
    await page.route('https://mthwazbjjnyroehbooqp.supabase.co/auth/v1/**',route=>route.fulfill({json:user}));
    await page.goto('http://localhost:8002/login#access_token='+token+'&refresh_token=qa&type=recovery');
    await page.getByText('Crear contraseña nueva').waitFor();
    await page.getByLabel('Contraseña nueva').fill('New-test-password123');
    await page.getByRole('button',{name:'Guardar contraseña'}).click();
    await page.getByText(/Contraseña actualizada/).waitFor();
    console.log('Recuperación de contraseña con proveedor simulado: OK');
  }finally{await browser.close()}
})().catch(error=>{console.error(error);process.exitCode=1});
