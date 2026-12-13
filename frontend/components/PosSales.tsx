import {useEffect,useRef,useState} from 'react';
import {Pressable,View,useWindowDimensions} from 'react-native';
import {CameraView,useCameraPermissions} from 'expo-camera';
import {core} from '../services/core';
import {Panel,Text,useTheme} from '../theme/appearance';
import {Button,Field} from './Controls';

type Product={id:string,nombre:string,codigo:string,ean:string,categoria:string,precio:number,stock:number,activo:boolean};
export type CartLine={producto:Product,cantidad:number};

export default function PosSales({empresa,sucursal,role,cart,setCart}:{empresa:string,sucursal:string,role:string,cart:CartLine[],setCart:React.Dispatch<React.SetStateAction<CartLine[]>>}){
  const [products,setProducts]=useState<Product[]>([]),[query,setQuery]=useState(''),[category,setCategory]=useState('');
  const [camera,setCamera]=useState(false),[message,setMessage]=useState(''),[loading,setLoading]=useState(true);
  const [permission,requestPermission]=useCameraPermissions();
  const lock=useRef(false),wide=useWindowDimensions().width>=900;
  const {colors}=useTheme();
  const canSell=['propietario','encargado','vendedor'].includes(role);
  useEffect(()=>{let live=true;setLoading(true);setMessage('');
    core('/productos?empresa_id='+empresa+'&sucursal_id='+sucursal).then(rows=>{if(live)setProducts(rows.filter((p:Product)=>p.activo))})
      .catch(e=>{if(live)setMessage(e.message)}).finally(()=>{if(live)setLoading(false)});
    return()=>{live=false};
  },[empresa,sucursal]);
  const money=(value:number)=>'$'+value.toLocaleString('es-CL');
  const categories=Array.from(new Set(products.map(p=>p.categoria).filter(Boolean))).sort();
  const filtered=products.filter(p=>(!category||p.categoria===category)&&[p.nombre,p.codigo,p.ean].some(s=>(s||'').toLowerCase().includes(query.trim().toLowerCase())));
  const units=cart.reduce((sum,line)=>sum+line.cantidad,0),total=cart.reduce((sum,line)=>sum+line.cantidad*line.producto.precio,0);
  function add(product:Product){
    if(!canSell)return;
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
  return <View style={{gap:14}}>
    <View><Text style={{fontSize:27,fontWeight:'700'}}>Nueva venta</Text><Text>Selecciona o escanea productos de tu sucursal.</Text></View>
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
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
          <Button label={'− '+line.producto.nombre} onPress={()=>setCart(current=>current.flatMap(x=>x.producto.id!==line.producto.id?[x]:x.cantidad>1?[{...x,cantidad:x.cantidad-1}]:[]))}/><Text>{line.cantidad}</Text>
          <Button label={'+ '+line.producto.nombre} onPress={()=>add(line.producto)}/></View>
          <Button label={'Quitar '+line.producto.nombre} onPress={()=>setCart(current=>current.filter(x=>x.producto.id!==line.producto.id))}/></View>)}
        <Text style={{fontSize:22,fontWeight:'700'}}>Total {money(total)}</Text>
        {!!cart.length&&<Button label="Cancelar carrito" onPress={()=>setCart([])}/>}
        <Text>El cobro y la confirmación de ventas aún están en desarrollo.</Text>
      </Panel></View>
    </View>
  </View>;
}
