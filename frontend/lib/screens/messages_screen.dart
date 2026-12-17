import 'package:flutter/material.dart';

import '../models/models.dart';
import '../services/api_service.dart';
import '../services/ws_service.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/event_detail_dialog.dart';
import '../widgets/user_profile_dialog.dart';

class MessagesScreen extends StatefulWidget {
  final AppState appState;

  const MessagesScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<MessagesScreen> createState() => _MessagesScreenState();
}

class _MessagesScreenState extends State<MessagesScreen> {
  int _channelType = 0; // 0: Event Chats, 1: Direct Messages (DM)

  List<CampusEvent> _myMemberEvents = [];
  final Set<int> _dmEligibleUserIds = {};
  bool _loadingChannels = true;

  int? _activeEventId;
  int? _activeDmUserId;

  final WsService _ws = WsService();
  final List<ChatMessage> _messages = [];
  final TextEditingController _msgCtrl = TextEditingController();
  final TextEditingController _manualUserIdCtrl = TextEditingController();
  final ScrollController _scrollCtrl = ScrollController();

  bool _loadingChat = false;
  bool _wsConnected = false;
  bool _hasOlder = false;
  String? _chatError;

  @override
  void initState() {
    super.initState();
    _initScreen();
  }

  @override
  void didUpdateWidget(covariant MessagesScreen oldWidget) {
    super.didUpdateWidget(oldWidget);
    _consumeNavigationTargets();
  }

  void _consumeNavigationTargets() {
    if (widget.appState.targetDirectChatUserId != null) {
      final uid = widget.appState.targetDirectChatUserId!;
      widget.appState.targetDirectChatUserId = null;
      _dmEligibleUserIds.add(uid);
      _selectDirectUser(uid);
    } else if (widget.appState.targetEventChatId != null) {
      final eid = widget.appState.targetEventChatId!;
      widget.appState.targetEventChatId = null;
      _selectEventRoom(eid);
    }
  }

  Future<void> _initScreen() async {
    await _loadEligibleChannels();
    _consumeNavigationTargets();
  }

