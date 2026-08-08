import React from 'react';
import { createBottomTabNavigator } from '@react-navigation/bottom-tabs';
import AppTabBar from '../components/AppTabBar';

import CocinaDashboard from '../screens/cocina/CocinaDashboard';
import PerfilScreen from '../screens/shared/PerfilScreen';

const Tab = createBottomTabNavigator();

export default function CocinaNavigator() {
  return (
    <Tab.Navigator
      tabBar={(props) => <AppTabBar {...props} />}
      screenOptions={{
        headerShown: false,
      }}
    >
      <Tab.Screen name="Cocina" component={CocinaDashboard} options={{ tabBarIconName: (focused) => focused ? 'restaurant' : 'restaurant-outline' }} />
      <Tab.Screen name="Perfil" component={PerfilScreen} options={{ tabBarIconName: (focused) => focused ? 'person' : 'person-outline' }} />
    </Tab.Navigator>
  );
}
