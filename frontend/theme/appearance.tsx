import React, {createContext, useContext, useEffect, useState} from 'react';
import {Pressable, Text as NativeText, TextProps, useColorScheme, View} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';

const light = {bg:'#F5F7F9', surface:'#FFFFFF', ink:'#182230', muted:'#667085', line:'#E5E7EB', brand:'#0B3D3B', accent:'#0F766E'};
const dark = {bg:'#202223', surface:'#303334', ink:'#FFFFFF', muted:'#D4DCDA', line:'#657370', brand:'#0B3D3B', accent:'#34D399'};
const Theme = createContext({colors:light, isDark:false, toggle:()=>{}});
export const useTheme = () => useContext(Theme);

export function Appearance({children}:React.PropsWithChildren) {
  const system = useColorScheme();
  const [choice, setChoice] = useState<string|null>(null);
  useEffect(()=>{let active=true; AsyncStorage.getItem('appearance').then(v=>{if(active)setChoice(v)}).catch(()=>{}); return ()=>{active=false}},[]);
  const isDark = (choice ?? system) === 'dark';
  function toggle() {
    const value = isDark ? 'light' : 'dark';
    setChoice(value);
    void AsyncStorage.setItem('appearance',value).catch(()=>{});
  }
  return <Theme.Provider value={{colors:isDark?dark:light,isDark,toggle}}>{children}</Theme.Provider>;
}

export function Text({style,...props}:TextProps) {
  const {colors}=useTheme();
  return <NativeText {...props} style={[{color:colors.ink},style]}/>;
}

export function ThemeButton({onDark=false}:{onDark?:boolean}) {
  const {colors,isDark,toggle}=useTheme();
  return <Pressable accessibilityRole="button" accessibilityLabel={isDark?'Usar modo claro':'Usar modo oscuro'} onPress={toggle} style={{alignSelf:'flex-start',padding:10,borderRadius:20}}>
    <Text style={{fontSize:20,color:onDark?'#D1FAE5':colors.muted}}>{isDark?'☀':'☾'}</Text>
  </Pressable>;
}

export function Panel({children}:React.PropsWithChildren) {
  const {colors}=useTheme();
  return <View style={{backgroundColor:colors.surface,borderRadius:12,padding:16,gap:10}}>{children}</View>;
}
