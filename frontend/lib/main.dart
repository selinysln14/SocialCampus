import 'package:flutter/material.dart';

import 'screens/admin_screen.dart';
import 'screens/auth_screen.dart';
import 'screens/clubs_screen.dart';
import 'screens/events_screen.dart';
import 'screens/messages_screen.dart';
import 'screens/notifications_screen.dart';
import 'screens/profile_screen.dart';
import 'state/app_state.dart';
import 'theme/app_theme.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const SocialCampusApp());
}

class SocialCampusApp extends StatefulWidget {
  const SocialCampusApp({Key? key}) : super(key: key);

  @override
  State<SocialCampusApp> createState() => _SocialCampusAppState();
}

class _SocialCampusAppState extends State<SocialCampusApp> {
  final AppState _appState = AppState();

  @override
  void initState() {
    super.initState();
    _appState.initialize();
  }

  @override
  void dispose() {
    _appState.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return AnimatedBuilder(
      animation: _appState,
      builder: (context, _) {
        return MaterialApp(
          title: 'SocialCampus — Yeditepe Üniversitesi',
          debugShowCheckedModeBanner: false,
          theme: AppTheme.lightTheme,
          home: _buildHome(),
        );
      },
    );
  }

  Widget _buildHome() {
    if (_appState.isInitializing) {
      return Scaffold(
        backgroundColor: AppColors.bg,
        body: Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: const [
              CircularProgressIndicator(color: AppColors.primary),
              SizedBox(height: 16),
              Text(
                'SocialCampus Yükleniyor...',
                style: TextStyle(
                  fontSize: 16,
                  fontWeight: FontWeight.w700,
                  color: AppColors.textPrimary,
                ),
              ),
            ],
          ),
        ),
      );
    }

    if (!_appState.isAuthenticated && !_appState.isGuest) {
      return AuthScreen(appState: _appState);
    }

    return MainShell(appState: _appState);
  }
}

class _NavItem {
  final int id;
  final String label;
  final IconData icon;
  final IconData activeIcon;
  final int badge;

  const _NavItem({
    required this.id,
    required this.label,
    required this.icon,
    required this.activeIcon,
    this.badge = 0,
  });
}

class MainShell extends StatelessWidget {
  final AppState appState;

  const MainShell({Key? key, required this.appState}) : super(key: key);

  List<_NavItem> _buildNavItems() {
    final items = <_NavItem>[
      const _NavItem(
        id: 0,
        label: 'Etkinlikler',
        icon: Icons.explore_outlined,
        activeIcon: Icons.explore_rounded,
      ),
      const _NavItem(
        id: 1,
        label: 'Kulüpler',
        icon: Icons.groups_outlined,
        activeIcon: Icons.groups_rounded,
      ),
    ];

    if (appState.isAuthenticated) {
      items.addAll([
        const _NavItem(
          id: 2,
          label: 'Mesajlar',
          icon: Icons.forum_outlined,
          activeIcon: Icons.forum_rounded,
        ),
        _NavItem(
          id: 3,
          label: 'Bildirimler',
          icon: Icons.notifications_outlined,
          activeIcon: Icons.notifications_rounded,
          badge: appState.unreadNotificationsCount,
        ),
        const _NavItem(
          id: 4,
          label: 'Profilim',
          icon: Icons.person_outline_rounded,
          activeIcon: Icons.person_rounded,
        ),
      ]);
      if (appState.isAdmin) {
        items.add(
          _NavItem(
            id: 5,
            label: 'Admin Paneli',
            icon: Icons.admin_panel_settings_outlined,
            activeIcon: Icons.admin_panel_settings_rounded,
            badge: appState.pendingAdminClubsCount,
          ),
        );
      }
    }
    return items;
  }

