import 'dart:convert';
import 'package:http/http.dart' as http;

import '../models/models.dart';
import 'url_resolver_stub.dart'
    if (dart.library.html) 'url_resolver_web.dart';

class ApiException implements Exception {
  final int statusCode;
  final String message;

  ApiException(this.statusCode, this.message);

  @override
  String toString() => message;
}

class ApiService {
  static String get baseUrl => resolveApiBaseUrl();
  static String get wsBaseUrl => resolveWsBaseUrl();

  String? token;

  Map<String, String> _headers({bool auth = true, bool jsonBody = true}) {
    final headers = <String, String>{
      'Accept': 'application/json',
    };
    if (jsonBody) {
      headers['Content-Type'] = 'application/json; charset=utf-8';
    }
    if (auth && token != null && token!.isNotEmpty) {
      headers['Authorization'] = 'Bearer $token';
    }
    return headers;
  }

  Uri _buildUri(String path, [Map<String, dynamic>? query]) {
    final base = Uri.parse('$baseUrl$path');
    if (query == null || query.isEmpty) return base;

    // Support repeated query params like tags=a&tags=b
    final parts = <String>[];
    query.forEach((key, value) {
      if (value == null) return;
      if (value is List) {
        for (final item in value) {
          if (item != null && item.toString().trim().isNotEmpty) {
            parts.add(
              '${Uri.encodeQueryComponent(key)}=${Uri.encodeQueryComponent(item.toString().trim())}',
            );
          }
        }
      } else {
        final str = value.toString();
        if (str.isNotEmpty) {
          parts.add(
            '${Uri.encodeQueryComponent(key)}=${Uri.encodeQueryComponent(str)}',
          );
        }
      }
    });
    if (parts.isEmpty) return base;
    return Uri.parse('$baseUrl$path?${parts.join('&')}');
  }

  dynamic _decodeResponse(http.Response response) {
    final text = utf8.decode(response.bodyBytes);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      if (text.isEmpty) return null;
      return jsonDecode(text);
    }

