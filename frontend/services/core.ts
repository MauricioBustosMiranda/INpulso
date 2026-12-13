import {createClient} from '@supabase/supabase-js';
import Constants from 'expo-constants';
import {Platform} from 'react-native';

const url=process.env.EXPO_PUBLIC_SUPABASE_URL;
const key=process.env.EXPO_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
export const configured=Boolean(url || key);
export const auth=url && key ? createClient(url,key,{auth:{persistSession:false,detectSessionInUrl:false}}).auth : null;
const host=Platform.OS==='web'?window.location.hostname:Constants.expoConfig?.hostUri?.split(':')[0];
const base=process.env.EXPO_PUBLIC_API_URL || (Platform.OS==='web' && !__DEV__?window.location.origin:`http://${host || 'localhost'}:8002`);

export async function core(path:string, body?:Record<string,unknown>, method?:'PATCH') {
  const session=await auth?.getSession();
  const token=session?.data.session?.access_token;
  if(!token) throw Error('Inicia sesión');
  const res=await fetch(base+'/api/v1'+path,{
    method:method|| (body?'POST':'GET'),
    headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},
    ...(body?{body:JSON.stringify(body)}:{})
  });
  const result=await res.json();
  if(!res.ok) throw Object.assign(new Error(typeof result.detail==='string'?result.detail:'Revisa los campos de la ficha'), {status:res.status});
  return result;
}
