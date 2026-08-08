import React, { useContext, useEffect, useRef } from 'react';
import { ActivityIndicator, Animated, Image, StyleSheet, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { AuthContext } from '../../context/AuthContext';
import { colors } from '../../theme/colors';

const ROLE_COPY = {
  mesero: ['MESERO', 'Preparando tu salón'],
  cocina: ['COCINA', 'Sincronizando comandas'],
  caja: ['CAJA', 'Preparando tu turno'],
  administrador: ['ADMIN', 'Cargando Coffee Code'],
  admin: ['ADMIN', 'Cargando Coffee Code'],
};

export default function SplashScreen() {
  const { userInfo } = useContext(AuthContext);
  const entrance = useRef(new Animated.Value(0)).current;
  const pulse = useRef(new Animated.Value(0)).current;
  const roleCopy = ROLE_COPY[userInfo?.rol] || ['COFFEE CODE', 'Gestión ágil, servicio memorable'];

  useEffect(() => {
    const entranceAnimation = Animated.spring(entrance, {
      toValue: 1,
      damping: 14,
      stiffness: 115,
      mass: 0.8,
      useNativeDriver: true,
    });
    const pulseAnimation = Animated.loop(
      Animated.sequence([
        Animated.timing(pulse, { toValue: 1, duration: 1200, useNativeDriver: true }),
        Animated.timing(pulse, { toValue: 0, duration: 1200, useNativeDriver: true }),
      ]),
    );

    entranceAnimation.start();
    pulseAnimation.start();
    return () => {
      entranceAnimation.stop();
      pulseAnimation.stop();
    };
  }, [entrance, pulse]);

  const logoScale = entrance.interpolate({ inputRange: [0, 1], outputRange: [0.86, 1] });
  const contentY = entrance.interpolate({ inputRange: [0, 1], outputRange: [22, 0] });
  const haloScale = pulse.interpolate({ inputRange: [0, 1], outputRange: [0.94, 1.08] });

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.topOrb} />
      <View style={styles.bottomOrb} />

      <Animated.View style={[styles.halo, { transform: [{ scale: haloScale }] }]} />
      <Animated.View
        style={[
          styles.content,
          { opacity: entrance, transform: [{ translateY: contentY }, { scale: logoScale }] },
        ]}
      >
        <View style={styles.logoCard}>
          <View style={styles.logoInner}>
            <Image
              source={require('../../../assets/LOGOCOFFECODE.png')}
              style={styles.logo}
              resizeMode="contain"
            />
          </View>
          <View style={styles.onlineBadge}>
            <Ionicons name="sparkles" size={15} color={colors.white} />
          </View>
        </View>

        <Text style={styles.eyebrow}>OPERACIÓN EN TIEMPO REAL</Text>
        <Text style={styles.title}>{roleCopy[0]}</Text>
        <Text style={styles.subtitle}>{roleCopy[1]}</Text>
      </Animated.View>

      <Animated.View style={[styles.loader, { opacity: entrance }]}>
        <ActivityIndicator color={colors.coffee} />
        <Text style={styles.loaderText}>Conectando con tu cafetería</Text>
      </Animated.View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    overflow: 'hidden',
    backgroundColor: colors.light,
  },
  topOrb: {
    position: 'absolute',
    top: -180,
    right: -150,
    width: 360,
    height: 360,
    borderRadius: 180,
    backgroundColor: colors.mintLight,
  },
  bottomOrb: {
    position: 'absolute',
    bottom: -160,
    left: -120,
    width: 320,
    height: 320,
    borderRadius: 160,
    backgroundColor: 'rgba(211, 184, 149, 0.22)',
  },
  halo: {
    position: 'absolute',
    width: 240,
    height: 240,
    borderRadius: 120,
    backgroundColor: 'rgba(144, 105, 74, 0.10)',
  },
  content: {
    width: '100%',
    paddingHorizontal: 28,
    alignItems: 'center',
  },
  logoCard: {
    width: 164,
    height: 164,
    borderRadius: 52,
    padding: 9,
    backgroundColor: 'rgba(255,255,255,0.72)',
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 14 },
    shadowOpacity: 0.14,
    shadowRadius: 26,
    elevation: 10,
  },
  logoInner: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    borderRadius: 44,
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
  },
  logo: { width: 104, height: 104 },
  onlineBadge: {
    position: 'absolute',
    right: 0,
    bottom: 10,
    width: 34,
    height: 34,
    borderRadius: 17,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.coffee,
    borderWidth: 3,
    borderColor: colors.light,
  },
  eyebrow: {
    marginTop: 34,
    color: colors.coffee,
    fontSize: 11,
    fontWeight: '800',
    letterSpacing: 1.8,
  },
  title: {
    marginTop: 8,
    color: colors.dark,
    fontSize: 36,
    fontWeight: '900',
    letterSpacing: -1,
    textAlign: 'center',
  },
  subtitle: {
    marginTop: 8,
    color: colors.darkMuted,
    fontSize: 15,
    fontWeight: '500',
    textAlign: 'center',
  },
  loader: {
    position: 'absolute',
    bottom: 58,
    alignItems: 'center',
  },
  loaderText: {
    marginTop: 10,
    color: colors.darkMuted,
    fontSize: 12,
    fontWeight: '600',
  },
});
