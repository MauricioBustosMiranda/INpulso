import {useEffect,useRef,useState} from 'react';
import {Image,Platform,View} from 'react-native';
import {CameraView, useCameraPermissions} from 'expo-camera';
import * as DocumentPicker from 'expo-document-picker';
import {File} from 'expo-file-system';
import {readPending,sendPending} from '../services/stockOperations';
import {core} from '../services/core';
import {Panel,Text} from '../theme/appearance';
import {Button,Field} from './Controls';

type Product={id:string,nombre:string,codigo:string,categoria:string,costo:number,precio:number,stock:number,minimo:number,activo:boolean,marca:string,ean:string,imagen_url:string|null};
type Movement={id:string,nombre:string,cantidad:number,motivo:string};
type Supplier={id:string,nombre:string,rut:string,contacto:string};
type Purchase={id:string,estado:string,proveedor_id:string};
type Category={id:string,nombre:string,parent_id:string|null};

export default function Stock({empresa,sucursal,role,tab,setTab,branches}:{empresa:string,sucursal:string,role:string,tab:string,setTab:(tab:string)=>void,branches:{id:string,nombre:string}[]}){
  const [products,setProducts]=useState<Product[]>([]),[moves,setMoves]=useState<Movement[]>([]);
  const [suppliers,setSuppliers]=useState<Supplier[]>([]),[purchases,setPurchases]=useState<Purchase[]>([]);
  const [categories,setCategories]=useState<Category[]>([]),[newCategory,setNewCategory]=useState(''),[parentCategory,setParentCategory]=useState('');
  const [supplierName,setSupplierName]=useState(''),[supplierId,setSupplierId]=useState('');
  const [supplierRut,setSupplierRut]=useState(''),[supplierContact,setSupplierContact]=useState(''),[supplierEdit,setSupplierEdit]=useState('');
  const [purchaseQty,setPurchaseQty]=useState('1'),[purchaseCost,setPurchaseCost]=useState('');
  const [purchaseLines,setPurchaseLines]=useState<{producto_id:string,cantidad:number,costo:number}[]>([]);
  const [preview,setPreview]=useState<{filas:{fila:number,codigo:string,nombre:string,error:string}[],contenido_validado:string}|null>(null);
  const [message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const [adding,setAdding]=useState(false),[camera,setCamera]=useState(false);
  const [permission,requestPermission]=useCameraPermissions();
  const [code,setCode]=useState(''),[name,setName]=useState(''),[category,setCategory]=useState('');
  const [cost,setCost]=useState(''),[price,setPrice]=useState(''),[search,setSearch]=useState('');
  const [quantity,setQuantity]=useState('1'),[reason,setReason]=useState('Recepción de mercadería');
  const [minimum,setMinimum]=useState('0'),[counted,setCounted]=useState('');
  const [hasPending,setHasPending]=useState(false);
  const actionLock=useRef(false);
  const [selected,setSelected]=useState('');
  const [editing,setEditing]=useState('');
  const [destination,setDestination]=useState('');
  const [history,setHistory]=useState<{precios:{id:string,precio:number,fecha:string}[],costos:{id:string,costo:number,fecha:string}[]}|null>(null);
  const [lookupMessage,setLookupMessage]=useState('');
  const [lookupDetails,setLookupDetails]=useState<{marca?:string,ean?:string,imagen_url?:string}|null>(null);
  const scanLock=useRef(false);
  const query='?empresa_id='+empresa+'&sucursal_id='+sucursal;
  const canWrite=role==='propietario'||role==='encargado';
  function resetProductForm(){setEditing('');setCode('');setName('');setCategory('');setCost('');setPrice('');setLookupDetails(null);setLookupMessage('')}
  async function refresh(){
    const [p,m,s,c,k]=await Promise.all([core('/productos'+query),core('/inventario/movimientos'+query),core('/proveedores?empresa_id='+empresa),core('/compras?empresa_id='+empresa),core('/categorias?empresa_id='+empresa)]);
    setProducts(p);setMoves(m);setSuppliers(s);setPurchases(c);setCategories(k);
  }
  useEffect(()=>{let active=true;setProducts([]);setMoves([]);
    readPending(empresa).then(pending=>{if(active)setHasPending(!!pending)}).catch(()=>{});
    Promise.all([core('/productos'+query),core('/inventario/movimientos'+query),core('/proveedores?empresa_id='+empresa),core('/compras?empresa_id='+empresa),core('/categorias?empresa_id='+empresa)]).then(([p,m,s,c,k])=>{
      if(active){setProducts(p);setMoves(m);setSuppliers(s);setPurchases(c);setCategories(k)}
    }).catch(e=>{if(active)setMessage(e.message)});
    return ()=>{active=false};
  },[empresa,sucursal]);
  async function run(action:()=>Promise<void>){
    if(actionLock.current)return;
    actionLock.current=true;
    setBusy(true);setMessage('');
    try{await action();await refresh()}catch(e){setMessage(e instanceof Error?e.message:'Error de conexión')}finally{
      try{setHasPending(!!await readPending(empresa))}catch{}
      setBusy(false);actionLock.current=false;
    }
  }
  async function lookup(value:string){
    if(scanLock.current)return;
    scanLock.current=true;
    setCamera(false);setBusy(true);setLookupMessage('');setLookupDetails(null);
    try{
      const result=await core('/catalogo/buscar?empresa_id='+empresa+'&codigo='+encodeURIComponent(value.trim()));
      if(result.origen==='empresa'){
        setSearch(value.trim());setTab('Productos');
      }else{
        setCode(value.trim());setName(result.producto?.nombre||'');setCategory(result.producto?.categoria||'');setLookupDetails(result.producto);
        setLookupMessage(result.origen==='go_upc'?'Datos encontrados. Confirma la información y completa costo y precio.':'Producto no encontrado. Puedes registrar sus datos.');
        setAdding(true);setTab('Productos');
      }
    }catch(e){
      setCode(value.trim());setName('');setCategory('');setAdding(true);setTab('Productos');
      setLookupMessage((e instanceof Error?e.message:'Error de búsqueda')+'. Puedes ingresar el producto manualmente.');
    }
    finally{setBusy(false);scanLock.current=false}
  }
  return <View style={{gap:14}}>
    {busy&&<Text accessibilityRole="status">Procesando...</Text>}
    {!!message&&<Text accessibilityRole="alert">{message}</Text>}
    {hasPending&&<Panel><Text>Hay una operación de inventario pendiente de confirmar.</Text>
      <Button label="Reintentar operación pendiente" disabled={busy} onPress={()=>run(async()=>{await sendPending(empresa);setMessage('Operación confirmada')})}/>
    </Panel>}
    {!!lookupMessage&&<Text accessibilityRole="alert">{lookupMessage}</Text>}
    {tab==='Inicio'&&<><Text style={{fontSize:25,fontWeight:'700'}}>Resumen de inventario</Text>
      <Text>Así se encuentra el inventario de tu sucursal.</Text>
      <View style={{flexDirection:'row',flexWrap:'wrap',gap:10}}>
        {[
          ['Productos activos',String(products.filter(p=>p.activo).length)],
          ['Unidades disponibles',String(products.reduce((n,p)=>n+p.stock,0))],
          ...(role==='vendedor'?[]:[['Valor del inventario','$'+products.reduce((n,p)=>n+p.stock*p.costo,0).toLocaleString('es-CL')]]),
          ['Bajo stock mínimo',String(products.filter(p=>p.activo&&p.minimo>0&&p.stock<p.minimo).length)]
        ].map(([label,value])=><View key={label} style={{minWidth:150,flexGrow:1,flexBasis:'45%'}}><Panel><Text>{label}</Text><Text style={{fontSize:24,fontWeight:'700'}}>{value}</Text></Panel></View>)}
      </View>
      <Text style={{fontSize:19,fontWeight:'700'}}>¿Qué quieres hacer hoy?</Text>
      <View style={{flexDirection:'row',flexWrap:'wrap',gap:8}}>
        <Button label="Escanear producto" onPress={()=>setTab('Escanear')}/>
        {canWrite&&<Button label="Agregar producto" onPress={()=>{setAdding(true);setTab('Productos')}}/>}
        <Button label="Revisar inventario" onPress={()=>setTab('Inventario')}/>
      </View>
      <Text style={{fontSize:19,fontWeight:'700'}}>Productos agotados</Text>
      {products.filter(p=>p.stock===0).map(p=><Panel key={p.id}><Text>{p.nombre} · 0 unidades</Text></Panel>)}
      {!products.some(p=>p.stock===0)&&<Text>No hay productos agotados.</Text>}
    </>}
    {(tab==='Productos'||tab==='Inventario')&&<>
      <Text style={{fontSize:21,fontWeight:'700'}}>{tab==='Productos'?'Mis productos':'Control de inventario'}</Text>
      {tab==='Productos'&&canWrite&&<Button label={adding?'Cerrar formulario':'+ Nuevo producto'} onPress={()=>{resetProductForm();setAdding(!adding)}}/>}
      {tab==='Productos'&&canWrite&&<Button label="Importar productos CSV o Excel" disabled={busy} onPress={()=>run(async()=>{
        const result=await DocumentPicker.getDocumentAsync({type:['text/csv','text/plain','application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'],copyToCacheDirectory:true});
        if(result.canceled)return;
        const asset=result.assets[0];
        if(asset.size&&asset.size>1000000)throw Error('El archivo supera 1 MB');
        const excel=asset.name.toLowerCase().endsWith('.xlsx');
        let content:string;
        if(Platform.OS==='web'&&asset.file){
          if(excel){
            const bytes=new Uint8Array(await asset.file.arrayBuffer());
            let binary='';
            for(const byte of bytes)binary+=String.fromCharCode(byte);
            content=btoa(binary);
          }else content=await asset.file.text();
        }else content=excel?await new File(asset.uri).base64():await new File(asset.uri).text();
        const resultPreview=await core('/importaciones/productos/vista-previa?empresa_id='+empresa,{formato:excel?'xlsx':'csv',contenido:content});
        setPreview(resultPreview);
      })}/>}
      {preview&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>Vista previa de importación</Text>
        {preview.filas.map(row=><Text key={row.fila}>Fila {row.fila} · {row.codigo} · {row.nombre} · {row.error||'Lista para importar'}</Text>)}
        <Button label="Confirmar filas válidas" disabled={busy||!preview.filas.some(row=>!row.error)} onPress={()=>run(async()=>{
          const result=await core('/importaciones/productos?empresa_id='+empresa,{contenido:preview.contenido_validado});
          setMessage('Productos importados: '+result.importados);setPreview(null);
        })}/>
        <Button label="Cancelar importación" onPress={()=>setPreview(null)}/>
      </Panel>}
      <Field label="Buscar nombre o código" value={search} onChange={setSearch}/>
      {products.filter(p=>(p.nombre+' '+p.codigo).toLowerCase().includes(search.toLowerCase())).map(p=><Panel key={p.id}>
        {!!p.imagen_url&&<Image source={{uri:p.imagen_url}} accessibilityLabel="Imagen del producto" style={{width:70,height:70,resizeMode:'contain'}}/>}
        <Text style={{fontWeight:'700',fontSize:18}}>{p.nombre}</Text>
        <Text>{p.categoria || 'Sin categoría'} · {p.codigo}</Text>
        <Text>Precio ${p.precio.toLocaleString('es-CL')} · Stock {p.stock}</Text>
        {role!=='vendedor'&&<Text>Costo ${p.costo.toLocaleString('es-CL')} · Margen {((p.precio-p.costo)*100/p.precio).toFixed(1)}%</Text>}
        {canWrite&&<Button label="Editar producto" onPress={()=>{setEditing(p.id);setCode(p.codigo);setName(p.nombre);setCategory(p.categoria);setCost(String(p.costo));setPrice(String(p.precio));setAdding(true);setTab('Productos')}}/>}
        {role!=='vendedor'&&<Button label="Ver historial de costos y precios" onPress={()=>run(async()=>{setHistory(await core('/productos/'+p.id+'/historial?empresa_id='+empresa));setSelected(p.id)})}/>}
        {selected===p.id&&history&&<View><Text style={{fontWeight:'700'}}>Historial de {p.nombre}</Text>
          {history.precios.map(h=><Text key={h.id}>Precio ${h.precio.toLocaleString('es-CL')} · {new Date(h.fecha).toLocaleDateString('es-CL')}</Text>)}
          {history.costos.map(h=><Text key={h.id}>Costo ${h.costo.toLocaleString('es-CL')} · {new Date(h.fecha).toLocaleDateString('es-CL')}</Text>)}
        </View>}
        {canWrite&&<Button label="Registrar movimiento" onPress={()=>{setSelected(p.id);setTab('Movimientos')}}/>}
      </Panel>)}
      {!products.length&&<Text>Aún no hay productos. Agrega el primero para comenzar.</Text>}
      {tab==='Productos'&&canWrite&&adding&&<Panel><Text style={{fontSize:20,fontWeight:'700'}}>{editing?'Editar producto':'Agregar producto'}</Text>
        {lookupDetails?.imagen_url&&<Image source={{uri:lookupDetails.imagen_url}} accessibilityLabel="Imagen del producto" style={{width:100,height:100,resizeMode:'contain'}}/>}
        {!!lookupDetails?.marca&&<Text>Marca: {lookupDetails.marca}</Text>}
        {!!lookupDetails?.ean&&<Text>EAN: {lookupDetails.ean}</Text>}
        <Field label="Código de barras o interno" value={code} onChange={setCode}/>
        <Field label="Nombre" value={name} onChange={setName}/>
        <Field label="Categoría" value={category} onChange={setCategory}/>
        {categories.map(c=><Button key={c.id} label={'Usar '+c.nombre} onPress={()=>setCategory(c.nombre)}/>)}
        <Field label="Costo unitario CLP" value={cost} onChange={setCost}/>
        <Field label="Precio de venta CLP" value={price} onChange={setPrice}/>
        <Button label="Guardar producto" disabled={busy} onPress={()=>run(async()=>{
          if(!code.trim()||!name.trim()||!/^\d+$/.test(cost)||!/^\d+$/.test(price))throw Error('Completa código, nombre y montos enteros');
          const original=products.find(p=>p.id===editing);
          await core('/productos'+(editing?'/'+editing:'')+'?empresa_id='+empresa,{codigo:code.trim(),nombre:name.trim(),categoria:category.trim(),costo:Number(cost),precio:Number(price),marca:lookupDetails?.marca||original?.marca||'',ean:lookupDetails?.ean||original?.ean||'',imagen_url:lookupDetails?.imagen_url||original?.imagen_url||null},editing?'PATCH':undefined);
          setCode('');setName('');setCategory('');setCost('');setPrice('');setEditing('');setLookupDetails(null);setAdding(false);setMessage('Producto guardado');
        })}/>
      </Panel>}
      {tab==='Productos'&&canWrite&&<Panel><Text style={{fontSize:18,fontWeight:'700'}}>Categorías y subcategorías</Text>
        <Field label="Nombre de categoría" value={newCategory} onChange={setNewCategory}/>
        <Text>Para crear una subcategoría, selecciona su categoría superior.</Text>
        {categories.filter(c=>!c.parent_id).map(c=><Button key={c.id} label={c.nombre+(parentCategory===c.id?' · Seleccionada':'')} onPress={()=>setParentCategory(parentCategory===c.id?'':c.id)}/>)}
        <Button label="Guardar categoría" disabled={busy||!newCategory.trim()} onPress={()=>run(async()=>{
          await core('/categorias?empresa_id='+empresa,{nombre:newCategory.trim(),parent_id:parentCategory||null});setNewCategory('');setParentCategory('');setMessage('Categoría guardada');
        })}/>
      </Panel>}
    </>}
    {tab==='Movimientos'&&<><Text style={{fontSize:21,fontWeight:'700'}}>Movimientos de inventario</Text>
      {canWrite&&<Panel><Text>Selecciona un producto desde Inventario</Text>
        <Text>{products.find(p=>p.id===selected)?.nombre||'Ningún producto seleccionado'}</Text>
        <Field label="Cantidad con signo" value={quantity} onChange={setQuantity}/>
        <Field label="Motivo" value={reason} onChange={setReason}/>
        <Button label="Guardar movimiento" disabled={busy||!selected||hasPending} onPress={()=>run(async()=>{
          if(!/^-?\d+$/.test(quantity)||Number(quantity)===0||!reason.trim())throw Error('Ingresa una cantidad entera distinta de cero y un motivo');
          await sendPending(empresa,'/inventario/movimientos?empresa_id='+empresa,{producto_id:selected,sucursal_id:sucursal,cantidad:Number(quantity),motivo:reason.trim()});
          setMessage('Movimiento registrado');
        })}/>
        <Field label="Stock mínimo" value={minimum} onChange={setMinimum}/>
        <Button label="Guardar mínimo" disabled={busy||!selected} onPress={()=>run(async()=>{
          if(!/^\d+$/.test(minimum))throw Error('Ingresa un mínimo entero desde cero');
          await core('/inventario/minimo?empresa_id='+empresa,{producto_id:selected,sucursal_id:sucursal,minimo:Number(minimum)});setMessage('Stock mínimo actualizado');
        })}/>
        <Field label="Unidades contadas" value={counted} onChange={setCounted}/>
        <Button label="Registrar conteo físico" disabled={busy||!selected||hasPending} onPress={()=>run(async()=>{
          if(!/^\d+$/.test(counted)||!reason.trim())throw Error('Ingresa las unidades contadas y el motivo');
          const result=await sendPending(empresa,'/inventario/conteos?empresa_id='+empresa,{producto_id:selected,sucursal_id:sucursal,cantidad:Number(counted),motivo:reason.trim()});
          setMessage('Conteo registrado. Ajuste: '+result.ajuste);
        })}/>
        {branches.length>1&&<><Text style={{fontWeight:'700'}}>Transferir a otra sucursal</Text>
          {branches.filter(b=>b.id!==sucursal).map(b=><Button key={b.id} label={b.nombre+(destination===b.id?' · Seleccionada':'')} onPress={()=>setDestination(b.id)}/>)}
          <Button label="Transferir unidades" disabled={busy||!selected||!destination||hasPending} onPress={()=>run(async()=>{
            if(!/^\d+$/.test(quantity)||Number(quantity)<1)throw Error('Ingresa una cantidad positiva');
            await sendPending(empresa,'/inventario/transferencias?empresa_id='+empresa,{producto_id:selected,origen_id:sucursal,destino_id:destination,cantidad:Number(quantity)});setMessage('Transferencia realizada');
          })}/>
        </>}
      </Panel>}
      {moves.map(m=><Panel key={m.id}><Text style={{fontWeight:'700'}}>{m.nombre}</Text><Text>{m.cantidad>0?'+':''}{m.cantidad} · {m.motivo}</Text></Panel>)}
      {!moves.length&&<Text>Aún no hay movimientos registrados.</Text>}
    </>}
    {tab==='Escanear'&&<><Text style={{fontSize:23,fontWeight:'700'}}>Escanear producto</Text>
      <Text>Ubica el código de barras dentro de la cámara o ingrésalo manualmente.</Text>
      {camera?<View style={{height:260,overflow:'hidden',borderRadius:12}}><CameraView style={{flex:1}} barcodeScannerSettings={{barcodeTypes:['ean13','ean8','upc_a','upc_e']}} onBarcodeScanned={({data})=>{if(!busy)void lookup(data)}}/></View>:
        <Button label="Abrir cámara" onPress={async()=>{try{const result=permission?.granted?permission:await requestPermission();if(result.granted)setCamera(true);else setMessage('Activa el permiso de cámara para escanear.')}catch{setMessage('La cámara requiere una conexión segura o un dispositivo compatible.')}}}/>}
      {camera&&<Button label="Cerrar cámara" onPress={()=>setCamera(false)}/>}
      <Field label="Ingresar código manualmente" value={search} onChange={setSearch}/>
      <Button label="Buscar producto" disabled={busy||!search.trim()} onPress={()=>void lookup(search)}/>
    </>}
    {tab==='Proveedores'&&<><Text style={{fontSize:23,fontWeight:'700'}}>Mis proveedores</Text>
      {suppliers.map(s=><Panel key={s.id}><Text>{s.nombre}</Text><Text>{s.rut} {s.contacto}</Text>
        {canWrite&&<Button label="Editar proveedor" onPress={()=>{setSupplierEdit(s.id);setSupplierName(s.nombre);setSupplierRut(s.rut);setSupplierContact(s.contacto)}}/>}</Panel>)}
      {!suppliers.length&&<Text>Aún no hay proveedores registrados.</Text>}
      {canWrite&&<Panel><Field label="Nombre del proveedor" value={supplierName} onChange={setSupplierName}/>
        <Field label="RUT del proveedor" value={supplierRut} onChange={setSupplierRut}/>
        <Field label="Contacto del proveedor" value={supplierContact} onChange={setSupplierContact}/>
        <Button label="Guardar proveedor" disabled={busy||!supplierName.trim()} onPress={()=>run(async()=>{
          await core('/proveedores'+(supplierEdit?'/'+supplierEdit:'')+'?empresa_id='+empresa,{nombre:supplierName.trim(),rut:supplierRut.trim(),contacto:supplierContact.trim()},supplierEdit?'PATCH':undefined);
          setSupplierName('');setSupplierRut('');setSupplierContact('');setSupplierEdit('');setMessage('Proveedor guardado');
        })}/>{!!supplierEdit&&<Button label="Cancelar edición de proveedor" disabled={busy} onPress={()=>{setSupplierEdit('');setSupplierName('');setSupplierRut('');setSupplierContact('')}}/>}</Panel>}
    </>}
    {tab==='Compras'&&<><Text style={{fontSize:23,fontWeight:'700'}}>Compras y recepción</Text>
      {canWrite&&<Panel><Text style={{fontWeight:'700'}}>Registrar compra</Text><Text>Proveedor</Text>
        {suppliers.map(s=><Button key={s.id} label={s.nombre+(supplierId===s.id?' · Seleccionado':'')} onPress={()=>setSupplierId(s.id)}/>)}
        <Text>Producto</Text>{products.map(p=><Button key={p.id} label={p.nombre+(selected===p.id?' · Seleccionado':'')} onPress={()=>setSelected(p.id)}/>)}
        <Field label="Cantidad comprada" value={purchaseQty} onChange={setPurchaseQty}/>
        <Field label="Costo unitario de compra" value={purchaseCost} onChange={setPurchaseCost}/>
        <Button label="Agregar producto a la compra" disabled={busy||!selected} onPress={()=>{
          try{
            if(!/^\d+$/.test(purchaseQty)||Number(purchaseQty)<1||!/^\d+$/.test(purchaseCost))throw Error('Ingresa cantidad positiva y costo entero');
            if(purchaseLines.some(x=>x.producto_id===selected))throw Error('El producto ya está agregado');
            setPurchaseLines([...purchaseLines,{producto_id:selected,cantidad:Number(purchaseQty),costo:Number(purchaseCost)}]);setMessage('');
          }catch(e){setMessage(e instanceof Error?e.message:'Revisa el producto')}
        }}/>
        {purchaseLines.map(line=><View key={line.producto_id} style={{gap:5}}><Text>{products.find(p=>p.id===line.producto_id)?.nombre} · {line.cantidad} × ${line.costo}</Text>
          <Button label="Quitar" onPress={()=>setPurchaseLines(purchaseLines.filter(x=>x.producto_id!==line.producto_id))}/></View>)}
        <Button label="Guardar compra" disabled={busy||!supplierId||!purchaseLines.length} onPress={()=>run(async()=>{
          await core('/compras?empresa_id='+empresa,{sucursal_id:sucursal,proveedor_id:supplierId,productos:purchaseLines});setPurchaseLines([]);setMessage('Compra registrada');
        })}/>
      </Panel>}
      {purchases.map(p=><Panel key={p.id}><Text>Compra · {p.estado}</Text><Text>{suppliers.find(s=>s.id===p.proveedor_id)?.nombre||'Proveedor'}</Text>
        {canWrite&&p.estado==='pendiente'&&<Button label="Confirmar recepción" disabled={busy} onPress={()=>run(async()=>{await core('/compras/'+p.id+'/recibir?empresa_id='+empresa,{});setMessage('Recepción confirmada')})}/>}
      </Panel>)}
      {!purchases.length&&<Text>Aún no hay compras registradas.</Text>}
    </>}
  </View>;
}
