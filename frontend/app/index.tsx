import {useEffect,useState} from 'react';
import {Redirect} from 'expo-router';
import type {Session} from '@supabase/supabase-js';
import Home from '../index';
import {auth,configured} from '../services/core';
import CompanyDashboard from '../components/CompanyDashboard';
import {Text} from '../theme/appearance';

export default function Index() {
  const [session,setSession]=useState<Session|null>(null);
  const [ready,setReady]=useState(false);
  useEffect(()=>{
    if(!auth)return;
    const {data}=auth.onAuthStateChange((_event,value)=>{setSession(value);setReady(true)});
    return ()=>data.subscription.unsubscribe();
  },[]);
  if(!configured)return <Home/>;
  if(!auth)return <Text>Completa la configuración pública de Supabase.</Text>;
  if(!ready)return <Text>Cargando sesión…</Text>;
  return session?<CompanyDashboard key={session.user.id}/>:<Redirect href="/login"/>;
}