  Widget _buildActivePage(int navId) {
    switch (navId) {
      case 0:
        return EventsScreen(appState: appState);
      case 1:
        return ClubsScreen(appState: appState);
      case 2:
        return MessagesScreen(appState: appState);
      case 3:
        return NotificationsScreen(appState: appState);
      case 4:
        return ProfileScreen(appState: appState);
      case 5:
        return AdminScreen(appState: appState);
      default:
        return EventsScreen(appState: appState);
    }
  }

  @override
  Widget build(BuildContext context) {
    final navItems = _buildNavItems();
    final validIds = navItems.map((e) => e.id).toSet();
    final currentId = validIds.contains(appState.selectedNavIndex)
        ? appState.selectedNavIndex
        : 0;
    final isWide = MediaQuery.of(context).size.width >= 900;

    return Scaffold(
      appBar: PreferredSize(
        preferredSize: const Size.fromHeight(64),
        child: Container(
          decoration: const BoxDecoration(
            color: AppColors.surface,
            border: Border(bottom: BorderSide(color: AppColors.border)),
          ),
          padding: const EdgeInsets.symmetric(horizontal: 20),
          child: SafeArea(
            child: Row(
              children: [
                InkWell(
                  onTap: () => appState.setNavIndex(0),
                  borderRadius: BorderRadius.circular(10),
                  child: Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(8),
                        decoration: BoxDecoration(
                          color: AppColors.primary,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: const Icon(Icons.school_rounded,
                            color: Colors.white, size: 20),
                      ),
                      const SizedBox(width: 10),
                      const Text(
                        'SocialCampus',
                        style: TextStyle(
                          fontSize: 19,
                          fontWeight: FontWeight.w900,
                          color: AppColors.textPrimary,
                          letterSpacing: -0.4,
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(width: 12),
                if (isWide)
                  StatusBadge(
                    label: appState.apiHealthy ? 'API Aktif' : 'API Kontrol',
                    bgColor: appState.apiHealthy
                        ? AppColors.successSoft
                        : AppColors.accentSoft,
                    textColor: appState.apiHealthy
                        ? AppColors.success
                        : const Color(0xFFB45309),
                    icon: Icons.circle,
                  ),
                const Spacer(),
                if (appState.isAuthenticated) ...[
                  IconButton(
                    tooltip: 'Bildirimler',
                    onPressed: () => appState.setNavIndex(3),
                    icon: Stack(
                      clipBehavior: Clip.none,
                      children: [
                        const Icon(Icons.notifications_outlined,
                            color: AppColors.textPrimary),
                        if (appState.unreadNotificationsCount > 0)
                          Positioned(
                            right: -5,
                            top: -4,
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                  horizontal: 5, vertical: 1),
                              decoration: BoxDecoration(
                                color: AppColors.danger,
                                borderRadius: BorderRadius.circular(999),
                              ),
                              child: Text(
                                '${appState.unreadNotificationsCount}',
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontSize: 10,
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                            ),
                          ),
                      ],
                    ),
                  ),
                  const SizedBox(width: 8),
                  InkWell(
                    onTap: () => appState.setNavIndex(4),
                    borderRadius: BorderRadius.circular(999),
                    child: Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 10, vertical: 6),
                      decoration: BoxDecoration(
                        color: AppColors.surfaceAlt,
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Row(
                        children: [
                          CircleAvatar(
                            radius: 13,
                            backgroundColor: AppColors.primary,
                            child: Text(
                              appState.currentUser!.initials,
                              style: const TextStyle(
                                fontSize: 11,
                                color: Colors.white,
                                fontWeight: FontWeight.bold,
                              ),
                            ),
                          ),
                          if (isWide) ...[
                            const SizedBox(width: 8),
                            Text(
                              appState.currentUser!.fullName,
                              style: const TextStyle(
                                fontWeight: FontWeight.w700,
                                fontSize: 13,
                              ),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(width: 8),
                  IconButton(
                    tooltip: 'Çıkış Yap',
                    onPressed: appState.logout,
                    icon: const Icon(Icons.logout_rounded,
                        color: AppColors.textSecondary, size: 20),
                  ),
                ] else ...[
                  ElevatedButton.icon(
                    onPressed: appState.exitGuestMode,
                    icon: const Icon(Icons.login_rounded, size: 17),
                    label: const Text('Giriş Yap / Kayıt Ol'),
                  ),
                ],
              ],
            ),
          ),
        ),
      ),
      body: Row(
        children: [
          if (isWide)
            Container(
              width: 240,
              decoration: const BoxDecoration(
                color: AppColors.surface,
                border: Border(right: BorderSide(color: AppColors.border)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const SizedBox(height: 16),
                  ...navItems.map((item) {
                    final selected = item.id == currentId;
                    return Padding(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 12, vertical: 3),
                      child: InkWell(
                        onTap: () => appState.setNavIndex(item.id),
                        borderRadius: BorderRadius.circular(12),
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                              horizontal: 14, vertical: 12),
                          decoration: BoxDecoration(
                            color: selected
                                ? AppColors.primarySoft
                                : Colors.transparent,
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Row(
                            children: [
                              Icon(
                                selected ? item.activeIcon : item.icon,
                                size: 21,
                                color: selected
                                    ? AppColors.primary
                                    : AppColors.textSecondary,
                              ),
                              const SizedBox(width: 12),
                              Expanded(
                                child: Text(
                                  item.label,
                                  style: TextStyle(
                                    fontSize: 14,
                                    fontWeight: selected
                                        ? FontWeight.w700
                                        : FontWeight.w600,
                                    color: selected
                                        ? AppColors.primary
                                        : AppColors.textSecondary,
                                  ),
                                ),
                              ),
                              if (item.badge > 0)
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                      horizontal: 7, vertical: 2),
                                  decoration: BoxDecoration(
                                    color: AppColors.danger,
                                    borderRadius: BorderRadius.circular(999),
                                  ),
                                  child: Text(
                                    '${item.badge}',
                                    style: const TextStyle(
                                      color: Colors.white,
                                      fontSize: 11,
                                      fontWeight: FontWeight.bold,
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ),
                    );
                  }),
                  const Spacer(),
                  Padding(
                    padding: const EdgeInsets.all(16),
                    child: Container(
                      padding: const EdgeInsets.all(14),
                      decoration: BoxDecoration(
                        color: AppColors.surfaceAlt,
                        borderRadius: BorderRadius.circular(14),
                      ),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: const [
                          Text(
                            'Yeditepe Kampüs Ağı',
                            style: TextStyle(
                              fontWeight: FontWeight.w700,
                              fontSize: 12.5,
                              color: AppColors.textPrimary,
                            ),
                          ),
                          SizedBox(height: 4),
                          Text(
                            'Yalnızca @std.yeditepe.edu.tr öğrencilerine özel güvenli kampüs sosyal platformu.',
                            style: TextStyle(
                              fontSize: 11.5,
                              color: AppColors.textSecondary,
                              height: 1.35,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
            ),
          Expanded(
            child: Center(
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1280),
                child: _buildActivePage(currentId),
              ),
            ),
          ),
        ],
      ),
      bottomNavigationBar: isWide
          ? null
          : BottomNavigationBar(
              currentIndex:
                  navItems.indexWhere((x) => x.id == currentId).clamp(0, navItems.length - 1),
              type: BottomNavigationBarType.fixed,
              selectedItemColor: AppColors.primary,
              unselectedItemColor: AppColors.textSecondary,
              onTap: (idx) => appState.setNavIndex(navItems[idx].id),
              items: navItems
                  .map(
                    (item) => BottomNavigationBarItem(
                      icon: Icon(item.icon),
                      activeIcon: Icon(item.activeIcon),
                      label: item.label,
                    ),
                  )
                  .toList(),
            ),
    );
  }
}
