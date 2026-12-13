import AsyncStorage from '@react-native-async-storage/async-storage';
import {randomUUID} from 'expo-crypto';
import {auth,core} from './core';

type Pending = {path:string, body:Record<string,unknown>};

async function storageKey(company:string) {
  const result=await auth?.getSession();
  const user=result?.data.session?.user.id;
  if(!user) throw Error('Inicia sesión');
  return 'inpulso.pending.stock.'+user+'.'+company;
}

export async function readPending(company:string):Promise<Pending|null> {
  const value=await AsyncStorage.getItem(await storageKey(company));
  return value ? JSON.parse(value) as Pending : null;
}

export async function sendPending(company:string, path?:string, body?:Record<string,unknown>) {
  const key=await storageKey(company);
  const existing=await AsyncStorage.getItem(key);
  let pending:Pending;
  if(existing) {
    pending=JSON.parse(existing) as Pending;
    if(path && (pending.path!==path || JSON.stringify({...pending.body,solicitud_id:undefined})!==JSON.stringify(body))) {
      throw Error('Hay una operación pendiente. Reinténtala antes de registrar otra.');
    }
  } else {
    if(!path || !body) throw Error('No hay una operación pendiente');
    pending={path,body:{...body,solicitud_id:randomUUID()}};
    await AsyncStorage.setItem(key,JSON.stringify(pending));
  }
  try {
    const result=await core(pending.path,pending.body);
    await AsyncStorage.removeItem(key);
    return result;
  } catch(error) {
    if(error instanceof Error && 'status' in error && (error.status===409 || error.status===422)) {
      await AsyncStorage.removeItem(key);
    }
    throw error;
  }
}
