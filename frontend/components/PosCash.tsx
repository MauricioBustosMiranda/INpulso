import {useCallback,useEffect,useState} from 'react';
import {View} from 'react-native';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';

type Register={id:string,nombre:string,activa:boolean,asignado_id:string|null};
type Shift={id:string,estado:string,fondo_inicial:number};
type Summary={efectivo_esperado:number,movimientos:{id:string,tipo:string,monto:number,motivo:string}[]};

export default function PosCash({empresa,sucursal,role}:{empresa:string,sucursal:string,role:string}) {
  const [boxes,setBoxes]=useState<Register[]>([]),[selected,setSelected]=useState('');
  const [shift,setShift]=useState<Shift|null>(null),[summary,setSummary]=useState<Summary|null>(null);
  const [name,setName]=useState(''),[assigned,setAssigned]=useState(''),[fund,setFund]=useState('0');
  const [amount,setAmount]=useState(''),[reason,setReason]=useState(''),[count,setCount]=useState('');
  const [showCreate,setShowCreate]=useState(false);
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
  useEffect(()=>{let live=true;setShift(null);setSummary(null);if(!selected)return;
    core('/pos/turnos/actual'+query+'&caja_id='+selected).then(async current=>{
      if(!live)return;setShift(current);
      if(current){const result=await core('/pos/turnos/'+current.id+'/resumen'+query);if(live)setSummary(result)}
    }).catch(e=>{if(live)setMessage(e.message)});return()=>{live=false};
  },[selected,empresa]);
  async function run(action:()=>Promise<void>){setBusy(true);setMessage('');try{await action()}catch(e){setMessage(e instanceof Error?e.message:'No se pudo completar la operación')}finally{setBusy(false)}}
  async function reloadShift(){const current=await core('/pos/turnos/actual'+query+'&caja_id='+selected);setShift(current);setSummary(current?await core('/pos/turnos/'+current.id+'/resumen'+query):null)}
  return <View style={{gap:16}}>
    <View><Text style={{fontSize:28,fontWeight:'700'}}>Caja</Text><Text>Abre y controla un turno de tu sucursal.</Text></View>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {loading?<Text>Cargando cajas…</Text>:!boxes.length?<Panel><Text style={{fontWeight:'700'}}>Aún no hay cajas en esta sucursal</Text><Text>{canManage?'Crea una caja para comenzar a registrar turnos.':'Un propietario o encargado puede crear la primera caja.'}</Text>
      {canManage&&!showCreate&&<Button label="+ Crear mi primera caja" disabled={busy} onPress={()=>setShowCreate(true)}/>}</Panel>:
      <Panel><Text style={{fontSize:18,fontWeight:'700'}}>Selecciona una caja</Text>{boxes.map(box=><Button key={box.id} label={box.nombre+(selected===box.id?' · Seleccionada':'')} disabled={busy} onPress={()=>{setMessage('');setSelected(box.id)}}/>)}</Panel>}
    {canManage&&boxes.length>0&&!showCreate&&<Button label="+ Crear otra caja" disabled={busy} onPress={()=>setShowCreate(true)}/>}
    {canManage&&showCreate&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Nueva caja</Text>
      <Field label="Nombre de la caja" value={name} onChange={setName}/><Field label="Identificador del vendedor asignado (opcional)" value={assigned} onChange={setAssigned}/>
      <Button label="Crear caja" disabled={busy||!name.trim()} onPress={()=>run(async()=>{await core('/pos/cajas'+query,{sucursal_id:sucursal,nombre:name.trim(),asignado_id:assigned.trim()||null});setName('');setAssigned('');setShowCreate(false);await refresh();setMessage('Caja creada')})}/>
      <Button label="Cancelar" disabled={busy} onPress={()=>setShowCreate(false)}/></Panel>}
    {!!selected&&canOperate&&!shift&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Abrir turno</Text><Field label="Fondo inicial en pesos" value={fund} onChange={setFund}/>
      <Button label="Abrir caja" disabled={busy||integer(fund)===null} onPress={()=>run(async()=>{await core('/pos/turnos/abrir'+query,{caja_id:selected,fondo_inicial:integer(fund)});await reloadShift();setMessage('Caja abierta')})}/></Panel>}
    {!!shift&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Turno abierto</Text>
      <Text>Fondo inicial: {money(shift.fondo_inicial)}</Text><Text style={{fontWeight:'700'}}>Efectivo esperado: {summary?money(summary.efectivo_esperado):'Cargando…'}</Text>
      {summary?.movimientos.map(m=><Text key={m.id}>{m.tipo==='ingreso'?'+':'−'} {money(m.monto)} · {m.motivo}</Text>)}
      {canManage&&<><Field label="Monto de movimiento en pesos" value={amount} onChange={setAmount}/><Field label="Motivo del movimiento" value={reason} onChange={setReason}/>
        {(['ingreso','retiro'] as const).map(type=><Button key={type} label={type==='ingreso'?'Registrar ingreso':'Registrar retiro'} disabled={busy||!integer(amount)||!reason.trim()} onPress={()=>run(async()=>{await core('/pos/turnos/'+shift.id+'/movimientos'+query,{tipo:type,monto:integer(amount),motivo:reason.trim()});setAmount('');setReason('');await reloadShift();setMessage('Movimiento registrado')})}/>)}</>}
      {canOperate&&<><Field label="Efectivo contado en pesos" value={count} onChange={setCount}/><Button label="Cerrar y arquear caja" disabled={busy||integer(count)===null} onPress={()=>run(async()=>{const result=await core('/pos/turnos/'+shift.id+'/cerrar'+query,{efectivo_contado:integer(count)});setCount('');await reloadShift();setMessage('Turno cerrado. Diferencia: '+money(result.diferencia))})}/></>}
    </Panel>}
  </View>;
}