    String errMsg = 'İstek başarısız oldu (${response.statusCode})';
    if (text.isNotEmpty) {
      try {
        final body = jsonDecode(text);
        if (body is Map<String, dynamic> && body.containsKey('detail')) {
          final detail = body['detail'];
          if (detail is String) {
            errMsg = _translateError(detail);
          } else if (detail is List && detail.isNotEmpty) {
            final messages = <String>[];
            for (final item in detail) {
              if (item is Map && item['msg'] != null) {
                final loc = (item['loc'] is List && (item['loc'] as List).isNotEmpty)
                    ? (item['loc'] as List).last.toString()
                    : '';
                final cleanMsg = item['msg'].toString().replaceFirst('Value error, ', '');
                messages.add(loc.isNotEmpty ? '$loc: ${_translateError(cleanMsg)}' : _translateError(cleanMsg));
              }
            }
            if (messages.isNotEmpty) {
              errMsg = messages.join(' • ');
            }
          }
        }
      } catch (_) {}
    }
    throw ApiException(response.statusCode, errMsg);
  }

  String _translateError(String detail) {
    const map = <String, String>{
      'Only Yeditepe University email addresses are allowed.':
          'Yalnızca @std.yeditepe.edu.tr uzantılı öğrenci e-posta adresleri kabul edilmektedir.',
      'Only Yeditepe University student email addresses (@std.yeditepe.edu.tr) are allowed.':
          'Yalnızca @std.yeditepe.edu.tr uzantılı öğrenci e-posta adresleri kabul edilmektedir.',
      'Email is already registered.': 'Bu e-posta adresi zaten kayıtlı.',
      'Email already registered': 'Bu e-posta adresi zaten kayıtlı.',
      'Invalid email or password': 'E-posta veya şifre hatalı.',
      'Invalid email or password.': 'E-posta veya şifre hatalı.',
      'Could not validate credentials': 'Oturum süresi doldu veya yetkisiz erişim.',
      'Admin privileges required.': 'Bu işlem için yönetici (Admin) yetkisi gereklidir.',
      'Profile not found.': 'Profil bulunamadı veya gizli olarak ayarlanmış.',
      'Event not found': 'Etkinlik bulunamadı.',
      'Club not found.': 'Kulüp bulunamadı.',
      'A club with this name already exists.': 'Bu isimde bir kulüp zaten mevcut.',
      'Event organizer is already part of this event.':
          'Etkinlik organizatörü zaten bu etkinliğin üyesidir.',
      'You have already joined this event.': 'Bu etkinliğe zaten katıldınız.',
      'Your participation request is already pending.':
          'Katılım isteğiniz zaten onay bekliyor.',
      'Your participation request for this event was rejected.':
          'Bu etkinlik için katılım isteğiniz reddedilmiş.',
      'Event has reached maximum capacity.': 'Etkinlik maksimum kontenjana ulaştı.',
      'This event has already ended.': 'Bu etkinlik sona ermiş.',
      'Add your birth date to your profile to join age-restricted events.':
          'Yaş sınırı olan etkinliklere katılmak için profilinize doğum tarihinizi eklemelisiniz.',
      'You do not meet the age requirement for this event.':
          'Bu etkinliğin yaş kriterini karşılamıyorsunuz.',
      'Only approved participants can use this event chat.':
          'Etkinlik sohbetini yalnızca organizatör ve onaylı katılımcılar kullanabilir.',
      'You can only message users who share an event with you.':
          'Yalnızca en az bir ortak etkinlikte onaylı olduğunuz kullanıcılara direkt mesaj gönderebilirsiniz.',
      'You have blocked this user. Unblock them to send messages.':
          'Bu kullanıcıyı engellediniz. Mesaj göndermek için engeli kaldırın.',
      'You have blocked this user.': 'Bu kullanıcıyı engellediniz.',
      'Club must be approved by an admin before creating events.':
          'Kulüp adına etkinlik oluşturabilmek için kulübün admin tarafından onaylanması gerekir.',
      'Only approved clubs can be followed.': 'Yalnızca onaylanmış kulüpler takip edilebilir.',
    };
    return map[detail] ?? detail;
  }

  // -------------------- HEALTH --------------------
  Future<bool> checkHealth() async {
    try {
      final res = await http
          .get(_buildUri('/health'), headers: _headers(auth: false, jsonBody: false))
          .timeout(const Duration(seconds: 4));
      return res.statusCode == 200;
    } catch (_) {
      return false;
    }
  }

  // -------------------- AUTH --------------------
  Future<AppUser> register({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
  }) async {
    final res = await http.post(
      _buildUri('/auth/register'),
      headers: _headers(auth: false),
      body: jsonEncode({
        'first_name': firstName.trim(),
        'last_name': lastName.trim(),
        'email': email.trim(),
        'password': password,
      }),
    );
    return AppUser.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<String> login({
    required String email,
    required String password,
  }) async {
    final res = await http.post(
      _buildUri('/auth/login'),
      headers: _headers(auth: false),
      body: jsonEncode({
        'email': email.trim(),
        'password': password,
      }),
    );
    final data = _decodeResponse(res) as Map<String, dynamic>;
    return data['access_token'] as String;
  }

  Future<AppUser> getMe() async {
    final res = await http.get(
      _buildUri('/auth/me'),
      headers: _headers(jsonBody: false),
    );
    return AppUser.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  // -------------------- PROFILES --------------------
  Future<UserProfile> getMyProfile() async {
    final res = await http.get(
      _buildUri('/users/me/profile'),
      headers: _headers(jsonBody: false),
    );
    return UserProfile.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<UserProfile> updateMyProfile(Map<String, dynamic> payload) async {
    final res = await http.patch(
      _buildUri('/users/me/profile'),
      headers: _headers(),
      body: jsonEncode(payload),
    );
    return UserProfile.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<UserProfile> getUserProfile(int userId) async {
    final res = await http.get(
      _buildUri('/users/$userId/profile'),
      headers: _headers(jsonBody: false),
    );
    return UserProfile.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  // -------------------- EVENTS & FEED --------------------
  Future<List<CampusEvent>> getEventFeed({
    String? q,
    String? category,
    List<String>? tags,
    String? dateFrom,
    String? dateTo,
    String? joinMode,
    bool includePast = false,
    String sort = 'relevance',
    int limit = 50,
    int offset = 0,
  }) async {
    final res = await http.get(
      _buildUri('/events/feed', {
        'q': (q != null && q.trim().isNotEmpty) ? q.trim() : null,
        'category': (category != null && category.trim().isNotEmpty)
            ? category.trim()
            : null,
        'tags': tags,
        'date_from': dateFrom,
        'date_to': dateTo,
        'join_mode': joinMode,
        'include_past': includePast ? 'true' : null,
        'sort': sort,
        'limit': limit,
        'offset': offset,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => CampusEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<CampusEvent>> getAllEvents() async {
    final res = await http.get(
      _buildUri('/events'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => CampusEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<CampusEvent>> searchDiscoveryEvents({
    required String q,
    String? category,
    int limit = 50,
  }) async {
    final res = await http.get(
      _buildUri('/search', {
        'q': q.trim(),
        'category': category,
        'limit': limit,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => CampusEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<CampusEvent> getEvent(int eventId) async {
    final res = await http.get(
      _buildUri('/events/$eventId'),
      headers: _headers(jsonBody: false),
    );
    return CampusEvent.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<CampusEvent> createEvent(Map<String, dynamic> payload) async {
    final res = await http.post(
      _buildUri('/events'),
      headers: _headers(),
      body: jsonEncode(payload),
    );
    return CampusEvent.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<CampusEvent> updateEvent(
      int eventId, Map<String, dynamic> payload) async {
    final res = await http.put(
      _buildUri('/events/$eventId'),
      headers: _headers(),
      body: jsonEncode(payload),
    );
    return CampusEvent.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<void> deleteEvent(int eventId) async {
    final res = await http.delete(
      _buildUri('/events/$eventId'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<EventParticipant> joinEvent(int eventId) async {
    final res = await http.post(
      _buildUri('/events/$eventId/join'),
      headers: _headers(jsonBody: false),
    );
    return EventParticipant.fromJson(
        _decodeResponse(res) as Map<String, dynamic>);
  }

  Future<void> leaveEvent(int eventId) async {
    final res = await http.delete(
      _buildUri('/events/$eventId/leave'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<List<EventParticipant>> getEventParticipants(
    int eventId, {
    String? status,
  }) async {
    final res = await http.get(
      _buildUri('/events/$eventId/participants', {'status': status}),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => EventParticipant.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<EventParticipant> approveParticipant(int eventId, int userId) async {
    final res = await http.post(
      _buildUri('/events/$eventId/participants/$userId/approve'),
      headers: _headers(jsonBody: false),
    );
    return EventParticipant.fromJson(
        _decodeResponse(res) as Map<String, dynamic>);
  }

  Future<EventParticipant> rejectParticipant(int eventId, int userId) async {
    final res = await http.post(
      _buildUri('/events/$eventId/participants/$userId/reject'),
      headers: _headers(jsonBody: false),
    );
    return EventParticipant.fromJson(
        _decodeResponse(res) as Map<String, dynamic>);
  }

  // -------------------- CLUBS --------------------
  Future<Map<String, dynamic>> registerClubAccount({
    required String firstName,
    required String lastName,
    required String email,
    required String password,
    required String clubName,
    required String description,
    String? category,
    String? logoUrl,
  }) async {
    final res = await http.post(
      _buildUri('/clubs/register'),
      headers: _headers(auth: false),
      body: jsonEncode({
        'first_name': firstName.trim(),
        'last_name': lastName.trim(),
        'email': email.trim(),
        'password': password,
        'name': clubName.trim(),
        'description': description.trim(),
        if (category != null && category.trim().isNotEmpty)
          'category': category.trim(),
        if (logoUrl != null && logoUrl.trim().isNotEmpty)
          'logo_url': logoUrl.trim(),
      }),
    );
    return _decodeResponse(res) as Map<String, dynamic>;
  }

  Future<Club> applyForClub({
    required String name,
    required String description,
    String? category,
    String? logoUrl,
  }) async {
    final res = await http.post(
      _buildUri('/clubs'),
      headers: _headers(),
      body: jsonEncode({
        'name': name.trim(),
        'description': description.trim(),
        if (category != null && category.trim().isNotEmpty)
          'category': category.trim(),
        if (logoUrl != null && logoUrl.trim().isNotEmpty)
          'logo_url': logoUrl.trim(),
      }),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<List<Club>> getClubs({
    String? category,
    bool officialOnly = false,
  }) async {
    final res = await http.get(
      _buildUri('/clubs', {
        'category':
            (category != null && category.trim().isNotEmpty) ? category : null,
        'official_only': officialOnly ? 'true' : null,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list.map((e) => Club.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<Club>> getMyClubs() async {
    final res = await http.get(
      _buildUri('/clubs/me'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list.map((e) => Club.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<List<Club>> getFollowedClubs() async {
    final res = await http.get(
      _buildUri('/clubs/following'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list.map((e) => Club.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Club> getClubDetail(int clubId) async {
    final res = await http.get(
      _buildUri('/clubs/$clubId'),
      headers: _headers(jsonBody: false),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<Club> updateClub(int clubId, Map<String, dynamic> payload) async {
    final res = await http.patch(
      _buildUri('/clubs/$clubId'),
      headers: _headers(),
      body: jsonEncode(payload),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<void> followClub(int clubId) async {
    final res = await http.post(
      _buildUri('/clubs/$clubId/follow'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<void> unfollowClub(int clubId) async {
    final res = await http.delete(
      _buildUri('/clubs/$clubId/follow'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<List<ClubFollow>> getClubFollowers(int clubId) async {
    final res = await http.get(
      _buildUri('/clubs/$clubId/followers'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => ClubFollow.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<CampusEvent> createClubEvent(
      int clubId, Map<String, dynamic> payload) async {
    final clean = Map<String, dynamic>.from(payload)..remove('club_id');
    final res = await http.post(
      _buildUri('/clubs/$clubId/events'),
      headers: _headers(),
      body: jsonEncode(clean),
    );
    return CampusEvent.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<List<CampusEvent>> getClubEvents(int clubId) async {
    final res = await http.get(
      _buildUri('/clubs/$clubId/events'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => CampusEvent.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  // -------------------- ADMIN --------------------
  Future<List<Club>> adminGetClubs({String? status}) async {
    final res = await http.get(
      _buildUri('/admin/clubs', {'status': status}),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list.map((e) => Club.fromJson(e as Map<String, dynamic>)).toList();
  }

  Future<Club> adminApproveClub(int clubId,
      {bool grantOfficialBadge = true}) async {
    final res = await http.post(
      _buildUri('/admin/clubs/$clubId/approve'),
      headers: _headers(),
      body: jsonEncode({'grant_official_badge': grantOfficialBadge}),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<Club> adminRejectClub(int clubId) async {
    final res = await http.post(
      _buildUri('/admin/clubs/$clubId/reject'),
      headers: _headers(jsonBody: false),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<Club> adminSetOfficialBadge(int clubId, bool isOfficial) async {
    final res = await http.patch(
      _buildUri('/admin/clubs/$clubId/official'),
      headers: _headers(),
      body: jsonEncode({'is_official': isOfficial}),
    );
    return Club.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  // -------------------- FOLLOWS (USERS) --------------------
  Future<List<UserFollow>> getMyFollowingUsers() async {
    final res = await http.get(
      _buildUri('/users/me/following'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => UserFollow.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<List<UserFollow>> getUserFollowers(int userId) async {
    final res = await http.get(
      _buildUri('/users/$userId/followers'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => UserFollow.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<void> followUser(int userId) async {
    final res = await http.post(
      _buildUri('/users/$userId/follow'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<void> unfollowUser(int userId) async {
    final res = await http.delete(
      _buildUri('/users/$userId/follow'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  // -------------------- MESSAGES --------------------
  Future<List<ChatMessage>> getEventMessages(
    int eventId, {
    int limit = 50,
    int? beforeId,
  }) async {
    final res = await http.get(
      _buildUri('/messages/events/$eventId', {
        'limit': limit,
        'before_id': beforeId,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => ChatMessage.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<ChatMessage> sendEventMessage(int eventId, String content) async {
    final res = await http.post(
      _buildUri('/messages/events/$eventId'),
      headers: _headers(),
      body: jsonEncode({'content': content}),
    );
    return ChatMessage.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  Future<List<ChatMessage>> getDirectMessages(
    int userId, {
    int limit = 50,
    int? beforeId,
  }) async {
    final res = await http.get(
      _buildUri('/messages/direct/$userId', {
        'limit': limit,
        'before_id': beforeId,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => ChatMessage.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<ChatMessage> sendDirectMessage(int userId, String content) async {
    final res = await http.post(
      _buildUri('/messages/direct/$userId'),
      headers: _headers(),
      body: jsonEncode({'content': content}),
    );
    return ChatMessage.fromJson(_decodeResponse(res) as Map<String, dynamic>);
  }

  // -------------------- BLOCKS (GHOST-BLOCK) --------------------
  Future<List<BlockedUser>> getBlockedUsers() async {
    final res = await http.get(
      _buildUri('/blocks'),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => BlockedUser.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<void> blockUser(int userId) async {
    final res = await http.post(
      _buildUri('/blocks/$userId'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  Future<void> unblockUser(int userId) async {
    final res = await http.delete(
      _buildUri('/blocks/$userId'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }

  // -------------------- NOTIFICATIONS --------------------
  Future<List<AppNotification>> getNotifications({
    bool unreadOnly = false,
    int limit = 50,
    int offset = 0,
  }) async {
    final res = await http.get(
      _buildUri('/notifications', {
        'unread_only': unreadOnly ? 'true' : null,
        'limit': limit,
        'offset': offset,
      }),
      headers: _headers(jsonBody: false),
    );
    final list = _decodeResponse(res) as List<dynamic>;
    return list
        .map((e) => AppNotification.fromJson(e as Map<String, dynamic>))
        .toList();
  }

  Future<int> getUnreadNotificationCount() async {
    final res = await http.get(
      _buildUri('/notifications/unread-count'),
      headers: _headers(jsonBody: false),
    );
    final data = _decodeResponse(res) as Map<String, dynamic>;
    return (data['unread_count'] as num?)?.toInt() ?? 0;
  }

  Future<AppNotification> markNotificationRead(int notificationId) async {
    final res = await http.patch(
      _buildUri('/notifications/$notificationId/read'),
      headers: _headers(jsonBody: false),
    );
    return AppNotification.fromJson(
        _decodeResponse(res) as Map<String, dynamic>);
  }

  Future<int> markAllNotificationsRead() async {
    final res = await http.post(
      _buildUri('/notifications/read-all'),
      headers: _headers(jsonBody: false),
    );
    final data = _decodeResponse(res) as Map<String, dynamic>;
    return (data['updated'] as num?)?.toInt() ?? 0;
  }

  Future<void> deleteNotification(int notificationId) async {
    final res = await http.delete(
      _buildUri('/notifications/$notificationId'),
      headers: _headers(jsonBody: false),
    );
    _decodeResponse(res);
  }
}
