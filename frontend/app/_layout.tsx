import {Stack} from 'expo-router';
import {Appearance} from '../theme/appearance';
import {SafeAreaProvider} from 'react-native-safe-area-context';

export default function Layout() {
  return <SafeAreaProvider><Appearance><Stack screenOptions={{headerShown:false}}/></Appearance></SafeAreaProvider>;
}
