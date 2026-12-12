import {useState} from 'react';
import {View} from 'react-native';
import Svg,{Line,Polyline} from 'react-native-svg';
import {Field} from './Controls';
import {Text,Panel,useTheme} from '../theme/appearance';
import {simulate} from '../services/replenishment';

const inputs = [
  ['Unidades vendidas','180'],['Días observados','30'],['Disponible','20'],
  ['Plazo de entrega (días)','3'],['Intervalo de compra (días)','7'],['Seguridad (días)','2'],
  ['En tránsito','0'],['Comprometido','0'],['Costo unitario CLP','1500']
];

export default function ReplenishmentExample(){
  const {colors}=useTheme();
  const [values,setValues]=useState(inputs.map(([,value])=>value));
  const nums=values.map(Number);
  const [units,days,stock,lead,cycle,buffer,transit,reserved,cost]=nums;
  const valid=values.every((v,i)=>/^\d+$/.test(v.trim())&&Number.isSafeInteger(nums[i])&&nums[i]<=100000000)&&days>0&&cycle>0;
  const {demand,safety,target,quantity,investment,reorderPoint,coverage}=simulate(units,days,stock,lead,cycle,buffer,transit,reserved,cost);
  // Steady-state, complete replenishments after each review interval.
  const peak=safety+demand*cycle, scale=Math.max(1,peak);
  const y=(v:number)=>96-84*v/scale;
  const points=[0,1,2].flatMap(i=>[[4+i*96,y(peak)],[100+i*96,y(safety)]]).map(p=>p.join(',')).join(' ');
  return <Panel><Text style={{fontSize:20,fontWeight:'700'}}>Simulador de reposición</Text>
    <Text>Escenario editable, con demanda constante. Los cambios aquí solo afectan la simulación.</Text>
    <View style={{flexDirection:'row',flexWrap:'wrap',gap:10}}>{inputs.map(([label],i)=><View key={label} style={{flexGrow:1,minWidth:140}}><Field label={label} value={values[i]} onChange={v=>setValues(values.map((old,j)=>j===i?v:old))}/></View>)}</View>
    {valid?<><Text>Demanda diaria {demand.toLocaleString('es-CL',{maximumFractionDigits:2})} un. · Seguridad {safety.toLocaleString('es-CL')} un.</Text>
    <Text>Cobertura {coverage===null?'sin consumo observado':coverage.toLocaleString('es-CL',{maximumFractionDigits:1})+' días'}</Text>
    <Text>Punto de pedido {reorderPoint.toLocaleString('es-CL')} un. · Stock objetivo {target.toLocaleString('es-CL')} un.</Text>
    <Text style={{fontWeight:'700',color:colors.accent}}>Compra sugerida {quantity.toLocaleString('es-CL')} un. · Inversión ${investment.toLocaleString('es-CL')}</Text>
    <Text>Stock disponible en tres ciclos regulares de {cycle} días</Text>
    <Svg width="100%" height={112} viewBox="0 0 300 104" accessibilityLabel="Stock proyectado por ciclo">
      <Line x1={2} x2={296} y1={y(safety)} y2={y(safety)} stroke={colors.muted} strokeDasharray="4 3"/>
      <Polyline points={points} fill="none" stroke={colors.accent} strokeWidth={3}/>
    </Svg><Text>Línea punteada: stock de seguridad. Cada salto representa la recepción del pedido.</Text></>:<Text>Usa enteros positivos o cero. Los días observados y el intervalo deben ser mayores que cero.</Text>}
  </Panel>;
}
