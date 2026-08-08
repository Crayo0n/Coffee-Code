import React from 'react';
import { Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { colors } from '../theme/colors';

export default function AppTabBar({ state, descriptors, navigation }) {
  const insets = useSafeAreaInsets();

  return (
    <View
      style={[
        styles.bar,
        { bottom: Math.max(insets.bottom, 10) },
      ]}
    >
      {state.routes.map((route, index) => {
        const options = descriptors[route.key].options;
        const focused = state.index === index;
        const label = options.tabBarLabel || options.title || route.name;
        const iconName = typeof options.tabBarIconName === 'function'
          ? options.tabBarIconName(focused)
          : options.tabBarIconName;

        const onPress = () => {
          const event = navigation.emit({
            type: 'tabPress',
            target: route.key,
            canPreventDefault: true,
          });

          if (!focused && !event.defaultPrevented) {
            navigation.navigate(route.name, route.params);
          }
        };

        return (
          <Pressable
            key={route.key}
            accessibilityRole="tab"
            accessibilityState={focused ? { selected: true } : {}}
            accessibilityLabel={options.tabBarAccessibilityLabel || String(label)}
            onPress={onPress}
            onLongPress={() => navigation.emit({ type: 'tabLongPress', target: route.key })}
            style={({ pressed }) => [styles.item, pressed && styles.itemPressed]}
            hitSlop={4}
          >
            <View style={[styles.iconBubble, focused && styles.iconBubbleFocused]}>
              <Ionicons
                name={iconName || 'ellipse-outline'}
                size={22}
                color={focused ? colors.white : colors.darkMuted}
              />
            </View>
            <Text numberOfLines={1} style={[styles.label, focused && styles.labelFocused]}>
              {label}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    position: 'absolute',
    left: 16,
    right: 16,
    height: 72,
    paddingHorizontal: 8,
    paddingVertical: 7,
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: colors.white,
    borderRadius: 24,
    borderWidth: 1,
    borderColor: colors.border,
    shadowColor: colors.dark,
    shadowOffset: { width: 0, height: 10 },
    shadowOpacity: 0.14,
    shadowRadius: 18,
    elevation: 14,
  },
  item: {
    flex: 1,
    height: 58,
    minWidth: 52,
    alignItems: 'center',
    justifyContent: 'center',
  },
  itemPressed: {
    opacity: Platform.OS === 'ios' ? 0.65 : 0.8,
  },
  iconBubble: {
    width: 36,
    height: 32,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
  },
  iconBubbleFocused: {
    backgroundColor: colors.coffee,
  },
  label: {
    marginTop: 2,
    maxWidth: '100%',
    color: colors.darkMuted,
    fontSize: 10,
    fontWeight: '600',
  },
  labelFocused: {
    color: colors.coffeeDark,
    fontWeight: '800',
  },
});
