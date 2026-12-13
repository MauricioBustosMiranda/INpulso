import {Pressable,ScrollView,TextInput,View} from 'react-native';
import {Text,ThemeButton,useTheme} from '../theme/appearance';
import type {PropsWithChildren} from 'react';
import {useSafeAreaInsets} from 'react-native-safe-area-context';

export function Screen({children}:PropsWithChildren) {
  const {colors}=useTheme();
  const insets=useSafeAreaInsets();
  return <ScrollView keyboardShouldPersistTaps="handled" style={{backgroundColor:colors.bg}} contentContainerStyle={{padding:22,paddingTop:Math.max(24,insets.top),paddingBottom:22+insets.bottom,gap:16,width:'100%',maxWidth:760,alignSelf:'center'}}><ThemeButton/>{children}</ScrollView>;
}
export function Field({label,value,onChange,secret=false}:{label:string,value:string,onChange:(v:string)=>void,secret?:boolean}) {
  const {colors}=useTheme();
  return <View style={{gap:4}}><Text>{label}</Text><TextInput accessibilityLabel={label} value={value} onChangeText={onChange} secureTextEntry={secret} autoCapitalize="none" style={{backgroundColor:colors.bg,color:colors.ink,borderColor:colors.line,borderWidth:1,padding:12,borderRadius:8}}/></View>;
}
export function Button({label,onPress,disabled=false}:{label:string,onPress:()=>void,disabled?:boolean}) {
  return <Pressable disabled={disabled} accessibilityRole="button" onPress={onPress} style={{padding:12,borderRadius:8,backgroundColor:disabled?'#596561':'#20684F'}}><Text style={{color:'white',fontWeight:'600'}}>{label}</Text></Pressable>;
}
