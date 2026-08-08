import React, { useContext, useState, useEffect } from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { AuthContext } from '../context/AuthContext';
import SplashScreen from '../screens/auth/SplashScreen';
import LoginScreen from '../screens/auth/LoginScreen';

import MeseroNavigator from './MeseroNavigator';
import CocinaNavigator from './CocinaNavigator';
import CajaNavigator from './CajaNavigator';

export default function AppNavigator() {
  const { isLoading, logout, userToken, userInfo } = useContext(AuthContext);
  const [showSplash, setShowSplash] = useState(true);

  useEffect(() => {
    const timer = setTimeout(() => {
      setShowSplash(false);
    }, 1400);
    return () => clearTimeout(timer);
  }, []);

  if (isLoading || showSplash) {
    return <SplashScreen />;
  }

  return (
    <NavigationContainer>
      {userToken == null ? (
        <LoginScreen />
      ) : (
        <>
          {userInfo?.rol === 'mesero' && <MeseroNavigator />}
          {userInfo?.rol === 'cocina' && <CocinaNavigator />}
          {userInfo?.rol === 'caja' && <CajaNavigator />}
          {['admin', 'administrador'].includes(userInfo?.rol) && <MeseroNavigator />}
          {!['mesero', 'cocina', 'caja', 'admin', 'administrador'].includes(userInfo?.rol) && (
            <View style={styles.unsupportedContainer}>
              <Text style={styles.unsupportedTitle}>Rol no disponible</Text>
              <Text style={styles.unsupportedMessage}>
                Tu cuenta no tiene un módulo móvil asignado. Solicita apoyo al administrador.
              </Text>
              <TouchableOpacity style={styles.logoutButton} onPress={logout}>
                <Text style={styles.logoutButtonText}>Cerrar sesión</Text>
              </TouchableOpacity>
            </View>
          )}
        </>
      )}
    </NavigationContainer>
  );
}

const styles = StyleSheet.create({
  unsupportedContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 28,
    backgroundColor: '#FCF7FB',
  },
  unsupportedTitle: { color: '#352728', fontSize: 24, fontWeight: '900' },
  unsupportedMessage: { marginTop: 10, color: '#756A6B', textAlign: 'center', lineHeight: 21 },
  logoutButton: { marginTop: 22, paddingHorizontal: 22, paddingVertical: 13, borderRadius: 14, backgroundColor: '#90694A' },
  logoutButtonText: { color: '#FFFFFF', fontWeight: '800' },
});
