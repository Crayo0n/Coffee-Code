import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import AppTabBar from '../components/AppTabBar';

import CajaDashboard from '../screens/caja/CajaDashboard';
import PosScreen from '../screens/caja/PosScreen';
import HistorialScreen from '../screens/caja/HistorialScreen';
import TicketScreen from '../screens/caja/TicketScreen';
import PerfilScreen from '../screens/shared/PerfilScreen';

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

function TurnoStack() {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      <Stack.Screen name="Historial" component={HistorialScreen} />
      <Stack.Screen name="Ticket" component={TicketScreen} />
    </Stack.Navigator>
  );
}

function CajaStack() {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      <Stack.Screen name="Dashboard" component={CajaDashboard} />
      <Stack.Screen name="Pos" component={PosScreen} />
    </Stack.Navigator>
  );
}


export default function CajaNavigator() {
  return (
    <Tab.Navigator
      tabBar={(props) => <AppTabBar {...props} />}
      screenOptions={{
        headerShown: false,
      }}
    >
      <Tab.Screen name="Caja" component={CajaStack} options={{ tabBarIconName: (focused) => focused ? 'cash' : 'cash-outline' }} />
      <Tab.Screen name="Turno" component={TurnoStack} options={{ tabBarIconName: (focused) => focused ? 'receipt' : 'receipt-outline' }} />
      <Tab.Screen name="Perfil" component={PerfilScreen} options={{ tabBarIconName: (focused) => focused ? 'person' : 'person-outline' }} />
    </Tab.Navigator>
  );
}
