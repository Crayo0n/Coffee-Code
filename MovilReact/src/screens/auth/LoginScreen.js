import React, { useState, useContext, useEffect, useRef } from 'react';
import { 
  View, Text, TextInput, TouchableOpacity, StyleSheet, Alert, 
  ActivityIndicator, Image, KeyboardAvoidingView, Platform, 
  TouchableWithoutFeedback, Keyboard, ScrollView, Animated
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { AuthContext } from '../../context/AuthContext';
import { authService } from '../../services/authService';
import { colors } from '../../theme/colors';
import { getApiErrorMessage } from '../../utils/apiError';

export default function LoginScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const { login } = useContext(AuthContext);

  // Animaciones de entrada
  const fadeAnim = useRef(new Animated.Value(0)).current;
  const slideAnim = useRef(new Animated.Value(30)).current;

  useEffect(() => {
    Animated.parallel([
      Animated.timing(fadeAnim, {
        toValue: 1,
        duration: 800,
        useNativeDriver: true,
      }),
      Animated.spring(slideAnim, {
        toValue: 0,
        friction: 5,
        tension: 40,
        useNativeDriver: true,
      })
    ]).start();
  }, []);

  const handleLogin = async () => {
    const normalizedEmail = email.trim().toLowerCase();
    if (!normalizedEmail || !password) {
      Alert.alert('Datos incompletos', 'Ingresa tu correo y contraseña para continuar.');
      return;
    }
    
    setLoading(true);
    try {
      Keyboard.dismiss();
      const data = await authService.login(normalizedEmail, password);
      await login(data.access_token, data.user);
    } catch (error) {
      Alert.alert('No pudimos iniciar sesión', getApiErrorMessage(error, 'Revisa tus datos e intenta nuevamente.'));
    } finally {
      setLoading(false);
    }
  };

  return (
    <SafeAreaView style={styles.safeArea}>
      <KeyboardAvoidingView 
        style={styles.container}
        behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      >
        <TouchableWithoutFeedback onPress={Keyboard.dismiss}>
          <ScrollView 
            contentContainerStyle={styles.scrollContainer}
            showsVerticalScrollIndicator={false}
            keyboardShouldPersistTaps="handled"
            bounces={false}
          >
            <Animated.View 
              style={[
                styles.innerContainer, 
                { opacity: fadeAnim, transform: [{ translateY: slideAnim }] }
              ]}
            >
              <View style={styles.headerContainer}>
                <View style={styles.logoContainer}>
                  <Image source={require('../../../assets/LOGOCOFFECODE.png')} style={styles.logo} />
                </View>
                <Text style={styles.welcomeText}>Bienvenido</Text>
                <Text style={styles.brandText}>Tu operación Coffee Code, en un solo lugar</Text>
              </View>

              <View style={styles.formContainer}>
                <Text style={styles.label}>CORREO ELECTRÓNICO</Text>
                <View style={styles.inputContainer}>
                  <Ionicons name="mail-outline" size={20} color={colors.darkLight} style={styles.leftIcon} />
                  <TextInput 
                    style={styles.input}
                    placeholder="ejemplo@coffeecode.com"
                    placeholderTextColor={colors.darkLight}
                    value={email}
                    onChangeText={setEmail}
                    autoCapitalize="none"
                    keyboardType="email-address"
                    autoCorrect={false}
                    autoComplete="email"
                    textContentType="username"
                    returnKeyType="next"
                    accessibilityLabel="Correo electrónico"
                  />
                </View>

                <Text style={styles.label}>CONTRASEÑA</Text>
                <View style={styles.inputContainer}>
                  <Ionicons name="lock-closed-outline" size={20} color={colors.darkLight} style={styles.leftIcon} />
                  <TextInput 
                    style={[styles.input, styles.inputWithRightIcon]}
                    placeholder="••••••••"
                    placeholderTextColor={colors.darkLight}
                    secureTextEntry={!showPassword}
                    value={password}
                    onChangeText={setPassword}
                    autoCorrect={false}
                    autoComplete="current-password"
                    textContentType="password"
                    returnKeyType="done"
                    onSubmitEditing={handleLogin}
                    accessibilityLabel="Contraseña"
                  />
                  <TouchableOpacity
                    onPress={() => setShowPassword(!showPassword)}
                    style={styles.eyeIcon}
                    accessibilityRole="button"
                    accessibilityLabel={showPassword ? 'Ocultar contraseña' : 'Mostrar contraseña'}
                  >
                    <Ionicons 
                      name={showPassword ? "eye-outline" : "eye-off-outline"} 
                      size={20} 
                      color={colors.darkLight} 
                    />
                  </TouchableOpacity>
                </View>

                <TouchableOpacity
                  style={styles.forgotPasswordContainer}
                  onPress={() => Alert.alert('Recuperar acceso', 'Solicita al administrador que restablezca tu contraseña desde el panel web.')}
                >
                  <Text style={styles.forgotPasswordText}>¿Necesitas recuperar tu acceso?</Text>
                </TouchableOpacity>

                <TouchableOpacity 
                  style={[styles.loginButton, loading && styles.loginButtonDisabled]}
                  onPress={handleLogin}
                  disabled={loading}
                  accessibilityRole="button"
                >
                  {loading ? (
                    <ActivityIndicator color={colors.white} />
                  ) : (
                    <Text style={styles.loginButtonText}>Ingresar al Sistema</Text>
                  )}
                </TouchableOpacity>
              </View>
            </Animated.View>
          </ScrollView>
        </TouchableWithoutFeedback>
      </KeyboardAvoidingView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  safeArea: {
    flex: 1,
    backgroundColor: colors.light,
  },
  container: {
    flex: 1,
    backgroundColor: colors.light,
  },
  scrollContainer: {
    flexGrow: 1,
    justifyContent: 'center',
  },
  innerContainer: {
    paddingHorizontal: 22,
    paddingVertical: 28,
    flex: 1,
    justifyContent: 'center',
  },
  headerContainer: {
    alignItems: 'center',
    marginBottom: 30,
  },
  logoContainer: {
    backgroundColor: colors.white,
    padding: 14,
    borderRadius: 26,
    marginBottom: 16,
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.1,
    shadowRadius: 10,
    elevation: 3,
  },
  logo: {
    width: 68,
    height: 68,
    resizeMode: 'contain',
  },
  welcomeText: {
    fontSize: 34,
    fontWeight: '900',
    color: colors.dark,
    marginBottom: 4,
  },
  brandText: {
    maxWidth: 260,
    textAlign: 'center',
    fontSize: 13,
    color: colors.darkLight,
    fontWeight: '600',
    lineHeight: 19,
  },
  formContainer: {
    backgroundColor: colors.white,
    borderRadius: 28,
    padding: 24,
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.08,
    shadowRadius: 20,
    elevation: 5,
  },
  label: {
    fontSize: 12,
    fontWeight: '700',
    color: colors.darkLight,
    marginBottom: 8,
    marginTop: 12,
  },
  inputContainer: {
    backgroundColor: '#FFFCFE',
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 15,
    marginBottom: 8,
    overflow: 'hidden',
    position: 'relative',
    justifyContent: 'center',
  },
  leftIcon: {
    position: 'absolute',
    left: 16,
    zIndex: 1,
  },
  input: {
    paddingVertical: 16,
    paddingLeft: 48,
    paddingRight: 16,
    color: colors.dark,
    fontSize: 16,
    width: '100%',
  },
  inputWithRightIcon: {
    paddingRight: 48,
  },
  eyeIcon: {
    position: 'absolute',
    right: 12,
    zIndex: 1,
    padding: 4,
  },
  forgotPasswordContainer: {
    alignItems: 'flex-end',
    marginBottom: 24,
    marginTop: 4,
  },
  forgotPasswordText: {
    color: colors.coffee,
    fontWeight: '700',
    fontSize: 12,
  },
  loginButton: {
    backgroundColor: colors.coffee,
    padding: 16,
    borderRadius: 15,
    alignItems: 'center',
    minHeight: 54,
    justifyContent: 'center',
    shadowColor: colors.coffee,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.22,
    shadowRadius: 12,
    elevation: 4,
  },
  loginButtonDisabled: { opacity: 0.72 },
  loginButtonText: {
    color: colors.white,
    fontWeight: 'bold',
    fontSize: 16,
  },
});
