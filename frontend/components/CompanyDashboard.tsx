import {useEffect,useRef,useState} from 'react';
import {Pressable,ScrollView,View,useWindowDimensions} from 'react-native';
import type {ScrollViewInstance} from 'react-native';
import {auth,core} from '../services/core';
import {Panel,Text,ThemeButton,useTheme} from '../theme/appearance';
import {Button,Field,Screen} from './Controls';
import Stock from './Stock';
import MasterCatalog from './MasterCatalog';
import PosCash from './PosCash';
import PosSales, {CartLine} from './PosSales';
import PosHistory from './PosHistory';
import PosPromotions from './PosPromotions';
import {useSafeAreaInsets} from 'react-native-safe-area-context';

type Company={id:string,nombre:string,rol:string};
type Branch={id:string,nombre:string,comuna:string};
const empresa={nombre:'Nombre comercial',razon_social:'Razón social',rut:'RUT',rubro:'Rubro',contacto:'Contacto'};
const sucursal={codigo:'Código',nombre:'Nombre del local',descripcion:'Descripción',direccion:'Dirección',comuna:'Comuna',region:'Región',formato:'Formato del local',horario:'Horario',superficie_m2:'Superficie (m²)',cajas:'Número de cajas',latitud:'Latitud',longitud:'Longitud'};

