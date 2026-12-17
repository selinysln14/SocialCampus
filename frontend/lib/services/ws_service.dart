import 'dart:convert';
// ignore: avoid_web_libraries_in_flutter
import 'dart:html' as html;

import '../models/models.dart';

class WsService {
  html.WebSocket? _socket;
  bool _disposed = false;

  bool get isConnected =>
      _socket != null && _socket!.readyState == html.WebSocket.OPEN;

  void connect({
    required String wsUrl,
    required void Function(ChatMessage message) onMessage,
    required void Function(String detail) onErrorFrame,
    required void Function(bool connected) onStateChange,
  }) {
    disconnect();
    _disposed = false;

    try {
      final ws = html.WebSocket(wsUrl);
      _socket = ws;

      ws.onOpen.listen((_) {
        if (!_disposed) {
          onStateChange(true);
        }
      });

      ws.onMessage.listen((event) {
        if (_disposed) return;
        try {
          final raw = event.data?.toString() ?? '';
          if (raw.isEmpty) return;
          final decoded = jsonDecode(raw);
          if (decoded is Map<String, dynamic>) {
            final type = decoded['type']?.toString() ?? '';
            if (type == 'event_message' || type == 'direct_message') {
              final msgMap = decoded['message'];
              if (msgMap is Map<String, dynamic>) {
                onMessage(ChatMessage.fromJson(msgMap));
              }
            } else if (type == 'error') {
              onErrorFrame(
                decoded['detail']?.toString() ?? 'Mesaj gönderilemedi.',
              );
            }
          }
        } catch (_) {}
      });

      ws.onClose.listen((_) {
        if (!_disposed) {
          onStateChange(false);
        }
      });

      ws.onError.listen((_) {
        if (!_disposed) {
          onStateChange(false);
        }
      });
    } catch (_) {
      onStateChange(false);
    }
  }

  bool sendMessage(String content) {
    if (!isConnected) return false;
    try {
      _socket!.sendString(jsonEncode({'content': content}));
      return true;
    } catch (_) {
      return false;
    }
  }

  void disconnect() {
    _disposed = true;
    try {
      _socket?.close();
    } catch (_) {}
    _socket = null;
  }
}
