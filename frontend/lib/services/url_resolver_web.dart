// ignore: avoid_web_libraries_in_flutter
import 'dart:html' as html;

String resolveApiBaseUrl() {
  final loc = html.window.location;
  if (loc.port == '5173') {
    return 'http://127.0.0.1:8000';
  }
  return '${loc.origin}/api';
}

String resolveWsBaseUrl() {
  final loc = html.window.location;
  if (loc.port == '5173') {
    return 'ws://127.0.0.1:8000';
  }
  final scheme = loc.protocol == 'https:' ? 'wss' : 'ws';
  return '$scheme://${loc.host}/api';
}
