import React, {createContext, useContext, useEffect, useState} from 'react';
import {Pressable, Text as NativeText, TextProps, useColorScheme, View} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';

const light = {bg:'#FFFFFF', surface:'#F3F5F7', ink:'#182230', muted:'#485760', line:'#B8C3C0', brand:'#142D29', accent:'#20684F'};
const dark = {bg:'#282A2B', surface:'#343738', ink:'#FFFFFF', muted:'#D4DCDA', line:'#657370', brand:'#142D29', accent:'#69E1AA'};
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

export function ThemeButton() {
  const {colors,isDark,toggle}=useTheme();
  return <Pressable accessibilityRole="button" onPress={toggle} style={{alignSelf:'flex-start',padding:10,borderRadius:8,borderColor:colors.line,borderWidth:1}}>
    <Text>{isDark?'Usar modo claro':'Usar modo oscuro'}</Text>
  </Pressable>;
}

export function Panel({children}:React.PropsWithChildren) {
  const {colors}=useTheme();
  return <View style={{backgroundColor:colors.surface,borderRadius:12,padding:16,gap:10}}>{children}</View>;
}
