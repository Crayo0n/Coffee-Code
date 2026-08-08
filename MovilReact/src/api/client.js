import axios from 'axios';
import * as SecureStore from 'expo-secure-store';
import Constants from 'expo-constants';
import { Platform } from 'react-native';

const configuredUrl = process.env.EXPO_PUBLIC_API_URL?.trim();
const expoHost = Constants.expoConfig?.hostUri?.split(':')[0];
const developmentUrl = expoHost ? 'http://' + expoHost + ':8000' : null;
const emulatorUrl = Platform.OS === 'android'
  ? 'http://10.0.2.2:8000'
  : 'http://127.0.0.1:8000';

export const API_BASE_URL = (configuredUrl || developmentUrl || emulatorUrl).replace(/\/$/, '');

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

client.interceptors.request.use(
  async (config) => {
    const token = await SecureStore.getItemAsync('userToken');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

client.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.code === 'ECONNABORTED') {
      error.userMessage = 'La API tardó demasiado en responder. Intenta nuevamente.';
    } else if (!error.response) {
      error.userMessage = 'No fue posible conectar con la API. Revisa que Docker esté activo y que el celular esté en la misma red.';
    }
    return Promise.reject(error);
  }
);

export default client;
