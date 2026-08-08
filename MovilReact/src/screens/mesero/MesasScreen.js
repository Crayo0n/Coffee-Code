import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ActivityIndicator,
  FlatList,
  Pressable,
  RefreshControl,
  StyleSheet,
  Text,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { Ionicons } from '@expo/vector-icons';
import { useIsFocused, useNavigation } from '@react-navigation/native';
import { colors } from '../../theme/colors';
import { mesasService } from '../../services/mesasService';
import { pedidosService } from '../../services/pedidosService';
import { getApiErrorMessage } from '../../utils/apiError';
import { isTableBusy } from '../../utils/orders';

const ACTIVE_STATUSES = new Set(['PENDIENTE', 'PREPARANDO', 'LISTO', 'POR_COBRAR']);

export default function MesasScreen() {
  const [mesas, setMesas] = useState([]);
  const [activeOrders, setActiveOrders] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const navigation = useNavigation();
  const isFocused = useIsFocused();

  const fetchMesas = useCallback(async () => {
    setError('');
    try {
      const [mesasData, pedidosData] = await Promise.all([
        mesasService.getMesas(),
        pedidosService.getPedidos(),
      ]);
      setMesas(mesasData);
      setActiveOrders(pedidosData.filter((order) => ACTIVE_STATUSES.has(order.status)));
    } catch (requestError) {
      setError(getApiErrorMessage(requestError, 'No fue posible actualizar el plano de mesas.'));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    if (isFocused) fetchMesas();
  }, [fetchMesas, isFocused]);

  const orderByTable = useMemo(() => {
    const lookup = new Map();
    activeOrders.forEach((order) => lookup.set(order.table_id, order));
    return lookup;
  }, [activeOrders]);

  const occupiedCount = mesas.filter(isTableBusy).length;
  const availableCount = Math.max(mesas.length - occupiedCount, 0);

  const openTable = (table) => {
    const occupied = isTableBusy(table);
    const order = orderByTable.get(table.id);

    if (occupied && order) {
      navigation.navigate('Pedidos', {
        screen: 'DetallePedido',
        params: { id: order.id },
      });
      return;
    }

    if (!occupied) {
      navigation.navigate('Pedidos', {
        screen: 'CrearPedido',
        params: { mesaId: table.id, mesaNumber: table.number },
      });
    }
  };

  const renderMesa = ({ item }) => {
    const occupied = isTableBusy(item);
    const order = orderByTable.get(item.id);

    return (
      <Pressable
        onPress={() => openTable(item)}
        disabled={occupied && !order}
        accessibilityRole="button"
        accessibilityLabel={'Mesa ' + item.number + ', ' + (occupied ? 'ocupada' : 'disponible')}
        style={({ pressed }) => [
          styles.tableCard,
          occupied ? styles.tableCardBusy : styles.tableCardAvailable,
          pressed && styles.tableCardPressed,
        ]}
      >
        <View style={styles.cardTopRow}>
          <View style={[styles.tableIcon, occupied && styles.tableIconBusy]}>
            <Ionicons
              name={occupied ? 'people' : 'restaurant-outline'}
              size={23}
              color={occupied ? colors.white : colors.coffee}
            />
          </View>
          <View style={[styles.statusDot, occupied && styles.statusDotBusy]} />
        </View>

        <Text style={styles.tableLabel}>MESA</Text>
        <Text style={styles.tableNumber}>{item.number}</Text>

        <View style={styles.cardDivider} />
        <Text style={[styles.statusText, occupied && styles.statusTextBusy]}>
          {occupied ? 'En servicio' : 'Disponible'}
        </Text>
        <View style={styles.actionRow}>
          <Text style={styles.actionText}>
            {occupied ? (order ? 'Ver pedido' : 'Sincronizando') : 'Abrir mesa'}
          </Text>
          <Ionicons name="arrow-forward" size={15} color={colors.darkMuted} />
        </View>
      </Pressable>
    );
  };

  return (
    <SafeAreaView style={styles.container} edges={['top']}>
      <View style={styles.header}>
        <View style={styles.headerCopy}>
          <Text style={styles.eyebrow}>SALÓN EN TIEMPO REAL</Text>
          <Text style={styles.title}>Mapa de mesas</Text>
          <Text style={styles.subtitle}>Toca una mesa para abrirla o revisar su pedido.</Text>
        </View>
        <Pressable
          style={styles.refreshButton}
          onPress={() => {
            setRefreshing(true);
            fetchMesas();
          }}
          accessibilityLabel="Actualizar mesas"
        >
          <Ionicons name="refresh" size={21} color={colors.coffee} />
        </Pressable>
      </View>

      <View style={styles.summaryRow}>
        <View style={styles.summaryCard}>
          <View style={[styles.summaryIcon, { backgroundColor: 'rgba(94, 143, 123, 0.14)' }]}>
            <Ionicons name="checkmark" size={17} color={colors.success} />
          </View>
          <View>
            <Text style={styles.summaryValue}>{availableCount}</Text>
            <Text style={styles.summaryLabel}>Disponibles</Text>
          </View>
        </View>
        <View style={styles.summaryCard}>
          <View style={[styles.summaryIcon, { backgroundColor: 'rgba(144, 105, 74, 0.14)' }]}>
            <Ionicons name="cafe" size={17} color={colors.coffee} />
          </View>
          <View>
            <Text style={styles.summaryValue}>{occupiedCount}</Text>
            <Text style={styles.summaryLabel}>Ocupadas</Text>
          </View>
        </View>
      </View>

      {loading && !refreshing ? (
        <View style={styles.centerState}>
          <ActivityIndicator size="large" color={colors.coffee} />
          <Text style={styles.stateText}>Cargando distribución...</Text>
        </View>
      ) : error && mesas.length === 0 ? (
        <View style={styles.centerState}>
          <View style={styles.errorIcon}>
            <Ionicons name="cloud-offline-outline" size={30} color={colors.coffee} />
          </View>
          <Text style={styles.errorTitle}>No pudimos cargar las mesas</Text>
          <Text style={styles.stateText}>{error}</Text>
          <Pressable style={styles.retryButton} onPress={fetchMesas}>
            <Text style={styles.retryText}>Reintentar</Text>
          </Pressable>
        </View>
      ) : (
        <FlatList
          data={mesas}
          keyExtractor={(item) => String(item.id)}
          renderItem={renderMesa}
          numColumns={2}
          columnWrapperStyle={styles.tableRow}
          contentContainerStyle={styles.list}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl refreshing={refreshing} onRefresh={() => {
              setRefreshing(true);
              fetchMesas();
            }} colors={[colors.coffee]} tintColor={colors.coffee} />
          }
          ListEmptyComponent={
            <View style={styles.centerState}>
              <Ionicons name="grid-outline" size={42} color={colors.darkLighter} />
              <Text style={styles.errorTitle}>Aún no hay mesas</Text>
              <Text style={styles.stateText}>Agrégalas desde el panel web de administración.</Text>
            </View>
          }
        />
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.light },
  header: {
    paddingHorizontal: 20,
    paddingTop: 16,
    paddingBottom: 18,
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  headerCopy: { flex: 1, paddingRight: 14 },
  eyebrow: { color: colors.coffee, fontSize: 10, fontWeight: '900', letterSpacing: 1.5 },
  title: { marginTop: 5, color: colors.dark, fontSize: 29, fontWeight: '900', letterSpacing: -0.7 },
  subtitle: { marginTop: 6, color: colors.darkMuted, fontSize: 13, lineHeight: 19 },
  refreshButton: {
    width: 44,
    height: 44,
    borderRadius: 15,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
  },
  summaryRow: { flexDirection: 'row', gap: 10, paddingHorizontal: 20, marginBottom: 18 },
  summaryCard: {
    flex: 1,
    minHeight: 68,
    padding: 12,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    backgroundColor: colors.white,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: colors.border,
  },
  summaryIcon: { width: 34, height: 34, borderRadius: 12, alignItems: 'center', justifyContent: 'center' },
  summaryValue: { color: colors.dark, fontSize: 19, fontWeight: '900' },
  summaryLabel: { color: colors.darkMuted, fontSize: 11, fontWeight: '600' },
  list: { paddingHorizontal: 20, paddingBottom: 112 },
  tableRow: { gap: 12 },
  tableCard: {
    flex: 1,
    minWidth: 0,
    minHeight: 210,
    marginBottom: 12,
    padding: 16,
    borderRadius: 24,
    borderWidth: 1,
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 5 },
    shadowOpacity: 0.05,
    shadowRadius: 12,
    elevation: 2,
  },
  tableCardAvailable: { backgroundColor: colors.white, borderColor: colors.border },
  tableCardBusy: { backgroundColor: '#F8EEE8', borderColor: 'rgba(144, 105, 74, 0.34)' },
  tableCardPressed: { transform: [{ scale: 0.98 }], opacity: 0.88 },
  cardTopRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  tableIcon: { width: 44, height: 44, borderRadius: 15, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.mintLight },
  tableIconBusy: { backgroundColor: colors.coffee },
  statusDot: { width: 10, height: 10, borderRadius: 5, backgroundColor: colors.success },
  statusDotBusy: { backgroundColor: colors.warning },
  tableLabel: { marginTop: 18, color: colors.darkMuted, fontSize: 10, fontWeight: '800', letterSpacing: 1.2 },
  tableNumber: { color: colors.dark, fontSize: 36, fontWeight: '900', lineHeight: 41 },
  cardDivider: { height: 1, backgroundColor: 'rgba(53,39,40,0.08)', marginVertical: 10 },
  statusText: { color: colors.success, fontSize: 12, fontWeight: '800' },
  statusTextBusy: { color: colors.coffeeDark },
  actionRow: { marginTop: 7, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  actionText: { color: colors.darkMuted, fontSize: 11, fontWeight: '600' },
  centerState: { flex: 1, minHeight: 260, paddingHorizontal: 30, alignItems: 'center', justifyContent: 'center' },
  stateText: { marginTop: 10, color: colors.darkMuted, fontSize: 13, lineHeight: 19, textAlign: 'center' },
  errorIcon: { width: 58, height: 58, borderRadius: 20, backgroundColor: colors.mintLight, alignItems: 'center', justifyContent: 'center' },
  errorTitle: { marginTop: 14, color: colors.dark, fontSize: 17, fontWeight: '800', textAlign: 'center' },
  retryButton: { marginTop: 18, backgroundColor: colors.coffee, paddingHorizontal: 20, paddingVertical: 12, borderRadius: 14 },
  retryText: { color: colors.white, fontSize: 13, fontWeight: '800' },
});
