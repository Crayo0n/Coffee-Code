import React, { createContext, useState, useEffect } from 'react';
import * as SecureStore from 'expo-secure-store';

export const AuthContext = createContext();

const normalizeUser = (user) => ({
  ...user,
  rol: String(user?.rol || user?.role || '').trim().toLowerCase(),
});

export const AuthProvider = ({ children }) => {
  const [isLoading, setIsLoading] = useState(true);
  const [userToken, setUserToken] = useState(null);
  const [userInfo, setUserInfo] = useState(null);

  const login = async (token, user) => {
    setIsLoading(true);
    try {
      const normalizedUser = normalizeUser(user);
      await SecureStore.setItemAsync('userToken', token);
      await SecureStore.setItemAsync('userInfo', JSON.stringify(normalizedUser));
      setUserToken(token);
      setUserInfo(normalizedUser);
      await new Promise((resolve) => setTimeout(resolve, 900));
    } catch (e) {
      setUserToken(null);
      setUserInfo(null);
      throw e;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      setUserToken(null);
      setUserInfo(null);
      await SecureStore.deleteItemAsync('userToken');
      await SecureStore.deleteItemAsync('userInfo');
    } catch (e) {
      console.log('Error clearing auth data', e);
    }
    finally {
      setIsLoading(false);
    }
  };

  const updateUser = async (changes) => {
    const normalizedUser = normalizeUser({ ...userInfo, ...changes });
    setUserInfo(normalizedUser);
    await SecureStore.setItemAsync('userInfo', JSON.stringify(normalizedUser));
  };

  const restoreSession = async () => {
    setIsLoading(true);
    try {
      const token = await SecureStore.getItemAsync('userToken');
      const user = await SecureStore.getItemAsync('userInfo');
      if (token && user) {
        setUserToken(token);
        setUserInfo(normalizeUser(JSON.parse(user)));
      }
    } catch (e) {
      await SecureStore.deleteItemAsync('userToken');
      await SecureStore.deleteItemAsync('userInfo');
      setUserToken(null);
      setUserInfo(null);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    restoreSession();
  }, []);

  return (
    <AuthContext.Provider value={{ login, logout, updateUser, isLoading, userToken, userInfo }}>
      {children}
    </AuthContext.Provider>
  );
};
