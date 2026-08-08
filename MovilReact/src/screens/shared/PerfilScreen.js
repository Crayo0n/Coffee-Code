import React, { useContext, useEffect, useState } from 'react';
import { ActivityIndicator, Image, View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import * as ImagePicker from 'expo-image-picker';
import { AuthContext } from '../../context/AuthContext';
import { authService } from '../../services/authService';
import { getApiErrorMessage } from '../../utils/apiError';
import { colors } from '../../theme/colors';

export default function PerfilScreen() {
  const { userInfo, logout, updateUser } = useContext(AuthContext);
  const [photo, setPhoto] = useState(userInfo?.photo || null);
  const [savingPhoto, setSavingPhoto] = useState(false);
  const [photoError, setPhotoError] = useState('');

  useEffect(() => {
    setPhoto(userInfo?.photo || null);
  }, [userInfo?.photo]);

  const handleLogout = () => {
    logout();
  };

  const pickProfilePhoto = async () => {
    setPhotoError('');
    const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!permission.granted) {
      setPhotoError('Permite el acceso a tus fotos para elegir una imagen o GIF.');
      return;
    }

    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      allowsEditing: false,
      quality: 1,
      base64: true,
      exif: false,
    });
    if (result.canceled) return;

    const asset = result.assets?.[0];
    if (!asset?.base64) {
      setPhotoError('No se pudo procesar esta imagen. Intenta con otro archivo.');
      return;
    }
    if (asset.fileSize && asset.fileSize > 4 * 1024 * 1024) {
      setPhotoError('La foto o GIF no puede superar 4 MB.');
      return;
    }

    const mimeType = asset.mimeType || (asset.uri?.toLowerCase().includes('.gif') ? 'image/gif' : 'image/jpeg');
    const dataUri = `data:${mimeType};base64,${asset.base64}`;
    const previousPhoto = photo;
    setPhoto(dataUri); // Vista previa inmediata, incluso para GIF animado.
    setSavingPhoto(true);
    try {
      const profile = await authService.updateProfile({ photo: dataUri });
      await updateUser({
        photo: profile.photo,
        nombre: profile.name || userInfo?.nombre,
        rol: String(profile.role || userInfo?.rol || '').toLowerCase(),
        email: profile.email || userInfo?.email,
        status: profile.status || userInfo?.status,
        shift: profile.shift || userInfo?.shift,
      });
    } catch (error) {
      setPhoto(previousPhoto);
      setPhotoError(getApiErrorMessage(error, 'No se pudo actualizar la foto.'));
    } finally {
      setSavingPhoto(false);
    }
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>Mi Perfil</Text>
      </View>

      <View style={styles.content}>
        <View style={styles.profileCard}>
          <TouchableOpacity style={styles.avatarContainer} onPress={pickProfilePhoto} disabled={savingPhoto} activeOpacity={0.86} accessibilityRole="button" accessibilityLabel="Cambiar foto de perfil">
            {photo ? <Image source={{ uri: photo }} style={styles.avatarImage} resizeMode="cover" /> : <Ionicons name="person" size={48} color={colors.white} />}
            <View style={styles.avatarAction}>
              {savingPhoto ? <ActivityIndicator size="small" color={colors.white} /> : <Ionicons name="camera" size={16} color={colors.white} />}
            </View>
          </TouchableOpacity>
          <TouchableOpacity onPress={pickProfilePhoto} disabled={savingPhoto} style={styles.changePhotoButton}>
            <Ionicons name="images-outline" size={16} color={colors.coffee} />
            <Text style={styles.changePhotoText}>{savingPhoto ? 'Guardando foto…' : 'Cambiar foto o GIF'}</Text>
          </TouchableOpacity>
          {!!photoError && <View style={styles.errorBox}><Ionicons name="alert-circle" size={17} color={colors.danger} /><Text style={styles.errorText}>{photoError}</Text></View>}
          
          <Text style={styles.name}>{userInfo?.nombre}</Text>
          <View style={styles.roleBadge}>
            <Text style={styles.roleText}>{userInfo?.rol?.toUpperCase()}</Text>
          </View>
          
          <View style={styles.infoRow}>
            <Ionicons name="mail-outline" size={20} color={colors.darkLight} />
            <Text style={styles.infoText}>{userInfo?.email}</Text>
          </View>
          
          <View style={styles.infoRow}>
            <Ionicons name="checkmark-circle-outline" size={20} color={colors.mint} />
            <Text style={styles.infoText}>Estado: {userInfo?.status}</Text>
          </View>
        </View>

        <TouchableOpacity style={styles.logoutBtn} onPress={handleLogout}>
          <Ionicons name="log-out-outline" size={20} color={colors.danger} style={{ marginRight: 8 }} />
          <Text style={styles.logoutText}>Cerrar Sesión</Text>
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.light },
  header: {
    paddingHorizontal: 24, paddingTop: 20, paddingBottom: 20,
    backgroundColor: 'rgba(252, 247, 251, 0.9)',
    alignItems: 'center',
  },
  title: { fontSize: 20, fontWeight: 'bold', color: colors.dark },
  content: { flex: 1, paddingHorizontal: 24, paddingTop: 24, alignItems: 'center' },
  profileCard: {
    width: '100%',
    backgroundColor: colors.white,
    borderRadius: 24,
    padding: 32,
    alignItems: 'center',
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.05,
    shadowRadius: 20,
    elevation: 5,
    marginBottom: 24,
  },
  avatarContainer: {
    width: 96,
    height: 96,
    borderRadius: 48,
    backgroundColor: colors.coffee,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 16,
    shadowColor: colors.coffee,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.3,
    shadowRadius: 8,
    elevation: 4,
    overflow: 'visible',
  },
  avatarImage: { width: '100%', height: '100%', borderRadius: 48 },
  avatarAction: {
    position: 'absolute', right: -2, bottom: 1, width: 31, height: 31, borderRadius: 16,
    alignItems: 'center', justifyContent: 'center', backgroundColor: colors.coffee,
    borderWidth: 3, borderColor: colors.white,
  },
  changePhotoButton: {
    flexDirection: 'row', alignItems: 'center', gap: 7, marginTop: -7, marginBottom: 15,
    paddingHorizontal: 12, paddingVertical: 8, backgroundColor: colors.coffeeLight, borderRadius: 12,
  },
  changePhotoText: { color: colors.coffee, fontSize: 12, fontWeight: '800' },
  errorBox: {
    width: '100%', flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 14,
    paddingHorizontal: 12, paddingVertical: 10, backgroundColor: colors.dangerLight, borderRadius: 12,
    borderWidth: 1, borderColor: 'rgba(217,83,79,.25)',
  },
  errorText: { flex: 1, color: colors.danger, fontSize: 12, fontWeight: '700', lineHeight: 17 },
  name: { fontSize: 24, fontWeight: 'bold', color: colors.dark, marginBottom: 8 },
  roleBadge: {
    backgroundColor: colors.mint,
    paddingHorizontal: 12,
    paddingVertical: 6,
    borderRadius: 12,
    marginBottom: 24,
  },
  roleText: { color: colors.dark, fontWeight: 'bold', fontSize: 12 },
  infoRow: {
    flexDirection: 'row',
    alignItems: 'center',
    width: '100%',
    paddingVertical: 12,
    borderBottomWidth: 1,
    borderBottomColor: 'rgba(53, 39, 40, 0.05)',
  },
  infoText: {
    fontSize: 16,
    color: colors.dark,
    marginLeft: 12,
  },
  logoutBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    width: '100%',
    backgroundColor: colors.dangerLight,
    paddingVertical: 16,
    borderRadius: 16,
  },
  logoutText: {
    color: colors.danger,
    fontSize: 16,
    fontWeight: 'bold',
  }
});
