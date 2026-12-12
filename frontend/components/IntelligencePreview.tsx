import {useState} from 'react';
import {View} from 'react-native';
import Svg,{Polyline,Line} from 'react-native-svg';
import {Button} from './Controls';
import ReplenishmentExample from './ReplenishmentExample';
import {Panel,Text,useTheme} from '../theme/appearance';

const levels=['Descriptiva','Diagnóstica','Predictiva','Prescriptiva','Comparativa'];
const questions=['¿Qué ocurrió?','¿Por qué ocurrió?','¿Qué ocurrirá probablemente?','¿Qué debería hacer?','¿Cómo puedo mejorar respecto a negocios similares?'];
const daily=[16000,18000,15000,21000,19000,23000,28000];
export default function IntelligencePreview(){
  const [level,select]=useState(0);
  const {colors}=useTheme();
  return <><Text style={{fontSize:24,fontWeight:'700'}}>Inteligencia comercial</Text>
    <Text>Ejemplo guiado con datos ficticios. Las alertas de tu inventario aparecen al final.</Text>
    <View style={{flexDirection:'row',flexWrap:'wrap',gap:6}}>{levels.map((label,i)=><Button key={label} label={label} disabled={level===i} onPress={()=>select(i)}/>)}</View>
    <Panel><Text style={{fontSize:20,fontWeight:'700'}}>{questions[level]}</Text>
    {level===0&&<><Text>Ventas semanales $140.000 · 70 tickets · Ticket promedio $2.000</Text>
    <Svg width="100%" height={110} viewBox="0 0 300 100" accessibilityLabel="Ventas diarias de lunes a domingo">
      <Line x1={4} x2={296} y1={96} y2={96} stroke={colors.line}/>
      <Polyline points={daily.map((v,i)=>[4+i*48,96-90*v/30000].join(',')).join(' ')} fill="none" stroke={colors.accent} strokeWidth={3}/>
    </Svg><Text>Lun a dom · Ventas en miles de CLP: 16, 18, 15, 21, 19, 23, 28.</Text></>}
    {level===1&&<><Text>La semana anterior registró 60 tickets de $2.000. Esta semana registró 70 al mismo ticket promedio.</Text><Text>Los 10 tickets adicionales explican los $20.000 de aumento. El motivo de la mayor afluencia requiere investigación.</Text></>}
    {level===2&&<><Text>Proyección de referencia: $20.000 diarios.</Text><Text>Es el promedio de los siete días del gráfico. Si se mantiene esa demanda, la siguiente semana sumaría $140.000. Una sola semana todavía impide medir el error fuera de muestra.</Text></>}
    {level===3&&<Text>Evalúa cuánto comprar según la demanda, el plazo del proveedor y el inventario en tránsito.</Text>}
    {level===4&&<><Text>Referencia disponible: la semana anterior del mismo local. Ventas +16,7% y ticket promedio sin variación.</Text><Text>La comparación con otras empresas requiere negocios comparables, autorización y datos suficientes.</Text></>}
    </Panel>{level===3&&<ReplenishmentExample/>}</>;
}
