// ignore: avoid_web_libraries_in_flutter
import 'dart:html' as html;

class StorageService {
  static const String _tokenKey = 'socialcampus_jwt_token';
  static const String _knownUsersKey = 'socialcampus_known_users';

  static String? getToken() {
    try {
      return html.window.localStorage[_tokenKey];
    } catch (_) {
      return null;
    }
  }

  static void setToken(String? token) {
    try {
      if (token == null || token.isEmpty) {
        html.window.localStorage.remove(_tokenKey);
      } else {
        html.window.localStorage[_tokenKey] = token;
      }
    } catch (_) {}
  }

  static String? getKnownUsersRaw() {
    try {
      return html.window.localStorage[_knownUsersKey];
    } catch (_) {
      return null;
    }
  }

  static void setKnownUsersRaw(String jsonStr) {
    try {
      html.window.localStorage[_knownUsersKey] = jsonStr;
    } catch (_) {}
  }
}
