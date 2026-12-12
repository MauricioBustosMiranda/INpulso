import {useEffect,useState} from 'react';
import {auth,core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field,Screen} from './Controls';

type Company={id:string,nombre:string,rol:string};
type Branch={id:string,nombre:string,comuna:string};
const empresa={nombre:'Nombre comercial',razon_social:'Razón social',rut:'RUT',rubro:'Rubro',contacto:'Contacto'};
const sucursal={codigo:'Código',nombre:'Nombre del local',descripcion:'Descripción',direccion:'Dirección',comuna:'Comuna',region:'Región',formato:'Formato del local',horario:'Horario',superficie_m2:'Superficie (m²)',cajas:'Número de cajas',latitud:'Latitud',longitud:'Longitud'};

export default function CompanyDashboard(){
  const [companies,setCompanies]=useState<Company[]>([]),[active,setActive]=useState('');
  const [branches,setBranches]=useState<Branch[]>([]),[profile,setProfile]=useState('');
  const [userId,setUserId]=useState(''),[member,setMember]=useState(''),[role,setRole]=useState('analista');
  const [form,setForm]=useState<'empresa'|'sucursal'|null>(null);
  const [fields,setFields]=useState<Record<string,string>>({});
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  useEffect(()=>{let live=true;Promise.all([core('/me'),core('/empresas')]).then(([me,list])=>{
    if(live){setProfile(me.nombre||me.email);setUserId(me.id);setCompanies(list);setActive(list[0]?.id||'')}
  }).catch(e=>{if(live)setMessage(e.message)});return ()=>{live=false}},[]);
  useEffect(()=>{let live=true;setBranches([]);
    if(active)core('/sucursales?empresa_id='+active).then(list=>{if(live)setBranches(list)}).catch(e=>{if(live)setMessage(e.message)});
    return ()=>{live=false};
  },[active]);
  function start(value:'empresa'|'sucursal'){setFields({});setMessage('');setForm(value)}
  async function addMember(){
    setBusy(true);setMessage('');
    try{
      await core('/empresas/'+active+'/usuarios',{usuario_id:member.trim(),rol:role});
      setMember('');setMessage('Usuario asociado a la empresa');
    }catch(e){setMessage(e instanceof Error?e.message:'Error al asociar usuario')}finally{setBusy(false)}
  }
  async function save(){
    setBusy(true);setMessage('');
    try {
      if(form==='empresa'){
        const created=await core('/empresas',fields);
        setCompanies(await core('/empresas'));setActive(created.id);
      }else{
        const data:Record<string,unknown>={...fields};
        for(const key of ['superficie_m2','cajas','latitud','longitud'])data[key]=fields[key]?.trim()?Number(fields[key].replace(',','.')):null;
        await core('/sucursales?empresa_id='+active,data);
        setBranches(await core('/sucursales?empresa_id='+active));
      }
      setForm(null);
    }catch(e){setMessage(e instanceof Error?e.message:'Error al guardar')}finally{setBusy(false)}
  }
  return <Screen><Text style={{fontSize:26,fontWeight:'700'}}>Mis empresas</Text><Text>{profile}</Text>
    {Boolean(message)&&<Text accessibilityRole="alert">{message}</Text>}
    <Text selectable>Mi identificador de usuario: {userId}</Text>
    {companies.map(c=><Button key={c.id} disabled={busy} label={c.nombre+(active===c.id?' · Seleccionada':'')} onPress={()=>{setActive(c.id);setMember('');setForm(null);setMessage('')}}/>)}
    <Button disabled={busy} label="Crear empresa" onPress={()=>start('empresa')}/>
    {active&&<Panel><Text style={{fontSize:20}}>Sucursales</Text>{branches.map(b=><Text key={b.id}>{b.nombre} · {b.comuna}</Text>)}
    {!branches.length&&<Text>Esta empresa aún no tiene locales registrados.</Text>}
    {companies.find(c=>c.id===active)?.rol==='propietario'&&<Button disabled={busy} label="Crear sucursal" onPress={()=>start('sucursal')}/>}</Panel>}
    {companies.find(c=>c.id===active)?.rol==='propietario'&&<Panel>
      <Text style={{fontSize:20}}>Asociar usuario</Text>
      <Field label="Identificador de usuario" value={member} onChange={setMember}/>
      <Text>Rol seleccionado: {role}</Text>
      {['encargado','analista','vendedor'].map(r=><Button key={r} disabled={busy||role===r} label={r} onPress={()=>setRole(r)}/>)}
      <Button disabled={busy||!member.trim()} label="Asociar a esta empresa" onPress={addMember}/>
    </Panel>}
    {form&&<Panel>{Object.entries(form==='empresa'?empresa:sucursal).map(([key,label])=><Field key={key} label={label} value={fields[key]||''} onChange={v=>setFields({...fields,[key]:v})}/>)}
    <Button label="Guardar ficha" disabled={busy} onPress={save}/><Button disabled={busy} label="Cancelar" onPress={()=>setForm(null)}/></Panel>}
    <Panel><Text style={{fontWeight:'700'}}>Resumen comercial · Ejemplo ilustrativo</Text><Text>Ventas $30.000 · 10 tickets · Ticket promedio $3.000</Text></Panel>
    <Button label="Cerrar sesión" onPress={async()=>{const result=await auth?.signOut();if(result?.error)setMessage(result.error.message)}}/>
  </Screen>;
}