export default function CompanyDashboard(){
  const [companies,setCompanies]=useState<Company[]>([]),[active,setActive]=useState('');
  const [branches,setBranches]=useState<Branch[]>([]),[profile,setProfile]=useState('');
  const [userId,setUserId]=useState(''),[member,setMember]=useState(''),[role,setRole]=useState('analista');
  const [restrictedBranches,setRestrictedBranches]=useState<string[]>([]);
  const [form,setForm]=useState<'empresa'|'sucursal'|null>(null);
  const [fields,setFields]=useState<Record<string,string>>({});
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const [loaded,setLoaded]=useState(false),[branchLoaded,setBranchLoaded]=useState(false);
  const [branchId,setBranchId]=useState('');
  const [stockProgress,setStockProgress]=useState({products:false,inventory:false});
  const [page,setPage]=useState('Inicio');
  const [cart,setCart]=useState<CartLine[]>([]);
  const mainScroll=useRef<ScrollViewInstance>(null);
  const {colors}=useTheme();
  const wide=useWindowDimensions().width>=760;
  const insets=useSafeAreaInsets();
  useEffect(()=>{let live=true;Promise.all([core('/me'),core('/empresas')]).then(([me,list])=>{
    if(live){setProfile(me.nombre||me.email);setUserId(me.id);setCompanies(list);setActive(list[0]?.id||'');setLoaded(true)}
  }).catch(e=>{if(live)setMessage(e.message)});return ()=>{live=false}},[]);
  useEffect(()=>{let live=true;setBranches([]);setBranchId('');setBranchLoaded(false);
    if(active)core('/sucursales?empresa_id='+active).then(list=>{if(live){setBranches(list);setBranchId(list[0]?.id||'');setBranchLoaded(true)}}).catch(e=>{if(live)setMessage(e.message)});
    return ()=>{live=false};
  },[active]);
  useEffect(()=>{let live=true;setStockProgress({products:false,inventory:false});
    if(active&&branchId)Promise.all([core('/productos?empresa_id='+active+'&sucursal_id='+branchId),core('/inventario/movimientos?empresa_id='+active+'&sucursal_id='+branchId)]).then(([products,movements])=>{
      if(live)setStockProgress({products:products.length>0,inventory:movements.some((m:{cantidad:number})=>m.cantidad>0)});
    }).catch(()=>{});
    return ()=>{live=false};
  },[active,branchId,page]);
  useEffect(()=>{setCart([])},[active,branchId]);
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
        const list=await core('/sucursales?empresa_id='+active);setBranches(list);setBranchId(list[0]?.id||'');
      }
      setForm(null);
    }catch(e){setMessage(e instanceof Error?e.message:'Error al guardar')}finally{setBusy(false)}
  }
  const steps=1+(companies.length?1:0)+(branchLoaded&&branches.length?1:0)+(stockProgress.products?1:0)+(stockProgress.inventory?1:0);
  const config=<Screen><Text style={{fontSize:15,fontWeight:'700',color:'#32876B'}}>INpulso · Tu negocio</Text><Text style={{fontSize:30,fontWeight:'700'}}>Hola, {profile || 'bienvenido'}</Text>
    {loaded&&(!active||branchLoaded)&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>Configura tu negocio</Text>
      <Text>{steps} de 5 pasos completados</Text>
      <View accessibilityRole="progressbar" accessibilityValue={{min:0,max:5,now:steps}} style={{height:9,backgroundColor:'#cbd5d2',borderRadius:6,overflow:'hidden'}}>
        <View style={{width:steps===1?'20%':steps===2?'40%':steps===3?'60%':steps===4?'80%':'100%',height:9,backgroundColor:'#32876B'}}/>
      </View>
      <Text>✓ Tu cuenta</Text><Text>{companies.length?'✓':'○'} Tu empresa</Text><Text>{branches.length?'✓':'○'} Primera sucursal</Text>
      <Text>{stockProgress.products?'✓':'○'} Primer producto · Opcional</Text><Text>{stockProgress.inventory?'✓':'○'} Entrada de inventario · Opcional</Text>
    </Panel>}
    <Text style={{fontSize:23,fontWeight:'700'}}>Mis empresas</Text>
    {Boolean(message)&&<Text accessibilityRole="alert">{message}</Text>}
    <Text selectable>Mi identificador de usuario: {userId}</Text>
    {companies.map(c=><Button key={c.id} disabled={busy} label={c.nombre+(active===c.id?' · Seleccionada':'')} onPress={()=>{setActive(c.id);setMember('');setForm(null);setMessage('')}}/>)}
    <Button disabled={busy} label="Crear empresa" onPress={()=>start('empresa')}/>
    {active&&<Panel><Text style={{fontSize:20}}>Sucursales</Text>{branches.map(b=><Button key={b.id} label={b.nombre+' · '+b.comuna+(branchId===b.id?' · Seleccionada':'')} onPress={()=>setBranchId(b.id)}/>)}
    {!branches.length&&<Text>Esta empresa aún no tiene locales registrados.</Text>}
    {companies.find(c=>c.id===active)?.rol==='propietario'&&<Button disabled={busy} label="Crear sucursal" onPress={()=>start('sucursal')}/>}</Panel>}
    {companies.find(c=>c.id===active)?.rol==='propietario'&&<Panel>
      <Text style={{fontSize:20,fontWeight:'700'}}>Tu equipo</Text><Text>Asocia a una persona que ya tenga una cuenta en INpulso.</Text>
      <Field label="Identificador de usuario" value={member} onChange={setMember}/>
      <Text>Rol seleccionado: {role}</Text>
      {['encargado','analista','vendedor'].map(r=><Button key={r} disabled={busy||role===r} label={r} onPress={()=>setRole(r)}/>)}
      <Button disabled={busy||!member.trim()} label="Asociar a esta empresa" onPress={addMember}/>
      <Text style={{fontWeight:'700'}}>Restringir sucursales de un usuario asociado</Text>
      <Text>Selecciona las sucursales a las que tendrá acceso el usuario indicado arriba.</Text>
      {branches.map(b=><Button key={b.id} label={b.nombre+(restrictedBranches.includes(b.id)?' · Seleccionada':'')}
        onPress={()=>setRestrictedBranches(old=>old.includes(b.id)?old.filter(id=>id!==b.id):[...old,b.id])}/>)}
      <Button label="Guardar acceso a sucursales" disabled={busy||!member.trim()||!restrictedBranches.length} onPress={async()=>{
        setBusy(true);setMessage('');
        try{await core('/empresas/'+active+'/accesos-sucursal',{usuario_id:member.trim(),sucursales:restrictedBranches});setMessage('Acceso a sucursales actualizado');setRestrictedBranches([])}
        catch(e){setMessage(e instanceof Error?e.message:'No se pudo actualizar el acceso')}finally{setBusy(false)}
      }}/>
    </Panel>}
    {form&&<Panel><Text style={{fontSize:22,fontWeight:'700'}}>{form==='empresa'?'Datos de tu empresa':'Datos de la sucursal'}</Text><Text>Completa los datos que tengas disponibles. El nombre es obligatorio.</Text>{Object.entries(form==='empresa'?empresa:sucursal).map(([key,label])=><Field key={key} label={label} value={fields[key]||''} onChange={v=>setFields({...fields,[key]:v})}/>)}
    <Button label="Guardar ficha" disabled={busy} onPress={save}/><Button disabled={busy} label="Cancelar" onPress={()=>setForm(null)}/></Panel>}
    <MasterCatalog/>
    <Button label="Cerrar sesión" onPress={async()=>{const result=await auth?.signOut();if(result?.error)setMessage(result.error.message)}}/>
  </Screen>;
  const items=['Inicio','Productos','Escanear','Inventario','Movimientos','Compras','Proveedores','Caja POS','Vender','Ventas POS','Promociones POS','Configuración'];
  const icons=['⌂','▣','⌗','▤','⇄','▧','♙','▣','▣','▤','%','⚙'];
  const navigation=<ScrollView horizontal={!wide} showsHorizontalScrollIndicator={false} contentContainerStyle={{padding:8,gap:4}}>
    {items.map((item,i)=><Pressable key={item} accessibilityRole="button" accessibilityState={{selected:page===item}} onPress={()=>setPage(item)}
      style={{paddingVertical:12,paddingHorizontal:12,borderRadius:8,backgroundColor:page===item?'#167F70':'transparent',minWidth:wide?160:78}}>
      <Text style={{color:page===item?'#FFFFFF':'#CDE9DF',fontWeight:page===item?'700':'500',textAlign:wide?'left':'center'}}>{icons[i]}  {item}</Text>
    </Pressable>)}
  </ScrollView>;
  return <View style={{flex:1,backgroundColor:colors.bg}}>
    <View style={{minHeight:58+insets.top,paddingTop:insets.top,backgroundColor:'#0C3D38',paddingHorizontal:20,flexDirection:'row',alignItems:'center',justifyContent:'space-between'}}>
      <Text style={{color:'#FFFFFF',fontSize:19,fontWeight:'800'}}>◈  INpulso</Text>
      <View style={{flexDirection:'row',alignItems:'center',gap:12}}><ThemeButton onDark/><Text style={{color:'#CDE9DF'}}>{profile}</Text></View>
    </View>
    <View style={{flex:1,flexDirection:wide?'row':'column'}}>
      {wide&&<View style={{width:240,backgroundColor:'#0C3D38'}}>
        <View style={{padding:16,gap:4}}><Text style={{color:'#FFFFFF',fontWeight:'700'}}>{companies.find(c=>c.id===active)?.nombre||'Tu empresa'}</Text>
        <Text style={{color:'#CDE9DF'}}>{branches.find(b=>b.id===branchId)?.nombre||'Selecciona sucursal'}</Text></View>
        {navigation}
      </View>}
      <View style={{flex:1}}>
        {['Caja POS','Vender','Ventas POS','Promociones POS'].includes(page)&&<View style={{flexDirection:'row',gap:4,paddingHorizontal:wide?28:10,paddingTop:10,backgroundColor:colors.bg}}>
          {[['Vender','Venta'],['Ventas POS','Historial'],['Caja POS','Caja'],['Promociones POS','Promociones']].map(([target,label])=><Pressable key={target} accessibilityRole="button" accessibilityState={{selected:page===target}} onPress={()=>setPage(target)} style={{flex:1,paddingVertical:10,paddingHorizontal:4,alignItems:'center',borderRadius:8,backgroundColor:page===target?'#0F766E':colors.surface}}><Text style={{color:page===target?'#FFFFFF':colors.ink,fontWeight:'600',fontSize:12}}>{label}</Text></Pressable>)}
        </View>}
        {page==='Configuración'?config:<ScrollView ref={mainScroll} keyboardShouldPersistTaps="handled" style={{flex:1}} contentContainerStyle={{padding:wide?28:18,maxWidth:1000,width:'100%',alignSelf:'center',gap:12}}>
          {!active||!branchId?<Panel><Text style={{fontSize:22,fontWeight:'700'}}>Comienza con tu empresa</Text><Text>Selecciona una empresa y una sucursal para administrar su inventario.</Text><Button label="Ir a configuración" onPress={()=>setPage('Configuración')}/></Panel>:
          page==='Caja POS'?<PosCash key={active+branchId} empresa={active} sucursal={branchId} role={companies.find(c=>c.id===active)?.rol||''}/>:page==='Vender'?<PosSales empresa={active} sucursal={branchId} role={companies.find(c=>c.id===active)?.rol||''} cart={cart} setCart={setCart}/>:page==='Ventas POS'?<PosHistory empresa={active} sucursal={branchId} role={companies.find(c=>c.id===active)?.rol||''}/>:page==='Promociones POS'?<PosPromotions empresa={active} sucursal={branchId} role={companies.find(c=>c.id===active)?.rol||''}/>:<Stock key={active+branchId} empresa={active} sucursal={branchId} role={companies.find(c=>c.id===active)?.rol||''} tab={page} setTab={setPage} branches={branches}/>}
        </ScrollView>}
        {!wide&&page==='Vender'&&cart.length>0&&<Pressable accessibilityRole="button" accessibilityLabel="Ir al carrito" onPress={()=>mainScroll.current?.scrollToEnd({animated:true})} style={{backgroundColor:'#0F766E',paddingHorizontal:18,paddingVertical:12}}>
          <Text style={{color:'#FFFFFF',fontWeight:'700'}}>Carrito · {cart.reduce((n,line)=>n+line.cantidad,0)} unidades · Subtotal ${cart.reduce((n,line)=>n+line.cantidad*line.producto.precio,0).toLocaleString('es-CL')}</Text>
        </Pressable>}
      </View>
      {!wide&&<View style={{backgroundColor:'#0C3D38',paddingBottom:insets.bottom}}>{navigation}</View>}
    </View>
  </View>;
}
