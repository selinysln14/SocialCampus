import 'dart:async';
import 'dart:convert';
import 'package:flutter/material.dart';

import '../models/models.dart';
import '../services/api_service.dart';
import '../services/storage_service.dart';

class AppState extends ChangeNotifier {
  final ApiService api = ApiService();

  bool isInitializing = true;
  bool isGuest = false;
  bool apiHealthy = true;

  AppUser? currentUser;
  UserProfile? myProfile;
  bool isAdmin = false;
  int pendingAdminClubsCount = 0;
  int unreadNotificationsCount = 0;

  int selectedNavIndex = 0; // 0: Events, 1: Clubs, 2: Messages, 3: Notifications, 4: Profile, 5: Admin
  int? targetDirectChatUserId;
  int? targetEventChatId;

  final Map<int, Club> clubsById = {};
  final Map<int, String> userNamesById = {};
  final Map<int, UserProfile> publicProfilesById = {};
  final Set<int> _privateOrMissingUserIds = {};

  final Set<int> followingUserIds = {};
  final Set<int> blockedUserIds = {};

  Timer? _pollTimer;

  bool get isAuthenticated => currentUser != null && api.token != null;

  Future<void> initialize() async {
    isInitializing = true;
    notifyListeners();

    _loadKnownUsersFromStorage();
    apiHealthy = await api.checkHealth();

    final savedToken = StorageService.getToken();
    if (savedToken != null && savedToken.isNotEmpty) {
      api.token = savedToken;
      try {
        await _loadSessionData();
        _startPolling();
      } catch (_) {
        api.token = null;
        StorageService.setToken(null);
        currentUser = null;
      }
    }

    await refreshPublicClubsCache();

    isInitializing = false;
    notifyListeners();
  }

  void _loadKnownUsersFromStorage() {
    final raw = StorageService.getKnownUsersRaw();
    if (raw == null || raw.isEmpty) return;
    try {
      final map = jsonDecode(raw) as Map<String, dynamic>;
      map.forEach((k, v) {
        final id = int.tryParse(k);
        if (id != null && v != null) {
          userNamesById[id] = v.toString();
        }
      });
    } catch (_) {}
  }

  void rememberUserName(int userId, String fullName) {
    final trimmed = fullName.trim();
    if (trimmed.isEmpty) return;
    userNamesById[userId] = trimmed;
    try {
      final encodable = <String, String>{};
      userNamesById.forEach((k, v) {
        encodable[k.toString()] = v;
      });
      StorageService.setKnownUsersRaw(jsonEncode(encodable));
    } catch (_) {}
  }

  String displayNameForUser(int userId) {
    if (currentUser != null && currentUser!.id == userId) {
      return '${currentUser!.fullName} (Sen)';
    }
    return userNamesById[userId] ?? 'Öğrenci #$userId';
  }

  Future<UserProfile?> tryResolveUserProfile(int userId) async {
    if (!isAuthenticated) return null;
    if (publicProfilesById.containsKey(userId)) {
      return publicProfilesById[userId];
    }
    if (_privateOrMissingUserIds.contains(userId)) {
      return null;
    }
    try {
      final profile = await api.getUserProfile(userId);
      publicProfilesById[userId] = profile;
      rememberUserName(userId, profile.fullName);
      notifyListeners();
      return profile;
    } catch (_) {
      _privateOrMissingUserIds.add(userId);
      return null;
    }
  }

  Future<void> _loadSessionData() async {
    final me = await api.getMe();
    currentUser = me;
    isGuest = false;
    rememberUserName(me.id, me.fullName);

    try {
      myProfile = await api.getMyProfile();
      rememberUserName(myProfile!.id, myProfile!.fullName);
    } catch (_) {}

    await Future.wait([
      refreshFollowsAndBlocks(),
      refreshUnreadCount(),
      checkAdminAccess(),
      refreshPublicClubsCache(),
    ]);
  }

  Future<void> checkAdminAccess() async {
    if (!isAuthenticated) {
      isAdmin = false;
      pendingAdminClubsCount = 0;
      return;
    }
    try {
      final pending = await api.adminGetClubs(status: 'pending');
      isAdmin = true;
      pendingAdminClubsCount = pending.length;
    } catch (_) {
      isAdmin = false;
      pendingAdminClubsCount = 0;
    }
    notifyListeners();
  }

