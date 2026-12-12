import {Stack} from 'expo-router';
import {Appearance} from '../theme/appearance';

export default function Layout() {
  return <Appearance><Stack screenOptions={{headerShown:false}}/></Appearance>;
}
