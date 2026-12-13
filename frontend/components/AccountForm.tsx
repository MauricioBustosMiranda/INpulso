import {useEffect,useState} from 'react';
import {Platform} from 'react-native';
import {router} from 'expo-router';
import {auth} from '../services/core';
import {Text,Panel} from '../theme/appearance';
import {Button,Field,Screen} from './Controls';

export function AccountForm({register}:{register:boolean}) {
  const [email,emailSet]=useState(''),[password,passSet]=useState(''),[name,nameSet]=useState('');
  const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
  const [recovery,setRecovery]=useState(false);
  useEffect(()=>{
    if(Platform.OS!=='web'||!auth)return;
    const params=new URLSearchParams(window.location.hash.slice(1));
    if(params.get('type')!=='recovery')return;
    const access_token=params.get('access_token'),refresh_token=params.get('refresh_token');
    window.history.replaceState(null,'',window.location.pathname);
    if(!access_token||!refresh_token){setMessage('El enlace de recuperación no es válido.');return}
    setBusy(true);
    auth.setSession({access_token,refresh_token}).then(result=>{
      if(result.error)setMessage(result.error.message);
      else setRecovery(true);
    }).catch(()=>setMessage('No se pudo verificar el enlace de recuperación.')).finally(()=>setBusy(false));
  },[]);
  async function submit() {
    if(!auth){setMessage('Esta instalación utiliza la demo local.');return}
    setBusy(true);setMessage('');
    try {
      if(recovery){
        const result=await auth.updateUser({password});
        if(result.error)throw result.error;
        await auth.signOut();setRecovery(false);passSet('');setMessage('Contraseña actualizada. Ya puedes iniciar sesión.');return;
      }
      const credentials={email:email.trim(),password};
      const result=register?await auth.signUp({...credentials,options:{data:{nombre:name.trim()}}}):await auth.signInWithPassword(credentials);
      if(result.error)throw result.error;
      if(result.data.session)router.replace('/');
      else setMessage('Revisa tu correo para confirmar la cuenta y luego inicia sesión.');
    }catch(e){setMessage(e instanceof Error?e.message:'Error de conexión')}finally{setBusy(false)}
  }
  return <Screen><Text style={{fontSize:32,fontWeight:'800',color:'#32876B'}}>INpulso</Text><Text>El pulso de tu negocio</Text><Panel>
    <Text style={{fontSize:26,fontWeight:'700'}}>{recovery?'Crear contraseña nueva':register?'Crea tu cuenta':'Te damos la bienvenida'}</Text>
    <Text>{recovery?'Escribe una contraseña nueva para tu cuenta.':register?'Comienza con tus datos personales. Después podrás agregar tu empresa.':'Ingresa para continuar con tu negocio.'}</Text>
    {register&&<Text>Paso 1 de 3 · Cuenta, empresa y sucursal</Text>}
    {register&&!recovery&&<Field label="Nombre" value={name} onChange={nameSet}/>}
    {!recovery&&<Field label="Correo electrónico" value={email} onChange={emailSet}/>}
    <Field label={recovery?'Contraseña nueva':'Contraseña'} value={password} onChange={passSet} secret/>
    {Boolean(message)&&<Text accessibilityRole="alert">{message}</Text>}
    <Button label={recovery?'Guardar contraseña':register?'Registrarme':'Entrar'} onPress={submit} disabled={busy||(!recovery&&!email.trim())||!password}/>
    {!recovery&&<Button label={register?'Ya tengo cuenta':'Crear cuenta'} onPress={()=>router.replace(register?'/login':'/registro')}/>}
    {!auth&&<Button label="Abrir demo local" onPress={()=>router.replace('/')}/>}
  </Panel></Screen>;
}