  Future<void> refreshPublicClubsCache() async {
    try {
      final clubs = await api.getClubs();
      clubsById.clear();
      for (final c in clubs) {
        clubsById[c.id] = c;
      }
      if (isAuthenticated) {
        final myClubs = await api.getMyClubs();
        for (final c in myClubs) {
          clubsById[c.id] = c;
        }
      }
      notifyListeners();
    } catch (_) {}
  }

  Future<void> refreshFollowsAndBlocks() async {
    if (!isAuthenticated) return;
    try {
      final following = await api.getMyFollowingUsers();
      followingUserIds
        ..clear()
        ..addAll(following.map((f) => f.followingId));
    } catch (_) {}

    try {
      final blocks = await api.getBlockedUsers();
      blockedUserIds
        ..clear()
        ..addAll(blocks.map((b) => b.blockedId));
    } catch (_) {}
    notifyListeners();
  }

  Future<void> refreshUnreadCount() async {
    if (!isAuthenticated) return;
    try {
      unreadNotificationsCount = await api.getUnreadNotificationCount();
      if (isAdmin) {
        final pending = await api.adminGetClubs(status: 'pending');
        pendingAdminClubsCount = pending.length;
      }
      notifyListeners();
    } catch (_) {}
  }

  void _startPolling() {
    _pollTimer?.cancel();
    _pollTimer = Timer.periodic(const Duration(seconds: 12), (_) {
      if (isAuthenticated) {
        refreshUnreadCount();
      }
    });
  }

  Future<void> login(String email, String password) async {
    final token = await api.login(email: email, password: password);
    api.token = token;
    StorageService.setToken(token);
    _privateOrMissingUserIds.clear();
    selectedNavIndex = 0;
    await _loadSessionData();
    _startPolling();
    notifyListeners();
  }

  Future<void> registerAndLogin({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
  }) async {
    final user = await api.register(
      firstName: firstName,
      lastName: lastName,
      email: email,
      password: password,
    );
    rememberUserName(user.id, user.fullName);
    await login(email, password);
  }

  Future<void> registerClubAndLogin({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
    required String clubName,
    required String description,
    String? category,
    String? logoUrl,
  }) async {
    await api.registerClubAccount(
      firstName: firstName,
      lastName: lastName,
      email: email,
      password: password,
      clubName: clubName,
      description: description,
      category: category,
      logoUrl: logoUrl,
    );
    await login(email, password);
    selectedNavIndex = 1; // Jump straight to Clubs tab to see pending status
    notifyListeners();
  }

  void enterGuestMode() {
    isGuest = true;
    selectedNavIndex = 0;
    notifyListeners();
  }

  void exitGuestMode() {
    isGuest = false;
    notifyListeners();
  }

  void logout() {
    _pollTimer?.cancel();
    api.token = null;
    StorageService.setToken(null);
    currentUser = null;
    myProfile = null;
    isAdmin = false;
    isGuest = false;
    pendingAdminClubsCount = 0;
    unreadNotificationsCount = 0;
    followingUserIds.clear();
    blockedUserIds.clear();
    publicProfilesById.clear();
    _privateOrMissingUserIds.clear();
    selectedNavIndex = 0;
    targetDirectChatUserId = null;
    targetEventChatId = null;
    notifyListeners();
  }

  Future<void> reloadMyProfile() async {
    if (!isAuthenticated) return;
    myProfile = await api.getMyProfile();
    if (myProfile != null) {
      rememberUserName(myProfile!.id, myProfile!.fullName);
    }
    notifyListeners();
  }

  void setNavIndex(int index) {
    selectedNavIndex = index;
    notifyListeners();
  }

  void openDirectChatWith(int userId) {
    targetDirectChatUserId = userId;
    targetEventChatId = null;
    selectedNavIndex = 2; // Messages tab
    notifyListeners();
  }

  void openEventChatFor(int eventId) {
    targetEventChatId = eventId;
    targetDirectChatUserId = null;
    selectedNavIndex = 2; // Messages tab
    notifyListeners();
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    super.dispose();
  }
}