  @override
  void dispose() {
    _ws.disconnect();
    _msgCtrl.dispose();
    _manualUserIdCtrl.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadEligibleChannels() async {
    if (!widget.appState.isAuthenticated) return;
    setState(() => _loadingChannels = true);
    try {
      final allEvents = await widget.appState.api.getAllEvents();
      // Backend detail_access == organizer or approved participant!
      final memberEvents =
          allEvents.where((e) => e.detailsVisible).toList();
      _myMemberEvents = memberEvents;

      final myId = widget.appState.currentUser!.id;
      for (final ev in memberEvents) {
        if (ev.organizerId != myId) {
          _dmEligibleUserIds.add(ev.organizerId);
          widget.appState.tryResolveUserProfile(ev.organizerId);
        }
        try {
          final parts = await widget.appState.api
              .getEventParticipants(ev.id, status: 'approved');
          for (final p in parts) {
            if (p.status == 'approved' && p.userId != myId) {
              _dmEligibleUserIds.add(p.userId);
              widget.appState.tryResolveUserProfile(p.userId);
            }
          }
        } catch (_) {}
      }

      if (_activeEventId == null &&
          _activeDmUserId == null &&
          _myMemberEvents.isNotEmpty &&
          widget.appState.targetDirectChatUserId == null) {
        await _selectEventRoom(_myMemberEvents.first.id);
      }
    } catch (_) {}
    if (mounted) setState(() => _loadingChannels = false);
  }

  Future<void> _selectEventRoom(int eventId) async {
    _ws.disconnect();
    setState(() {
      _channelType = 0;
      _activeEventId = eventId;
      _activeDmUserId = null;
      _messages.clear();
      _loadingChat = true;
      _wsConnected = false;
      _chatError = null;
    });

    try {
      final history =
          await widget.appState.api.getEventMessages(eventId, limit: 50);
      _messages
        ..clear()
        ..addAll(history);
      _hasOlder = history.length >= 50;
      for (final m in history) {
        widget.appState.tryResolveUserProfile(m.senderId);
      }
      _scrollToBottom();

      final token = widget.appState.api.token;
      if (token != null) {
        _ws.connect(
          wsUrl:
              '${ApiService.wsBaseUrl}/ws/events/$eventId?token=${Uri.encodeQueryComponent(token)}',
          onMessage: _onIncomingWsMessage,
          onErrorFrame: (d) {
            if (mounted) showAppSnack(context, d, isError: true);
          },
          onStateChange: (c) {
            if (mounted) setState(() => _wsConnected = c);
          },
        );
      }
    } catch (e) {
      _chatError = e.toString();
    }
    if (mounted) setState(() => _loadingChat = false);
  }

  Future<void> _selectDirectUser(int userId) async {
    _ws.disconnect();
    widget.appState.tryResolveUserProfile(userId);
    setState(() {
      _channelType = 1;
      _activeDmUserId = userId;
      _activeEventId = null;
      _messages.clear();
      _loadingChat = true;
      _wsConnected = false;
      _chatError = null;
    });

    try {
      final history =
          await widget.appState.api.getDirectMessages(userId, limit: 50);
      _messages
        ..clear()
        ..addAll(history);
      _hasOlder = history.length >= 50;
      _scrollToBottom();

      final token = widget.appState.api.token;
      if (token != null) {
        _ws.connect(
          wsUrl:
              '${ApiService.wsBaseUrl}/ws/direct/$userId?token=${Uri.encodeQueryComponent(token)}',
          onMessage: _onIncomingWsMessage,
          onErrorFrame: (d) {
            if (mounted) showAppSnack(context, d, isError: true);
          },
          onStateChange: (c) {
            if (mounted) setState(() => _wsConnected = c);
          },
        );
      }
    } catch (e) {
      _chatError = e.toString();
    }
    if (mounted) setState(() => _loadingChat = false);
  }

  void _onIncomingWsMessage(ChatMessage msg) {
    if (!mounted) return;
    if (!_messages.any((m) => m.id == msg.id)) {
      setState(() => _messages.add(msg));
      widget.appState.tryResolveUserProfile(msg.senderId);
      _scrollToBottom();
    }
  }

  Future<void> _loadOlder() async {
    if (_messages.isEmpty) return;
    final oldestId = _messages.first.id;
    try {
      List<ChatMessage> older;
      if (_activeEventId != null) {
        older = await widget.appState.api
            .getEventMessages(_activeEventId!, limit: 50, beforeId: oldestId);
      } else if (_activeDmUserId != null) {
        older = await widget.appState.api
            .getDirectMessages(_activeDmUserId!, limit: 50, beforeId: oldestId);
      } else {
        return;
      }
      if (mounted) {
        setState(() {
          _messages.insertAll(0, older);
          _hasOlder = older.length >= 50;
        });
      }
    } catch (_) {}
  }

  Future<void> _sendMessage() async {
    final text = _msgCtrl.text.trim();
    if (text.isEmpty) return;
    _msgCtrl.clear();

    if (_wsConnected && _ws.sendMessage(text)) {
      return;
    }

    try {
      ChatMessage sent;
      if (_activeEventId != null) {
        sent =
            await widget.appState.api.sendEventMessage(_activeEventId!, text);
      } else if (_activeDmUserId != null) {
        sent = await widget.appState.api
            .sendDirectMessage(_activeDmUserId!, text);
      } else {
        return;
      }
      if (mounted && !_messages.any((m) => m.id == sent.id)) {
        setState(() => _messages.add(sent));
        _scrollToBottom();
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_scrollCtrl.hasClients) {
        _scrollCtrl.animateTo(
          _scrollCtrl.position.maxScrollExtent + 100,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final isWide = MediaQuery.of(context).size.width >= 820;

    return Padding(
      padding: const EdgeInsets.all(20),
      child: Card(
        clipBehavior: Clip.antiAlias,
        child: isWide
            ? Row(
                children: [
                  SizedBox(width: 320, child: _buildSidebar()),
                  const VerticalDivider(width: 1),
                  Expanded(child: _buildChatPane()),
                ],
              )
            : Column(
                children: [
                  SizedBox(height: 230, child: _buildSidebar()),
                  const Divider(height: 1),
                  Expanded(child: _buildChatPane()),
                ],
              ),
      ),
    );
  }

  Widget _buildSidebar() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  const Expanded(
                    child: Text(
                      'Mesajlar & Canlı Sohbet',
                      style: TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Kanalları Yenile',
                    onPressed: _loadEligibleChannels,
                    icon: const Icon(Icons.refresh_rounded, size: 19),
                  ),
                ],
              ),
              const SizedBox(height: 10),
              Container(
                padding: const EdgeInsets.all(3),
                decoration: BoxDecoration(
                  color: AppColors.surfaceAlt,
                  borderRadius: BorderRadius.circular(10),
                ),
                child: Row(
                  children: [
                    _sideTab(0, 'Etkinlik Odaları'),
                    _sideTab(1, 'Direkt Mesaj (DM)'),
                  ],
                ),
              ),
            ],
          ),
        ),
        const Divider(height: 1),
        if (_channelType == 1)
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 10, 12, 6),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    controller: _manualUserIdCtrl,
                    keyboardType: TextInputType.number,
                    onSubmitted: (_) => _openManualDm(),
                    decoration: const InputDecoration(
                      hintText: 'Kullanıcı ID ile DM aç...',
                      isDense: true,
                    ),
                  ),
                ),
                const SizedBox(width: 6),
                IconButton(
                  onPressed: _openManualDm,
                  icon: const Icon(Icons.arrow_forward_rounded,
                      color: AppColors.primary),
                ),
              ],
            ),
          ),
        Expanded(
          child: _loadingChannels
              ? const Center(child: CircularProgressIndicator())
              : _channelType == 0
                  ? _buildEventRoomsList()
                  : _buildDmUsersList(),
        ),
      ],
    );
  }

  void _openManualDm() {
    final id = int.tryParse(_manualUserIdCtrl.text.trim());
    if (id == null || id <= 0) return;
    if (id == widget.appState.currentUser?.id) {
      showAppSnack(context, 'Kendinize mesaj gönderemezsiniz.', isError: true);
      return;
    }
    _manualUserIdCtrl.clear();
    _dmEligibleUserIds.add(id);
    _selectDirectUser(id);
  }

  Widget _sideTab(int idx, String label) {
    final active = _channelType == idx;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() => _channelType = idx),
        borderRadius: BorderRadius.circular(8),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 8),
          decoration: BoxDecoration(
            color: active ? AppColors.surface : Colors.transparent,
            borderRadius: BorderRadius.circular(8),
          ),
          child: Text(
            label,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 12,
              fontWeight: active ? FontWeight.w700 : FontWeight.w500,
              color: active ? AppColors.primary : AppColors.textSecondary,
            ),
          ),
        ),
      ),
    );
  }

  Widget _buildEventRoomsList() {
    if (_myMemberEvents.isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(20),
        child: Center(
          child: Text(
            'Henüz onaylı olduğunuz bir etkinlik sohbet odası yok. Bir etkinliğe katılarak grup sohbetini açabilirsiniz.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 13, color: AppColors.textSecondary),
          ),
        ),
      );
    }

    return ListView.builder(
      itemCount: _myMemberEvents.length,
      itemBuilder: (ctx, i) {
        final ev = _myMemberEvents[i];
        final selected = _activeEventId == ev.id;
        return ListTile(
          selected: selected,
          selectedTileColor: AppColors.primarySoft,
          onTap: () => _selectEventRoom(ev.id),
          leading: CircleAvatar(
            backgroundColor:
                selected ? AppColors.primary : AppColors.surfaceAlt,
            child: Icon(
              CampusCategories.iconFor(ev.category),
              size: 18,
              color: selected ? Colors.white : AppColors.primary,
            ),
          ),
          title: Text(
            ev.title,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
              fontSize: 13.5,
            ),
          ),
          subtitle: Text(
            AppFormatters.formatDateStr(ev.startDate),
            style: const TextStyle(fontSize: 12),
          ),
        );
      },
    );
  }

  Widget _buildDmUsersList() {
    final ids = _dmEligibleUserIds
        .where((id) => !widget.appState.blockedUserIds.contains(id))
        .toList();
    if (ids.isEmpty) {
      return const Padding(
        padding: EdgeInsets.all(20),
        child: Center(
          child: Text(
            'Güvenlik kuralı gereği yalnızca ortak bir etkinlikte onaylı olduğunuz öğrencilerle direkt mesajlaşabilirsiniz.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 12.5, color: AppColors.textSecondary),
          ),
        ),
      );
    }

    return ListView.builder(
      itemCount: ids.length,
      itemBuilder: (ctx, i) {
        final uid = ids[i];
        final selected = _activeDmUserId == uid;
        return ListTile(
          selected: selected,
          selectedTileColor: AppColors.primarySoft,
          onTap: () => _selectDirectUser(uid),
          leading: CircleAvatar(
            backgroundColor:
                selected ? AppColors.primary : AppColors.surfaceAlt,
            child: Text(
              '#$uid',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.bold,
                color: selected ? Colors.white : AppColors.textPrimary,
              ),
            ),
          ),
          title: Text(
            widget.appState.displayNameForUser(uid),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              fontWeight: selected ? FontWeight.w700 : FontWeight.w600,
              fontSize: 13.5,
            ),
          ),
          subtitle: const Text(
            'Ortak etkinlik katılımcısı',
            style: TextStyle(fontSize: 11.5),
          ),
        );
      },
    );
  }

  Widget _buildChatPane() {
    if (_activeEventId == null && _activeDmUserId == null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: const [
            Icon(Icons.forum_outlined, size: 52, color: AppColors.textMuted),
            SizedBox(height: 12),
            Text(
              'Sohbete başlamak için soldan bir oda veya kişi seçin',
              style: TextStyle(color: AppColors.textSecondary, fontSize: 15),
            ),
          ],
        ),
      );
    }

    String title = '';
    if (_activeEventId != null) {
      final match =
          _myMemberEvents.where((e) => e.id == _activeEventId).toList();
      title = match.isNotEmpty
          ? match.first.title
          : 'Etkinlik Sohbeti #$_activeEventId';
    } else if (_activeDmUserId != null) {
      title = widget.appState.displayNameForUser(_activeDmUserId!);
    }

    return Column(
      children: [
        // Chat top bar
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 14),
          color: AppColors.surface,
          child: Row(
            children: [
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: const TextStyle(
                        fontSize: 16,
                        fontWeight: FontWeight.w800,
                      ),
                    ),
                    const SizedBox(height: 3),
                    Row(
                      children: [
                        Container(
                          width: 8,
                          height: 8,
                          decoration: BoxDecoration(
                            shape: BoxShape.circle,
                            color: _wsConnected
                                ? AppColors.success
                                : AppColors.accent,
                          ),
                        ),
                        const SizedBox(width: 6),
                        Text(
                          _wsConnected
                              ? 'Canlı WebSocket Bağlı'
                              : 'HTTP/REST Modu',
                          style: const TextStyle(
                              fontSize: 12, color: AppColors.textSecondary),
                        ),
                      ],
                    ),
                  ],
                ),
              ),
              if (_activeEventId != null)
                OutlinedButton.icon(
                  onPressed: () => EventDetailDialog.show(
                    context,
                    widget.appState,
                    _activeEventId!,
                  ),
                  icon: const Icon(Icons.event_note_outlined, size: 16),
                  label: const Text('Etkinlik Detayı'),
                ),
              if (_activeDmUserId != null)
                OutlinedButton.icon(
                  onPressed: () => UserProfileDialog.show(
                    context,
                    widget.appState,
                    _activeDmUserId!,
                  ),
                  icon: const Icon(Icons.person_outline_rounded, size: 16),
                  label: const Text('Profil'),
                ),
            ],
          ),
        ),
        const Divider(height: 1),

        // Messages area
        Expanded(
          child: _loadingChat
              ? const Center(child: CircularProgressIndicator())
              : _chatError != null
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(24),
                        child: Text(
                          _chatError!,
                          textAlign: TextAlign.center,
                          style: const TextStyle(color: AppColors.danger),
                        ),
                      ),
                    )
                  : _messages.isEmpty
                      ? const Center(
                          child: Text(
                            'Henüz mesaj yok. Sohbeti başlatmak için aşağıdan mesaj gönderin!',
                            style: TextStyle(color: AppColors.textSecondary),
                          ),
                        )
                      : ListView.builder(
                          controller: _scrollCtrl,
                          padding: const EdgeInsets.all(20),
                          itemCount: _messages.length + (_hasOlder ? 1 : 0),
                          itemBuilder: (ctx, idx) {
                            if (_hasOlder && idx == 0) {
                              return Center(
                                child: TextButton(
                                  onPressed: _loadOlder,
                                  child: const Text('Önceki Mesajları Yükle'),
                                ),
                              );
                            }
                            final msg = _messages[idx - (_hasOlder ? 1 : 0)];
                            final isMine = msg.senderId ==
                                widget.appState.currentUser?.id;
                            return Align(
                              alignment: isMine
                                  ? Alignment.centerRight
                                  : Alignment.centerLeft,
                              child: Container(
                                margin: const EdgeInsets.only(bottom: 10),
                                constraints:
                                    const BoxConstraints(maxWidth: 500),
                                padding: const EdgeInsets.symmetric(
                                    horizontal: 14, vertical: 10),
                                decoration: BoxDecoration(
                                  color: isMine
                                      ? AppColors.primary
                                      : AppColors.surfaceAlt,
                                  borderRadius: BorderRadius.circular(14),
                                ),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    if (!isMine && _activeEventId != null)
                                      InkWell(
                                        onTap: () => UserProfileDialog.show(
                                            context,
                                            widget.appState,
                                            msg.senderId),
                                        child: Padding(
                                          padding:
                                              const EdgeInsets.only(bottom: 3),
                                          child: Text(
                                            widget.appState.displayNameForUser(
                                                msg.senderId),
                                            style: const TextStyle(
                                              fontSize: 11.5,
                                              fontWeight: FontWeight.w700,
                                              color: AppColors.primary,
                                            ),
                                          ),
                                        ),
                                      ),
                                    Text(
                                      msg.content,
                                      style: TextStyle(
                                        color: isMine
                                            ? Colors.white
                                            : AppColors.textPrimary,
                                        fontSize: 14,
                                      ),
                                    ),
                                    const SizedBox(height: 3),
                                    Text(
                                      AppFormatters.formatTimeOnly(
                                          msg.createdAt),
                                      style: TextStyle(
                                        fontSize: 10,
                                        color: isMine
                                            ? Colors.white70
                                            : AppColors.textMuted,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
        ),

        const Divider(height: 1),
        Padding(
          padding: const EdgeInsets.all(14),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _msgCtrl,
                  onSubmitted: (_) => _sendMessage(),
                  decoration: const InputDecoration(
                    hintText: 'Mesajınızı yazın (maks. 2000 karakter)...',
                  ),
                ),
              ),
              const SizedBox(width: 10),
              ElevatedButton.icon(
                onPressed: _chatError != null ? null : _sendMessage,
                icon: const Icon(Icons.send_rounded, size: 18),
                label: const Text('Gönder'),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
