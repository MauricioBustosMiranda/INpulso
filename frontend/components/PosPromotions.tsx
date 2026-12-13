import {useEffect,useState} from 'react';
import {View} from 'react-native';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';

type Product={id:string,nombre:string};
type Promo={id:string,producto_id:string,nombre:string,tipo:'2x1'|'3x2'|'precio',precio:string|null,inicio:string|null,fin:string|null,activa:boolean};
export default function PosPromotions({empresa,sucursal,role}:{empresa:string,sucursal:string,role:string}){
  const [products,setProducts]=useState<Product[]>([]),[rows,setRows]=useState<Promo[]>([]),[editing,setEditing]=useState('');
  const [product,setProduct]=useState(''),[name,setName]=useState(''),[type,setType]=useState<'2x1'|'3x2'|'precio'>('2x1');
  const [price,setPrice]=useState(''),[start,setStart]=useState(''),[end,setEnd]=useState(''),[active,setActive]=useState(true);
  const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
  const canEdit=['propietario','encargado'].includes(role),q='?empresa_id='+empresa;
  async function refresh(){const [p,r]=await Promise.all([core('/productos'+q+'&sucursal_id='+sucursal),core('/pos/promociones'+q)]);setProducts(p);setRows(r)}
  useEffect(()=>{let live=true;setBusy(true);refresh().catch(e=>{if(live)setMessage(e.message)}).finally(()=>{if(live)setBusy(false)});return()=>{live=false}},[empresa,sucursal]);
  function clear(){setEditing('');setProduct('');setName('');setType('2x1');setPrice('');setStart('');setEnd('');setActive(true)}
  async function save(){setBusy(true);setMessage('');try{
    await core('/pos/promociones'+(editing?'/'+editing:'')+q,{producto_id:product,nombre:name.trim(),tipo:type,
      precio:type==='precio'?price:null,inicio:start.trim()||null,fin:end.trim()||null,activa:active},editing?'PATCH':undefined);
    clear();await refresh();setMessage('Promoción guardada');
  }catch(e){setMessage(e instanceof Error?e.message:'No se pudo guardar la promoción')}finally{setBusy(false)}}
  return <View style={{gap:14}}><Text style={{fontSize:27,fontWeight:'700'}}>Promociones</Text>
    <Text>Una promoción configurada se aplica a un producto y respeta su vigencia.</Text>{!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {busy&&<Text>Cargando…</Text>}{!busy&&!rows.length&&<Panel><Text>No hay promociones configuradas.</Text></Panel>}
    {rows.map(p=><Panel key={p.id}><Text style={{fontWeight:'700'}}>{p.nombre} · {p.tipo} · {p.activa?'Activa':'Inactiva'}</Text><Text>{products.find(x=>x.id===p.producto_id)?.nombre||'Producto'}</Text>
      {canEdit&&<Button label={'Editar '+p.nombre} disabled={busy} onPress={()=>{setEditing(p.id);setProduct(p.producto_id);setName(p.nombre);setType(p.tipo);setPrice(p.precio||'');setStart(p.inicio||'');setEnd(p.fin||'');setActive(p.activa)}}/>}</Panel>)}
    {canEdit&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>{editing?'Editar promoción':'Nueva promoción'}</Text>
      <Field label="Nombre de promoción" value={name} onChange={setName}/><Text>Producto</Text>
      {products.map(p=><Button key={p.id} label={p.nombre+(product===p.id?' · Seleccionado':'')} disabled={busy} onPress={()=>setProduct(p.id)}/>)}
      <Text>Tipo de promoción</Text><View style={{flexDirection:'row',gap:5,flexWrap:'wrap'}}>{(['2x1','3x2','precio'] as const).map(value=><Button key={value} label={value+(type===value?' · Seleccionado':'')} disabled={busy} onPress={()=>setType(value)}/>)}</View>
      {type==='precio'&&<Field label="Precio promocional en pesos" value={price} onChange={setPrice}/>}
      <Text>Vigencia opcional en formato ISO con zona horaria, por ejemplo 2026-12-31T23:59:00-03:00.</Text>
      <Field label="Inicio de vigencia" value={start} onChange={setStart}/><Field label="Fin de vigencia" value={end} onChange={setEnd}/>
      <Button label={active?'Estado: activa':'Estado: inactiva'} disabled={busy} onPress={()=>setActive(!active)}/>
      <Button label="Guardar promoción" disabled={busy||!product||!name.trim()||(type==='precio'&&!price.trim())} onPress={()=>void save()}/>
      {editing&&<Button label="Cancelar edición de promoción" disabled={busy} onPress={clear}/>}
    </Panel>}
  </View>;
}
