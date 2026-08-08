import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import AppTabBar from '../components/AppTabBar';

import MeseroDashboard from '../screens/mesero/MeseroDashboard';
import MesasScreen from '../screens/mesero/MesasScreen';
import CrearPedidoScreen from '../screens/mesero/CrearPedidoScreen';
import DetallePedidoScreen from '../screens/mesero/DetallePedidoScreen';
import PerfilScreen from '../screens/shared/PerfilScreen';

const Tab = createBottomTabNavigator();
const Stack = createNativeStackNavigator();

// Un stack para el flujo de crear pedido / detalle
function PedidosStack() {
  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      <Stack.Screen name="CrearPedido" component={CrearPedidoScreen} />
      <Stack.Screen name="DetallePedido" component={DetallePedidoScreen} />
    </Stack.Navigator>
  );
}

export default function MeseroNavigator() {
  return (
    <Tab.Navigator
      tabBar={(props) => <AppTabBar {...props} />}
      screenOptions={{
        headerShown: false,
      }}
    >
      <Tab.Screen name="Inicio" component={MeseroDashboard} options={{ tabBarIconName: (focused) => focused ? 'home' : 'home-outline' }} />
      <Tab.Screen name="Mesas" component={MesasScreen} options={{ tabBarIconName: (focused) => focused ? 'grid' : 'grid-outline' }} />
      <Tab.Screen
        name="Pedidos"
        component={PedidosStack}
        options={{ tabBarLabel: 'Nuevo', tabBarIconName: (focused) => focused ? 'add-circle' : 'add-circle-outline' }}
        listeners={({ navigation }) => ({
          tabPress: (event) => {
            event.preventDefault();
            navigation.navigate('Mesas');
          },
        })}
      />
      <Tab.Screen name="Perfil" component={PerfilScreen} options={{ tabBarIconName: (focused) => focused ? 'person' : 'person-outline' }} />
    </Tab.Navigator>
  );
}
