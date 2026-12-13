import {useEffect,useRef,useState} from 'react';
import {View} from 'react-native';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';
import {pendingRefund,sendRefund} from '../services/refundOperations';

type Sale={id:string,folio:string,fecha:string,subtotal:string,descuento:string,neto:string,impuesto:string,total:string,estado:string,referencia_tributaria?:string|null};
type Detail={empresa:string,sucursal:string,venta:Sale,productos:{id:string,producto_id:string,nombre:string,cantidad:number,devuelto:number,precio_original:string,descuento:string,total:string}[],pagos:{medio:string,monto:string}[],aviso:string};
type ShiftChoice={id:string,nombre:string};

export default function PosHistory({empresa,sucursal,role}:{empresa:string,sucursal:string,role:string}){
  const [sales,setSales]=useState<Sale[]>([]),[detail,setDetail]=useState<Detail|null>(null),[folio,setFolio]=useState('');
  const [from,setFrom]=useState(''),[to,setTo]=useState(''),[seller,setSeller]=useState(''),[methodFilter,setMethodFilter]=useState(''),[statusFilter,setStatusFilter]=useState('');
  const [error,setError]=useState(''),[busy,setBusy]=useState(false),[offset,setOffset]=useState(0);
  const [info,setInfo]=useState(''),[mode,setMode]=useState<'devolucion'|'anulacion'|null>(null),[pending,setPending]=useState(false);
  const [quantities,setQuantities]=useState<Record<string,string>>({}),[usable,setUsable]=useState<Record<string,boolean>>({});
  const [reason,setReason]=useState(''),[method,setMethod]=useState<'efectivo'|'debito'|'credito'|'transferencia'|'otro'>('efectivo');
  const [choices,setChoices]=useState<ShiftChoice[]>([]),[shift,setShift]=useState(''),[cancelUsable,setCancelUsable]=useState(true);
  const actionLock=useRef(false),canRefund=['propietario','encargado'].includes(role);
  async function load(next=0,search=folio){setBusy(true);setError('');try{
    const params=[['folio',search],['desde',from],['hasta',to],['vendedor_id',seller],['medio',methodFilter],['estado',statusFilter]]
      .filter(([,value])=>value.trim()).map(([key,value])=>'&'+key+'='+encodeURIComponent(value.trim())).join('');
    const rows=await core('/pos/ventas?empresa_id='+empresa+'&sucursal_id='+sucursal+'&limit=20&offset='+next+params);
    setSales(rows);setOffset(next);setDetail(null);
  }catch(e){setError(e instanceof Error?e.message:'No se pudo cargar el historial')}finally{setBusy(false)}}
  useEffect(()=>{void load(0,'')},[empresa,sucursal]);
  useEffect(()=>{let live=true;pendingRefund(empresa).then(value=>{if(live)setPending(!!value)}).catch(()=>{});return()=>{live=false}},[empresa]);
  const money=(value:string)=>'$'+Number(value).toLocaleString('es-CL');
  async function prepare(next:'devolucion'|'anulacion'){
    if(actionLock.current)return;actionLock.current=true;setBusy(true);setError('');
    try{
      const boxes:{id:string,nombre:string}[]=await core('/pos/cajas?empresa_id='+empresa+'&sucursal_id='+sucursal);
      const rows=await Promise.all(boxes.map(async box=>{const current=await core('/pos/turnos/actual?empresa_id='+empresa+'&caja_id='+box.id);return current?{id:current.id,nombre:box.nombre}:null}));
      const available=rows.filter((item):item is ShiftChoice=>!!item);
      if(!available.length)throw Error('Abre una caja en esta sucursal para registrar la operación.');
      setChoices(available);setShift(available[0].id);setQuantities({});setUsable({});setReason('');setMode(next);
    }catch(e){setError(e instanceof Error?e.message:'No se pudo iniciar la operación')}finally{setBusy(false);actionLock.current=false}
  }
  async function submit(retry=false){
    if(actionLock.current)return;actionLock.current=true;setBusy(true);setError('');setInfo('');
    try{
      let result;
      if(retry) result=await sendRefund(empresa);
      else{
        if(!detail||!mode||!reason.trim()||!shift)throw Error('Selecciona la caja e ingresa el motivo.');
        let body:Record<string,unknown>={turno_id:shift,motivo:reason.trim(),medio:method};
        if(mode==='anulacion')body={...body,apto:cancelUsable};
        else{
          const selected=detail.productos.filter(line=>Number(quantities[line.id]||0)>0);
          if(!selected.length||selected.some(line=>!/^\d+$/.test(quantities[line.id])||Number(quantities[line.id])>line.cantidad-line.devuelto))
            throw Error('Ingresa cantidades enteras dentro de lo disponible para devolución.');
          body={...body,productos:selected.map(line=>({detalle_venta_id:line.id,cantidad:Number(quantities[line.id]),apto:!!usable[line.id]}))};
        }
        result=await sendRefund(empresa,'/pos/ventas/'+detail.venta.id+'/'+(mode==='anulacion'?'anular':'devoluciones')+'?empresa_id='+empresa,body);
      }
      setInfo('Operación registrada · Importe reintegrado '+money(String(result.total)));setPending(false);setMode(null);setDetail(null);
      await load(offset);
    }catch(e){setError(e instanceof Error?e.message:'No se pudo completar la operación');setPending(!!await pendingRefund(empresa).catch(()=>null))}
    finally{setBusy(false);actionLock.current=false}
  }
  return <View style={{gap:14}}><Text style={{fontSize:27,fontWeight:'700'}}>Historial de ventas</Text>
    {!!error&&<Text accessibilityRole="alert">{error}</Text>}
    {!!info&&<Text accessibilityRole="status">{info}</Text>}
    {pending&&<Panel><Text>Hay una devolución o anulación pendiente de confirmar.</Text><Button label="Recuperar devolución pendiente" disabled={busy} onPress={()=>void submit(true)}/></Panel>}
    <Field label="Buscar por folio" value={folio} onChange={setFolio}/>
    <Panel><Text>Filtros opcionales. Para fechas usa ISO con zona horaria.</Text>
      <Field label="Desde" value={from} onChange={setFrom}/><Field label="Hasta" value={to} onChange={setTo}/>
      <Field label="Identificador del vendedor" value={seller} onChange={setSeller}/>
      <Text>Medio de pago</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:5}}>{['','efectivo','debito','credito','transferencia','otro'].map(value=><Button key={value||'todos'} label={'Medio '+(value||'todos')+(methodFilter===value?' ✓':'')} disabled={busy} onPress={()=>setMethodFilter(value)}/>)}</View>
      <Text>Estado</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:5}}>{['','confirmada','devuelta_parcial','devuelta','anulada'].map(value=><Button key={value||'todos'} label={'Estado '+(value||'todos')+(statusFilter===value?' ✓':'')} disabled={busy} onPress={()=>setStatusFilter(value)}/>)}</View>
    </Panel><Button label="Buscar venta" disabled={busy} onPress={()=>void load()}/>
    {busy&&<Text>Cargando…</Text>}
    {!busy&&!sales.length&&<Panel><Text>No hay ventas para mostrar.</Text></Panel>}
    {sales.map(s=><Panel key={s.id}><Text style={{fontWeight:'700'}}>{s.folio} · {money(s.total)}</Text><Text>{new Date(s.fecha).toLocaleString('es-CL')} · {s.estado}</Text>
      <Button label={'Ver comprobante '+s.folio} disabled={busy} onPress={async()=>{setBusy(true);setError('');try{setDetail(await core('/pos/ventas/'+s.id+'/comprobante?empresa_id='+empresa))}catch(e){setError(e instanceof Error?e.message:'No se pudo cargar el comprobante')}finally{setBusy(false)}}}/></Panel>)}
    <View style={{flexDirection:'row',gap:10}}>{offset>0&&<Button label="Anterior" disabled={busy} onPress={()=>void load(Math.max(0,offset-20))}/>} {sales.length===20&&<Button label="Siguiente" disabled={busy} onPress={()=>void load(offset+20)}/>}</View>
    {detail&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>Comprobante interno</Text><Text>{detail.aviso}</Text><Text>{detail.empresa} · {detail.sucursal}</Text><Text>{detail.venta.folio} · {new Date(detail.venta.fecha).toLocaleString('es-CL')}</Text>
      {!!detail.venta.referencia_tributaria&&<Text>Referencia tributaria externa: {detail.venta.referencia_tributaria}</Text>}
      {detail.productos.map(line=><Text key={line.producto_id}>{line.nombre} × {line.cantidad} · Precio {money(line.precio_original)} · Descuento {money(line.descuento)} · {money(line.total)}</Text>)}
      <Text>Subtotal {money(detail.venta.subtotal)} · Descuento {money(detail.venta.descuento)}</Text>
      <Text>Neto referencial {money(detail.venta.neto)} · IVA referencial {money(detail.venta.impuesto)}</Text>
      <Text style={{fontWeight:'700'}}>Total {money(detail.venta.total)}</Text>{detail.pagos.map((payment,index)=><Text key={index}>{payment.medio} · {money(payment.monto)}</Text>)}
      {canRefund&&!pending&&!mode&&detail.venta.estado!=='devuelta'&&detail.venta.estado!=='anulada'&&<><Button label="Registrar devolución" disabled={busy} onPress={()=>void prepare('devolucion')}/>{detail.venta.estado==='confirmada'&&<Button label="Anular venta" disabled={busy} onPress={()=>void prepare('anulacion')}/>}</>}
      {!mode&&<Button label="Cerrar comprobante" onPress={()=>setDetail(null)}/>}</Panel>}
    {mode&&detail&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>{mode==='anulacion'?'Confirmar anulación':'Registrar devolución'}</Text>
      <Text>Selecciona la caja abierta en la que se registrará el reintegro.</Text>{choices.map(c=><Button key={c.id} label={c.nombre+(shift===c.id?' · Seleccionada':'')} disabled={busy||pending} onPress={()=>setShift(c.id)}/>)}
      <Field label="Motivo" value={reason} onChange={setReason}/>
      <Text>Medio del reintegro</Text><View style={{flexDirection:'row',flexWrap:'wrap',gap:6}}>{(['efectivo','debito','credito','transferencia','otro'] as const).map(value=><Button key={value} label={value+(method===value?' · Seleccionado':'')} disabled={busy||pending} onPress={()=>setMethod(value)}/>)}</View>
      {mode==='devolucion'?detail.productos.map(line=><View key={line.id} style={{gap:6}}><Text>{line.nombre} · Disponibles para devolución: {line.cantidad-line.devuelto}</Text>
        <Field label={'Cantidad a devolver '+line.nombre} value={quantities[line.id]||''} onChange={value=>setQuantities(old=>({...old,[line.id]:value}))}/>
        <Button label={(usable[line.id]?'Apto para venta':'No apto para venta')+' · '+line.nombre} disabled={busy||pending} onPress={()=>setUsable(old=>({...old,[line.id]:!old[line.id]}))}/></View>):
        <Button label={cancelUsable?'Productos aptos para venta':'Productos no aptos para venta'} disabled={busy||pending} onPress={()=>setCancelUsable(!cancelUsable)}/>}
      <Button label={mode==='anulacion'?'Confirmar anulación':'Confirmar devolución'} disabled={busy||pending||!reason.trim()} onPress={()=>void submit()}/>
      <Button label="Cancelar operación" disabled={busy||pending} onPress={()=>setMode(null)}/>
    </Panel>}
  </View>;
}
