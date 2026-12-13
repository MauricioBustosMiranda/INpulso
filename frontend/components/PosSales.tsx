import {useEffect,useRef,useState} from 'react';
import {Pressable,View,useWindowDimensions} from 'react-native';
import {CameraView,useCameraPermissions} from 'expo-camera';
import {core} from '../services/core';
import {Panel,Text,useTheme} from '../theme/appearance';
import {Button,Field} from './Controls';
import {pendingSale,sendSale} from '../services/saleOperations';

type Product={id:string,nombre:string,codigo:string,ean:string,categoria:string,precio:number,stock:number,activo:boolean};
export type CartLine={producto:Product,cantidad:number,promocion?:'normal'|'2x1'|'3x2'|'precio',promocionId?:string,precioPromocional?:string,descuentoTipo?:'ninguno'|'porcentaje'|'monto',descuento?:string};
type Promotion={id:string,producto_id:string,nombre:string,activa:boolean,inicio:string|null,fin:string|null};
type Payment={medio:'efectivo'|'debito'|'credito'|'transferencia'|'otro',monto:string,recibido:string};
type Register={id:string,nombre:string};
type ShiftChoice={id:string,nombre:string};

export default function PosSales({empresa,sucursal,role,cart,setCart}:{empresa:string,sucursal:string,role:string,cart:CartLine[],setCart:React.Dispatch<React.SetStateAction<CartLine[]>>}){
  const [products,setProducts]=useState<Product[]>([]),[query,setQuery]=useState(''),[category,setCategory]=useState('');
  const [promotions,setPromotions]=useState<Promotion[]>([]);
  const [camera,setCamera]=useState(false),[message,setMessage]=useState(''),[loading,setLoading]=useState(true);
  const [permission,requestPermission]=useCameraPermissions();
  const [checkout,setCheckout]=useState(false),[busy,setBusy]=useState(false),[pending,setPending]=useState(false);
  const [completed,setCompleted]=useState('');
  const [cancelRequested,setCancelRequested]=useState(false);
  const [choices,setChoices]=useState<ShiftChoice[]>([]),[shift,setShift]=useState('');
  const [taxReference,setTaxReference]=useState('');
  const [discountType,setDiscountType]=useState<'ninguno'|'porcentaje'|'monto'>('ninguno'),[discount,setDiscount]=useState('0');
  const [calculated,setCalculated]=useState<{total:string,descuento:string,neto:string,impuesto:string}|null>(null);
  const [payments,setPayments]=useState<Payment[]>([{medio:'efectivo',monto:'',recibido:''}]);
  const submitLock=useRef(false);
  const lock=useRef(false),wide=useWindowDimensions().width>=900;
  const {colors}=useTheme();
  const canSell=['propietario','encargado','vendedor'].includes(role);
  const canDiscount=['propietario','encargado'].includes(role);
  useEffect(()=>{let live=true;setLoading(true);setMessage('');
    Promise.all([core('/productos?empresa_id='+empresa+'&sucursal_id='+sucursal),core('/pos/promociones?empresa_id='+empresa)]).then(([rows,promos])=>{if(live){setProducts(rows.filter((p:Product)=>p.activo));setPromotions(promos)}})
      .catch(e=>{if(live)setMessage(e.message)}).finally(()=>{if(live)setLoading(false)});
    return()=>{live=false};
  },[empresa,sucursal]);
  useEffect(()=>{let live=true;pendingSale(empresa).then(value=>{if(live)setPending(!!value)}).catch(()=>{});return()=>{live=false}},[empresa]);
  const money=(value:number)=>'$'+value.toLocaleString('es-CL');
  const categories=Array.from(new Set(products.map(p=>p.categoria).filter(Boolean))).sort();
  const filtered=products.filter(p=>(!category||p.categoria===category)&&[p.nombre,p.codigo,p.ean].some(s=>(s||'').toLowerCase().includes(query.trim().toLowerCase())));
  const units=cart.reduce((sum,line)=>sum+line.cantidad,0),total=cart.reduce((sum,line)=>sum+line.cantidad*line.producto.precio,0);
  function add(product:Product){
    if(!canSell||pending||busy)return;
    const existing=cart.find(line=>line.producto.id===product.id);
    if(product.stock<=(existing?.cantidad||0)){setMessage('No hay más unidades disponibles de '+product.nombre);return}
    setMessage('');setCart(previous=>{
      const current=previous.find(line=>line.producto.id===product.id);
      if((current?.cantidad||0)>=product.stock)return previous;
      return current?previous.map(line=>line.producto.id===product.id?{...line,cantidad:line.cantidad+1}:line):[...previous,{producto:product,cantidad:1}];
    });
  }
  function scan(code:string){
    if(lock.current)return;lock.current=true;setCamera(false);setQuery(code);
    const item=products.find(p=>p.codigo===code||p.ean===code);
    if(item)add(item);else setMessage('El código no está en el catálogo de esta empresa. Regístralo en Stock antes de venderlo.');
    setTimeout(()=>{lock.current=false},1000);
  }
  function cartBody(){
    if(discountType!=='ninguno'&&(!/^\d+(\.\d{1,2})?$/.test(discount)||(discountType==='porcentaje'&&Number(discount)>100)))throw Error('Revisa el descuento general');
    for(const line of cart){
      if(line.promocion==='precio'&&!/^\d+$/.test(line.precioPromocional||''))throw Error('Ingresa el precio promocional en pesos para '+line.producto.nombre);
      if(line.descuentoTipo&&line.descuentoTipo!=='ninguno'&&(!/^\d+(\.\d{1,2})?$/.test(line.descuento||'')||(line.descuentoTipo==='porcentaje'&&Number(line.descuento)>100)))
        throw Error('Revisa el descuento de '+line.producto.nombre);
    }
    return {sucursal_id:sucursal,productos:cart.map(line=>({producto_id:line.producto.id,cantidad:line.cantidad,promocion:line.promocion||'normal',promocion_id:line.promocionId||null,
      ...(line.promocion==='precio'?{precio_promocional:line.precioPromocional||''}:{}),descuento_tipo:line.descuentoTipo||'ninguno',descuento:line.descuento||'0'})),
      descuento_tipo:discountType,descuento:discountType==='ninguno'?'0':discount};
  }
  async function openPayment(){
    if(submitLock.current)return;submitLock.current=true;setBusy(true);setMessage('');
    try{
      const body=cartBody();
      const totals=await core('/pos/carrito/calcular?empresa_id='+empresa,body);
      const registers:Register[]=await core('/pos/cajas?empresa_id='+empresa+'&sucursal_id='+sucursal);
      const active=await Promise.all(registers.map(async box=>{
        try{const current=await core('/pos/turnos/actual?empresa_id='+empresa+'&caja_id='+box.id);return current?{id:current.id,nombre:box.nombre}:null}
        catch(error){if(error instanceof Error&&'status' in error&&error.status===403)return null;throw error}
      }));
      const available=active.filter((x):x is ShiftChoice=>!!x);
      if(!available.length)throw Error('Abre una caja en esta sucursal antes de continuar al pago.');
      setChoices(available);setShift(available[0].id);setCalculated(totals);
      setPayments([{medio:'efectivo',monto:String(totals.total),recibido:String(totals.total)}]);setCheckout(true);
    }catch(e){setMessage(e instanceof Error?e.message:'No se pudo calcular el carrito')}
    finally{setBusy(false);submitLock.current=false}
  }
  async function confirm(retry=false){
    if(submitLock.current)return;submitLock.current=true;setBusy(true);setMessage('');
    try{
      if(!retry&&Number(calculated?.total)>0){
        if(payments.some(p=>!/^\d+$/.test(p.monto)||!Number.isSafeInteger(Number(p.monto))||Number(p.monto)<=0))throw Error('Ingresa un monto positivo en pesos para cada medio de pago.');
        if(payments.some(p=>p.medio==='efectivo'&&(!/^\d+$/.test(p.recibido)||!Number.isSafeInteger(Number(p.recibido))||Number(p.recibido)<Number(p.monto))))throw Error('El efectivo recibido debe cubrir el monto aplicado.');
        if(payments.reduce((sum,p)=>sum+Number(p.monto),0)!==Number(calculated?.total))throw Error('La suma de los pagos debe coincidir con el total de la venta.');
      }
      const result=retry?await sendSale(empresa):await sendSale(empresa,'/pos/ventas?empresa_id='+empresa,
        {...cartBody(),turno_id:shift,referencia_tributaria:taxReference.trim()||null,pagos:Number(calculated?.total)===0?[]:payments.map(p=>({medio:p.medio,monto:p.monto,...(p.medio==='efectivo'?{recibido:p.recibido}:{})}))});
      setCart([]);setCheckout(false);setPending(false);setCalculated(null);setDiscountType('ninguno');setDiscount('0');setTaxReference('');setMessage('');setCompleted(result.folio);
      try{const rows=await core('/productos?empresa_id='+empresa+'&sucursal_id='+sucursal);setProducts(rows.filter((p:Product)=>p.activo))}catch{/* La venta ya fue confirmada; no ofrecer reintentarla. */}
    }catch(e){setMessage(e instanceof Error?e.message:'No se pudo confirmar la venta');setPending(!!await pendingSale(empresa).catch(()=>null))}
    finally{setBusy(false);submitLock.current=false}
  }
  const cancelPanel=cancelRequested&&<Panel><Text>¿Cancelar la venta y vaciar el carrito?</Text>
    <Button label="Confirmar cancelación" disabled={busy||pending} onPress={()=>{setCart([]);setCheckout(false);setCalculated(null);setCancelRequested(false);setDiscountType('ninguno');setDiscount('0');setTaxReference('');setMessage('Venta cancelada')}}/>
    <Button label="Seguir con la venta" disabled={busy} onPress={()=>setCancelRequested(false)}/></Panel>;
  if(completed)return <Panel><Text style={{fontSize:25,fontWeight:'700'}}>Venta confirmada</Text><Text>Folio {completed}</Text>
    <Button label="Nueva venta" onPress={()=>setCompleted('')}/></Panel>;
  if(checkout&&calculated)return <View style={{gap:14}}><Text style={{fontSize:27,fontWeight:'700'}}>Registrar pago</Text>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    <Panel><Text style={{fontWeight:'700'}}>Caja</Text>{choices.map(c=><Button key={c.id} label={c.nombre+(shift===c.id?' · Seleccionada':'')} disabled={busy||pending} onPress={()=>setShift(c.id)}/>)}</Panel>
    <Panel><Text>Subtotal con descuentos: {money(Number(calculated.total))}</Text><Text>Descuento: {money(Number(calculated.descuento))}</Text>
      <Text>IVA referencial incluido (19 %): {money(Number(calculated.impuesto))}</Text><Text>Este cálculo supone precios y costos con IVA incluido; no determina impuestos para productos exentos.</Text><Text style={{fontSize:22,fontWeight:'700'}}>Total {money(Number(calculated.total))}</Text></Panel>
    <Field label="Referencia tributaria externa (opcional)" value={taxReference} onChange={setTaxReference}/>
    {Number(calculated.total)>0&&payments.map((payment,index)=><Panel key={index}><Text style={{fontWeight:'700'}}>Medio de pago {index+1}</Text>
      <View style={{flexDirection:'row',flexWrap:'wrap',gap:6}}>{(['efectivo','debito','credito','transferencia','otro'] as const).map(method=><Button key={method} label={method+(payment.medio===method?' · Seleccionado':'')} disabled={busy||pending} onPress={()=>setPayments(current=>current.map((p,i)=>i===index?{...p,medio:method}:p))}/>)}</View>
      <Field label={'Monto aplicado '+(index+1)} value={payment.monto} onChange={value=>setPayments(current=>current.map((p,i)=>i===index?{...p,monto:value}:p))}/>
      {payment.medio==='efectivo'&&<><Field label={'Efectivo recibido '+(index+1)} value={payment.recibido} onChange={value=>setPayments(current=>current.map((p,i)=>i===index?{...p,recibido:value}:p))}/><Text>Vuelto: {money(Math.max(0,Number(payment.recibido||0)-Number(payment.monto||0)))}</Text></>}
      {payments.length>1&&<Button label={'Quitar pago '+(index+1)} disabled={busy||pending} onPress={()=>setPayments(current=>current.filter((_,i)=>i!==index))}/>}</Panel>)}
    {Number(calculated.total)>0&&<Button label="Agregar medio de pago" disabled={busy||pending} onPress={()=>setPayments(current=>[...current,{medio:'debito',monto:'',recibido:''}])}/>}
    <Button label={pending?'Recuperar venta pendiente':'Confirmar venta'} disabled={busy||(!pending&&!shift)} onPress={()=>void confirm(pending)}/>
    {!pending&&<Button label="Volver al carrito" disabled={busy} onPress={()=>setCheckout(false)}/>}
    {!pending&&!cancelRequested&&<Button label="Cancelar venta" disabled={busy} onPress={()=>setCancelRequested(true)}/>}
    {cancelPanel}
  </View>;
  return <View style={{gap:14}}>
    <View><Text style={{fontSize:27,fontWeight:'700'}}>Nueva venta</Text><Text>Selecciona o escanea productos de tu sucursal.</Text></View>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {pending&&<Panel><Text>Hay una venta pendiente de confirmar.</Text><Button label="Recuperar venta pendiente" disabled={busy} onPress={()=>void confirm(true)}/></Panel>}
    <View style={{flexDirection:wide?'row':'column',gap:16,alignItems:'stretch'}}>
      <View style={{flex:wide?2:undefined,gap:12}}>
        <Field label="Buscar nombre o código" value={query} onChange={setQuery}/>
        <Button label={camera?'Cerrar cámara':'Escanear producto'} onPress={async()=>{
          if(camera){setCamera(false);return}
          try{const result=permission?.granted?permission:await requestPermission();if(result.granted)setCamera(true);else setMessage('Activa el permiso de cámara para escanear.')}
          catch{setMessage('No se pudo acceder a la cámara en este dispositivo.')}
        }}/>
        {camera&&<CameraView style={{height:230,borderRadius:12,overflow:'hidden'}} barcodeScannerSettings={{barcodeTypes:['ean13','ean8','upc_a','upc_e','code128']}} onBarcodeScanned={event=>scan(event.data)}/>}
        <View style={{flexDirection:'row',flexWrap:'wrap',gap:6}}>{['',...categories].map(value=><Pressable key={value||'all'} accessibilityRole="button" accessibilityState={{selected:category===value}} onPress={()=>setCategory(value)} style={{paddingHorizontal:12,paddingVertical:8,borderWidth:1,borderColor:colors.line,borderRadius:16,backgroundColor:category===value?colors.accent:colors.surface}}><Text style={{color:category===value?'#FFFFFF':colors.ink}}>{value||'Todos'}</Text></Pressable>)}</View>
        {loading?<Text>Cargando productos…</Text>:!filtered.length?<Panel><Text>No hay productos que coincidan con la búsqueda.</Text></Panel>:<View style={{flexDirection:'row',flexWrap:'wrap',gap:10}}>{filtered.map(product=><Pressable key={product.id} accessibilityRole="button" accessibilityLabel={'Agregar '+product.nombre} disabled={!canSell||product.stock<=0} onPress={()=>add(product)} style={{width:'48%',minWidth:130,flexGrow:1,maxWidth:wide?'48%':undefined,backgroundColor:colors.surface,borderColor:colors.line,borderWidth:1,borderRadius:12,padding:14,gap:6}}><Text style={{fontSize:16,fontWeight:'700'}}>{product.nombre}</Text><Text style={{fontWeight:'700'}}>{money(product.precio)}</Text><Text>Disponible: {product.stock}</Text></Pressable>)}</View>}
      </View>
      <View style={{flex:wide?1:undefined}}><Panel><Text style={{fontSize:20,fontWeight:'700'}}>Carrito · {units} unidades</Text>
        {!cart.length&&<Text>Agrega productos para comenzar.</Text>}
        {cart.map(line=><View key={line.producto.id} style={{borderBottomColor:colors.line,borderBottomWidth:1,paddingBottom:10,gap:6}}><Text style={{fontWeight:'700'}}>{line.producto.nombre} · {money(line.producto.precio*line.cantidad)}</Text><View style={{flexDirection:'row',alignItems:'center',gap:10}}>
          <Button disabled={busy||pending} label={'− '+line.producto.nombre} onPress={()=>setCart(current=>current.flatMap(x=>x.producto.id!==line.producto.id?[x]:x.cantidad>1?[{...x,cantidad:x.cantidad-1}]:[]))}/><Text>{line.cantidad}</Text>
          <Button disabled={busy||pending} label={'+ '+line.producto.nombre} onPress={()=>add(line.producto)}/></View>
          <Button disabled={busy||pending} label={'Quitar '+line.producto.nombre} onPress={()=>setCart(current=>current.filter(x=>x.producto.id!==line.producto.id))}/>
          {canDiscount&&<><Text>Promoción por producto</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:5}}>{(['normal','2x1','3x2','precio'] as const).map(promo=><Button key={promo} disabled={busy||pending} label={promo+(!line.promocionId&&(line.promocion||'normal')===promo?' ✓':'')} onPress={()=>setCart(current=>current.map(x=>x.producto.id===line.producto.id?{...x,promocion:promo,promocionId:undefined,descuentoTipo:'ninguno',descuento:'0'}:x))}/>)}</View>
            {promotions.filter(p=>p.producto_id===line.producto.id&&p.activa&&(!p.inicio||new Date(p.inicio).getTime()<=Date.now())&&(!p.fin||new Date(p.fin).getTime()>=Date.now())).map(p=><Button key={p.id} disabled={busy||pending} label={'Promoción '+p.nombre+(line.promocionId===p.id?' ✓':'')} onPress={()=>setCart(current=>current.map(x=>x.producto.id===line.producto.id?{...x,promocion:'normal',promocionId:p.id,descuentoTipo:'ninguno',descuento:'0'}:x))}/>)}
            {line.promocion==='precio'&&<Field label={'Precio promocional '+line.producto.nombre} value={line.precioPromocional||''} onChange={value=>setCart(current=>current.map(x=>x.producto.id===line.producto.id?{...x,precioPromocional:value}:x))}/>}
            {!line.promocionId&&(!line.promocion||line.promocion==='normal')&&<><Text>Descuento por producto</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:5}}>{(['ninguno','porcentaje','monto'] as const).map(type=><Button key={type} disabled={busy||pending} label={'Producto '+type+((line.descuentoTipo||'ninguno')===type?' ✓':'')} onPress={()=>setCart(current=>current.map(x=>x.producto.id===line.producto.id?{...x,descuentoTipo:type,descuento:'0'}:x))}/>)}</View>
              {line.descuentoTipo&&line.descuentoTipo!=='ninguno'&&<Field label={'Descuento '+line.producto.nombre} value={line.descuento||''} onChange={value=>setCart(current=>current.map(x=>x.producto.id===line.producto.id?{...x,descuento:value}:x))}/>}</>}</>}</View>)}
        <Text style={{fontSize:22,fontWeight:'700'}}>Subtotal {money(total)}</Text>
        {canDiscount&&!!cart.length&&<><Text>Descuento general</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:5}}>{(['ninguno','porcentaje','monto'] as const).map(type=><Button key={type} disabled={busy||pending} label={'General '+type+(discountType===type?' ✓':'')} onPress={()=>{setDiscountType(type);setDiscount('0')}}/>)}</View>
          {discountType!=='ninguno'&&<Field label={discountType==='monto'?'Descuento general en pesos':'Descuento general (%)'} value={discount} onChange={setDiscount}/>}</>}
        {!!cart.length&&<Button label="Continuar al pago" disabled={busy||pending||!canSell} onPress={()=>void openPayment()}/>}
        {!!cart.length&&!cancelRequested&&<Button label="Cancelar carrito" disabled={busy||pending} onPress={()=>setCancelRequested(true)}/>}
        {cancelPanel}
        <Text>Los importes finales se calculan al continuar al pago.</Text>
      </Panel></View>
    </View>
  </View>;
}
