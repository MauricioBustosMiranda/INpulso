import {useCallback,useEffect,useRef,useState} from 'react';
import {View} from 'react-native';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';
import {pendingCash,sendCash} from '../services/cashOperations';

type Register={id:string,nombre:string,activa:boolean,asignado_id:string|null};
type Shift={id:string,estado:string,fondo_inicial:number,abierto?:string,cerrado?:string|null,efectivo_esperado?:number|null,efectivo_contado?:number|null,diferencia?:number|null};
type Summary={efectivo_esperado:number,cantidad_ventas?:number,ventas_por_medio?:Record<string,number>,devoluciones?:number,movimientos:{id:string,tipo:string,monto:number,motivo:string}[]};

export default function PosCash({empresa,sucursal,role}:{empresa:string,sucursal:string,role:string}) {
  const [boxes,setBoxes]=useState<Register[]>([]),[selected,setSelected]=useState('');
  const [shift,setShift]=useState<Shift|null>(null),[summary,setSummary]=useState<Summary|null>(null);
  const [name,setName]=useState(''),[assigned,setAssigned]=useState(''),[fund,setFund]=useState('0');
  const [amount,setAmount]=useState(''),[reason,setReason]=useState(''),[count,setCount]=useState('');
  const [showCreate,setShowCreate]=useState(false);
  const [editingBox,setEditingBox]=useState(''),[boxActive,setBoxActive]=useState(true);
  const [hasPending,setHasPending]=useState(false);
  const [history,setHistory]=useState<Shift[]|null>(null);
  const [confirmClose,setConfirmClose]=useState(false);
  const actionLock=useRef(false);
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false),[loading,setLoading]=useState(true);
  const query='?empresa_id='+empresa;
  const canManage=role==='propietario'||role==='encargado';
  const canOperate=canManage||role==='vendedor';
  const money=(value:number)=>'$'+value.toLocaleString('es-CL');
  const integer=(value:string)=>/^\d+$/.test(value)&&Number.isSafeInteger(Number(value))?Number(value):null;
  const refresh=useCallback(async()=>{
    const list: Register[]=await core('/pos/cajas'+query+'&sucursal_id='+sucursal);
    setBoxes(list);setSelected(previous=>list.some(x=>x.id===previous)?previous:list[0]?.id||'');
  },[empresa,sucursal]);
  useEffect(()=>{let live=true;setLoading(true);refresh().catch(e=>{if(live)setMessage(e.message)}).finally(()=>{if(live)setLoading(false)});return()=>{live=false}},[refresh]);
  useEffect(()=>{let live=true;pendingCash(empresa).then(value=>{if(live)setHasPending(!!value)}).catch(()=>{});return()=>{live=false}},[empresa]);
  useEffect(()=>{let live=true;setShift(null);setSummary(null);if(!selected)return;
    core('/pos/turnos/actual'+query+'&caja_id='+selected).then(async current=>{
      if(!live)return;setShift(current);
      if(current){const result=await core('/pos/turnos/'+current.id+'/resumen'+query);if(live)setSummary(result)}
    }).catch(e=>{if(live)setMessage(e.message)});return()=>{live=false};
  },[selected,empresa]);
  async function run(action:()=>Promise<void>){if(actionLock.current)return;actionLock.current=true;setBusy(true);setMessage('');try{await action()}catch(e){setMessage(e instanceof Error?e.message:'No se pudo completar la operación')}finally{setHasPending(!!await pendingCash(empresa).catch(()=>null));setBusy(false);actionLock.current=false}}
  async function reloadShift(){const current=await core('/pos/turnos/actual'+query+'&caja_id='+selected);setShift(current);setSummary(current?await core('/pos/turnos/'+current.id+'/resumen'+query):null)}
  return <View style={{gap:16}}>
    <View><Text style={{fontSize:28,fontWeight:'700'}}>Caja</Text><Text>Abre y controla un turno de tu sucursal.</Text></View>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {hasPending&&<Panel><Text>Hay un movimiento de caja pendiente de confirmar.</Text><Button label="Recuperar movimiento de caja" disabled={busy} onPress={()=>run(async()=>{await sendCash(empresa);setMessage('Movimiento recuperado');if(selected)await reloadShift()})}/></Panel>}
    {loading?<Text>Cargando cajas…</Text>:!boxes.length?<Panel><Text style={{fontWeight:'700'}}>Aún no hay cajas en esta sucursal</Text><Text>{canManage?'Crea una caja para comenzar a registrar turnos.':'Un propietario o encargado puede crear la primera caja.'}</Text>
      {canManage&&!showCreate&&<Button label="+ Crear mi primera caja" disabled={busy} onPress={()=>setShowCreate(true)}/>}</Panel>:
      <Panel><Text style={{fontSize:18,fontWeight:'700'}}>Selecciona una caja</Text>{boxes.map(box=><View key={box.id} style={{gap:6}}><Button label={box.nombre+(selected===box.id?' · Seleccionada':'')+(box.activa?'':' · Inactiva')} disabled={busy} onPress={()=>{setMessage('');setSelected(box.id)}}/>
        {canManage&&<Button label={'Configurar '+box.nombre} disabled={busy} onPress={()=>{setEditingBox(box.id);setName(box.nombre);setAssigned(box.asignado_id||'');setBoxActive(box.activa);setShowCreate(true)}}/>}</View>)}</Panel>}
    {canManage&&boxes.length>0&&!showCreate&&<Button label="+ Crear otra caja" disabled={busy} onPress={()=>{setEditingBox('');setName('');setAssigned('');setBoxActive(true);setShowCreate(true)}}/>}
    {canManage&&showCreate&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>{editingBox?'Configurar caja':'Nueva caja'}</Text>
      <Field label="Nombre de la caja" value={name} onChange={setName}/><Field label="Identificador del vendedor asignado (opcional)" value={assigned} onChange={setAssigned}/>
      {!!editingBox&&<Button label={boxActive?'Caja activa':'Caja inactiva'} disabled={busy} onPress={()=>setBoxActive(!boxActive)}/>}
      <Button label={editingBox?'Guardar caja':'Crear caja'} disabled={busy||!name.trim()} onPress={()=>run(async()=>{await core('/pos/cajas'+(editingBox?'/'+editingBox:'')+query,{sucursal_id:sucursal,nombre:name.trim(),asignado_id:assigned.trim()||null,...(editingBox?{activa:boxActive}:{})},editingBox?'PATCH':undefined);setName('');setAssigned('');setEditingBox('');setShowCreate(false);await refresh();setMessage(editingBox?'Caja actualizada':'Caja creada')})}/>
      <Button label="Cancelar" disabled={busy} onPress={()=>{setShowCreate(false);setEditingBox('');setName('');setAssigned('')}}/></Panel>}
    {!!selected&&!boxes.find(box=>box.id===selected)?.activa&&<Panel><Text>Esta caja está inactiva. Un propietario o encargado puede activarla.</Text></Panel>}
    {!!selected&&!!boxes.find(box=>box.id===selected)?.activa&&canOperate&&!shift&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Abrir turno</Text><Field label="Fondo inicial en pesos" value={fund} onChange={setFund}/>
      <Button label="Abrir caja" disabled={busy||integer(fund)===null} onPress={()=>run(async()=>{await core('/pos/turnos/abrir'+query,{caja_id:selected,fondo_inicial:integer(fund)});await reloadShift();setMessage('Caja abierta')})}/></Panel>}
    {!!shift&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Turno abierto</Text>
      <Text>Fondo inicial: {money(shift.fondo_inicial)}</Text><Text style={{fontWeight:'700'}}>Efectivo esperado: {summary?money(summary.efectivo_esperado):'Cargando…'}</Text>
      {summary&&<><Text>Ventas del turno: {summary.cantidad_ventas||0}</Text>{Object.entries(summary.ventas_por_medio||{}).map(([method,value])=><Text key={method}>{method}: {money(value)}</Text>)}<Text>Devoluciones: {money(summary.devoluciones||0)}</Text></>}
      {summary?.movimientos.map(m=><Text key={m.id}>{m.tipo==='ingreso'?'+':'−'} {money(m.monto)} · {m.motivo}</Text>)}
      {canManage&&<><Field label="Monto de movimiento en pesos" value={amount} onChange={setAmount}/><Field label="Motivo del movimiento" value={reason} onChange={setReason}/>
        {(['ingreso','retiro'] as const).map(type=><Button key={type} label={type==='ingreso'?'Registrar ingreso':'Registrar retiro'} disabled={busy||hasPending||!integer(amount)||!reason.trim()} onPress={()=>run(async()=>{await sendCash(empresa,'/pos/turnos/'+shift.id+'/movimientos'+query,{tipo:type,monto:integer(amount),motivo:reason.trim()});setAmount('');setReason('');await reloadShift();setMessage('Movimiento registrado')})}/>)}</>}
      {canOperate&&<><Field label="Efectivo contado en pesos" value={count} onChange={value=>{setCount(value);setConfirmClose(false)}}/>
        {!confirmClose?<Button label="Revisar cierre de caja" disabled={busy||integer(count)===null||!summary} onPress={()=>setConfirmClose(true)}/>:
          <View style={{gap:10}}><Text style={{fontWeight:'700'}}>Confirma el cierre del turno</Text>
          <Text>Efectivo esperado: {money(summary?.efectivo_esperado||0)} · Contado: {money(integer(count)||0)}</Text>
          <Text>Diferencia: {money((integer(count)||0)-(summary?.efectivo_esperado||0))}</Text>
          <Button label="Confirmar cierre" disabled={busy} onPress={()=>run(async()=>{const result=await core('/pos/turnos/'+shift.id+'/cerrar'+query,{efectivo_contado:integer(count)});setCount('');setConfirmClose(false);await reloadShift();setMessage('Turno cerrado. Diferencia: '+money(result.diferencia))})}/>
          <Button label="Cancelar cierre" disabled={busy} onPress={()=>setConfirmClose(false)}/></View>}</>}
    </Panel>}
    <Button label={history?'Ocultar historial de turnos':'Ver historial de turnos'} disabled={busy} onPress={()=>{if(history){setHistory(null);return}void run(async()=>setHistory(await core('/pos/turnos'+query+'&sucursal_id='+sucursal)))}}/>
    {history&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Historial de turnos</Text>
      {!history.length&&<Text>Todavía no hay turnos registrados en esta sucursal.</Text>}
      {history.map(item=><View key={item.id} style={{gap:4}}><Text>{item.estado==='abierto'?'Abierto':'Cerrado'} · {item.abierto?new Date(item.abierto).toLocaleString('es-CL'):''}</Text>
        {item.estado==='cerrado'&&<Text>Esperado: {money(item.efectivo_esperado||0)} · Contado: {money(item.efectivo_contado||0)} · Diferencia: {money(item.diferencia||0)}</Text>}</View>)}</Panel>}
  </View>;
}
