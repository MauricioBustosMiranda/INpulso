import {useState} from 'react';
import {router} from 'expo-router';
import {auth} from '../services/core';
import {Text,Panel} from '../theme/appearance';
import {Button,Field,Screen} from './Controls';

export function AccountForm({register}:{register:boolean}) {
  const [email,emailSet]=useState(''),[password,passSet]=useState(''),[name,nameSet]=useState('');
  const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
  async function submit() {
    if(!auth){setMessage('Esta instalación utiliza la demo local.');return}
    setBusy(true);setMessage('');
    try {
      const credentials={email:email.trim(),password};
      const result=register?await auth.signUp({...credentials,options:{data:{nombre:name.trim()}}}):await auth.signInWithPassword(credentials);
      if(result.error)throw result.error;
      if(result.data.session)router.replace('/');
      else setMessage('Revisa tu correo para confirmar la cuenta y luego inicia sesión.');
    }catch(e){setMessage(e instanceof Error?e.message:'Error de conexión')}finally{setBusy(false)}
  }
  return <Screen><Text style={{fontSize:32,fontWeight:'800',color:'#32876B'}}>INpulso</Text><Text>El pulso de tu negocio</Text><Panel>
    <Text style={{fontSize:26,fontWeight:'700'}}>{register?'Crea tu cuenta':'Te damos la bienvenida'}</Text>
    <Text>{register?'Comienza con tus datos personales. Después podrás agregar tu empresa.':'Ingresa para continuar con tu negocio.'}</Text>
    {register&&<Text>Paso 1 de 3 · Cuenta, empresa y sucursal</Text>}
    {register&&<Field label="Nombre" value={name} onChange={nameSet}/>}
    <Field label="Correo electrónico" value={email} onChange={emailSet}/>
    <Field label="Contraseña" value={password} onChange={passSet} secret/>
    {Boolean(message)&&<Text accessibilityRole="alert">{message}</Text>}
    <Button label={register?'Registrarme':'Entrar'} onPress={submit} disabled={busy||!email.trim()||!password}/>
    <Button label={register?'Ya tengo cuenta':'Crear cuenta'} onPress={()=>router.replace(register?'/login':'/registro')}/>
    {!auth&&<Button label="Abrir demo local" onPress={()=>router.replace('/')}/>}
  </Panel></Screen>;
}
