import AsyncStorage from '@react-native-async-storage/async-storage';
import {randomUUID} from 'expo-crypto';
import {auth,core} from './core';

type Pending={path:string,body:Record<string,unknown>};
async function key(company:string){
  const user=(await auth?.getSession())?.data.session?.user.id;
  if(!user)throw Error('Inicia sesión');
  return 'inpulso.pending.sale.'+user+'.'+company;
}
export async function pendingSale(company:string):Promise<Pending|null>{
  const value=await AsyncStorage.getItem(await key(company));
  return value?JSON.parse(value) as Pending:null;
}
export async function sendSale(company:string, path?:string, body?:Record<string,unknown>){
  const storageKey=await key(company);
  const existing=await AsyncStorage.getItem(storageKey);
  let pending:Pending;
  if(existing){
    pending=JSON.parse(existing) as Pending;
    if(path)throw Error('Hay una venta pendiente. Recupérala antes de iniciar otra.');
  }else{
    if(!path||!body)throw Error('No hay una venta pendiente');
    pending={path,body:{...body,solicitud_id:randomUUID()}};
    await AsyncStorage.setItem(storageKey,JSON.stringify(pending));
  }
  try{
    const result=await core(pending.path,pending.body);
    await AsyncStorage.removeItem(storageKey);
    return result;
  }catch(error){
    if(error instanceof Error && 'status' in error && typeof error.status==='number' && error.status>=400 && error.status<500 && ![401,408,429].includes(error.status))
      await AsyncStorage.removeItem(storageKey);
    throw error;
  }
}
