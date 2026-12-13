import {useEffect,useState} from 'react';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';

type Master={id:string,codigo:string,nombre:string,marca:string,categoria:string,presentacion:string,origen:string,estado_validacion:string,imagen_url:string|null};
export default function MasterCatalog(){
  const [rows,setRows]=useState<Master[]|null>(null),[message,setMessage]=useState('');
  const [edit,setEdit]=useState(''),[codigo,setCodigo]=useState(''),[nombre,setNombre]=useState(''),[marca,setMarca]=useState('');
  const [categoria,setCategoria]=useState(''),[origen,setOrigen]=useState(''),[validado,setValidado]=useState(false);
  const [presentacion,setPresentacion]=useState(''),[imagen,setImagen]=useState('');
  async function reload(){setRows(await core('/catalogo/administracion'))}
  useEffect(()=>{let active=true;core('/catalogo/administracion').then(value=>{if(active)setRows(value)}).catch(()=>{});return()=>{active=false}},[]);
  if(!rows)return null;
  return <Panel><Text style={{fontSize:22,fontWeight:'700'}}>Administración del catálogo maestro</Text>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {rows.map(row=><Button key={row.id} label={row.nombre+' · '+row.codigo} onPress={()=>{
      setEdit(row.id);setCodigo(row.codigo);setNombre(row.nombre);setMarca(row.marca);setCategoria(row.categoria);
      setPresentacion(row.presentacion);setImagen(row.imagen_url||'');setOrigen(row.origen);setValidado(row.estado_validacion==='validado');
    }}/>)}
    <Text style={{fontWeight:'700'}}>{edit?'Editar producto maestro':'Nuevo producto maestro'}</Text>
    <Field label="Código maestro" value={codigo} onChange={setCodigo}/>
    <Field label="Nombre maestro" value={nombre} onChange={setNombre}/>
    <Field label="Marca" value={marca} onChange={setMarca}/>
    <Field label="Presentación" value={presentacion} onChange={setPresentacion}/>
    <Field label="Categoría maestra" value={categoria} onChange={setCategoria}/>
    <Field label="URL de imagen autorizada" value={imagen} onChange={setImagen}/>
    <Field label="Origen autorizado" value={origen} onChange={setOrigen}/>
    <Button label={validado?'Estado: validado':'Estado: pendiente'} onPress={()=>setValidado(!validado)}/>
    <Button label="Guardar producto maestro" onPress={async()=>{try{
      await core('/catalogo/administracion'+(edit?'/'+edit:''),{codigo,nombre,marca,presentacion,categoria,imagen_url:imagen||null,origen,estado_validacion:validado?'validado':'pendiente'},edit?'PATCH':undefined);
      setEdit('');setCodigo('');setNombre('');setMarca('');setCategoria('');setPresentacion('');setImagen('');setOrigen('');setValidado(false);
      await reload();setMessage('Producto guardado');
    }catch(e){setMessage(e instanceof Error?e.message:'No se pudo guardar')}}}/>
    {edit&&<Button label="Cancelar edición" onPress={()=>{setEdit('');setCodigo('');setNombre('');setMarca('');setCategoria('');setPresentacion('');setImagen('');setOrigen('');setValidado(false)}}/>}
  </Panel>;
}
