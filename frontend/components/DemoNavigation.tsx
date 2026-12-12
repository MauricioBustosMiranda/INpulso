import {Pressable,ScrollView,View} from 'react-native';
import {Text,useTheme} from '../theme/appearance';

export function DemoNavigation({active,wide,select}:{active:string,wide:boolean,select:(name:string)=>void}){
  const {colors}=useTheme();
  return <View style={{backgroundColor:colors.brand,width:wide?170:'100%',paddingTop:wide?44:4,paddingBottom:wide?12:8}}>
    {wide&&<Text style={{padding:12,color:'white',fontSize:22,fontWeight:'700'}}>INpulso</Text>}
    <ScrollView horizontal={!wide} showsHorizontalScrollIndicator={false} contentContainerStyle={{gap:4,padding:5}}>
      {['Pulso','Stock','POS','Inteligencia','Geo'].map(item=><Pressable key={item} accessibilityRole="button" accessibilityState={{selected:item===active}} onPress={()=>select(item)} style={{paddingHorizontal:12,paddingVertical:12,borderRadius:8,backgroundColor:active===item?'#20684F':colors.brand}}><Text style={{color:'white',fontWeight:item===active?'700':'500'}}>{item}</Text></Pressable>)}
    </ScrollView>
  </View>;
}
