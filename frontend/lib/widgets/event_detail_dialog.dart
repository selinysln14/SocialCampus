import 'package:flutter/material.dart';

import '../models/models.dart';
import '../services/api_service.dart';
import '../services/ws_service.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import 'event_form_dialog.dart';
import 'user_profile_dialog.dart';

class EventDetailDialog extends StatefulWidget {
  final AppState appState;
  final int eventId;
  final CampusEvent? initialEvent;

  const EventDetailDialog({
    Key? key,
    required this.appState,
    required this.eventId,
    this.initialEvent,
  }) : super(key: key);

  static Future<bool?> show(
    BuildContext context,
    AppState appState,
    int eventId, {
    CampusEvent? initialEvent,
  }) {
    return showDialog<bool>(
      context: context,
      builder: (_) => EventDetailDialog(
        appState: appState,
        eventId: eventId,
        initialEvent: initialEvent,
      ),
    );
  }

  @override
  State<EventDetailDialog> createState() => _EventDetailDialogState();
}

class _EventDetailDialogState extends State<EventDetailDialog>
    with SingleTickerProviderStateMixin {
  late TabController _tabController;

  CampusEvent? _event;
  bool _loading = true;
  bool _mutating = false;
  bool _changed = false;

  List<EventParticipant> _participants = [];
  String? _participantFilter; // null (all), 'pending', 'approved', 'rejected'
  String? _myParticipationStatus; // 'pending' | 'approved' | 'rejected' | null
  bool _needsBirthDateRedirect = false;

  // Live Event Chat state
  final WsService _ws = WsService();
  final List<ChatMessage> _messages = [];
  final TextEditingController _chatCtrl = TextEditingController();
  final ScrollController _chatScrollCtrl = ScrollController();
  bool _wsConnected = false;
  bool _chatLoading = false;
  bool _hasOlderMessages = false;

  bool get _isOrganizer =>
      _event != null &&
      widget.appState.currentUser != null &&
      _event!.organizerId == widget.appState.currentUser!.id;

  bool get _canAccessChat =>
      widget.appState.isAuthenticated &&
      (_isOrganizer || _myParticipationStatus == 'approved');

  @override
  void initState() {
    super.initState();
    _event = widget.initialEvent;
    _tabController = TabController(length: 2, vsync: this);
    _loadAll();
  }

  @override
  void dispose() {
    _ws.disconnect();
    _tabController.dispose();
    _chatCtrl.dispose();
    _chatScrollCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadAll() async {
    setState(() => _loading = true);
    try {
      final ev = await widget.appState.api.getEvent(widget.eventId);
      _event = ev;
      widget.appState.tryResolveUserProfile(ev.organizerId);

      if (widget.appState.isAuthenticated) {
        await _loadParticipants();
      }
      if (_canAccessChat) {
        await _initEventChat();
      } else {
        _ws.disconnect();
        _wsConnected = false;
      }
    } catch (e) {
      if (mounted) {
        showAppSnack(context, e.toString(), isError: true);
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _loadParticipants() async {
    if (!widget.appState.isAuthenticated || _event == null) return;
    try {
      final allList = await widget.appState.api.getEventParticipants(
        _event!.id,
        status: _isOrganizer ? _participantFilter : null,
      );
      _participants = allList;

      // Determine current user's status
      final myId = widget.appState.currentUser!.id;
      if (_isOrganizer) {
        _myParticipationStatus = 'approved';
      } else {
        final mine = allList.where((p) => p.userId == myId).toList();
        if (mine.isNotEmpty) {
          _myParticipationStatus = mine.first.status;
        } else if (_event!.detailsVisible) {
          _myParticipationStatus = 'approved';
        }
      }

      for (final p in allList) {
        widget.appState.tryResolveUserProfile(p.userId);
      }
      if (mounted) setState(() {});
    } catch (_) {}
  }

  Future<void> _initEventChat() async {
    if (_event == null || !widget.appState.isAuthenticated) return;
    setState(() => _chatLoading = true);
    try {
      final history =
          await widget.appState.api.getEventMessages(_event!.id, limit: 50);
      _messages
        ..clear()
        ..addAll(history);
      _hasOlderMessages = history.length >= 50;
      for (final m in history) {
        widget.appState.tryResolveUserProfile(m.senderId);
      }
      _scrollToBottom();

      final token = widget.appState.api.token;
      if (token != null) {
        _ws.connect(
          wsUrl:
              '${ApiService.wsBaseUrl}/ws/events/${_event!.id}?token=${Uri.encodeQueryComponent(token)}',
          onMessage: (msg) {
            if (!mounted) return;
            if (!_messages.any((m) => m.id == msg.id)) {
              setState(() => _messages.add(msg));
              widget.appState.tryResolveUserProfile(msg.senderId);
              _scrollToBottom();
            }
          },
          onErrorFrame: (detail) {
            if (mounted) showAppSnack(context, detail, isError: true);
          },
          onStateChange: (connected) {
            if (mounted) setState(() => _wsConnected = connected);
          },
        );
      }
    } catch (_) {}
    if (mounted) setState(() => _chatLoading = false);
  }

  Future<void> _loadOlderMessages() async {
    if (_messages.isEmpty || _event == null) return;
    final oldestId = _messages.first.id;
    try {
      final older = await widget.appState.api.getEventMessages(
        _event!.id,
        limit: 50,
        beforeId: oldestId,
      );
      if (mounted) {
        setState(() {
          _messages.insertAll(0, older);
          _hasOlderMessages = older.length >= 50;
        });
      }
    } catch (_) {}
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (_chatScrollCtrl.hasClients) {
        _chatScrollCtrl.animateTo(
          _chatScrollCtrl.position.maxScrollExtent + 80,
          duration: const Duration(milliseconds: 220),
          curve: Curves.easeOut,
        );
      }
    });
  }

  Future<void> _sendChatMessage() async {
    final text = _chatCtrl.text.trim();
    if (text.isEmpty || _event == null) return;
    _chatCtrl.clear();

    if (_wsConnected && _ws.sendMessage(text)) {
      return;
    }

    try {
      final sent =
          await widget.appState.api.sendEventMessage(_event!.id, text);
      if (mounted && !_messages.any((m) => m.id == sent.id)) {
        setState(() => _messages.add(sent));
        _scrollToBottom();
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _handleJoin() async {
    if (!widget.appState.isAuthenticated) {
      Navigator.of(context).pop();
      widget.appState.exitGuestMode();
      return;
    }
    setState(() {
      _mutating = true;
      _needsBirthDateRedirect = false;
    });
    try {
      final part = await widget.appState.api.joinEvent(widget.eventId);
      _myParticipationStatus = part.status;
      _changed = true;
      if (mounted) {
        showAppSnack(
          context,
          part.status == 'approved'
              ? 'Etkinliğe katıldınız! Gizli konum, saat ve grup sohbeti açıldı.'
              : 'Katılım isteğiniz organizatöre iletildi (Onay bekliyor).',
        );
      }
      await _loadAll();
    } on ApiException catch (e) {
      if (e.message.contains('doğum tarihinizi')) {
        setState(() => _needsBirthDateRedirect = true);
      }
      if (e.message.contains('onay bekliyor')) {
        setState(() => _myParticipationStatus = 'pending');
      } else if (e.message.contains('reddedilmiş')) {
        setState(() => _myParticipationStatus = 'rejected');
      }
      if (mounted) showAppSnack(context, e.message, isError: true);
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _mutating = false);
    }
  }

  Future<void> _handleLeave() async {
    setState(() => _mutating = true);
    try {
      await widget.appState.api.leaveEvent(widget.eventId);
      _myParticipationStatus = null;
      _changed = true;
      _ws.disconnect();
      if (mounted) {
        showAppSnack(context, 'Etkinlikten ayrıldınız.');
      }
      await _loadAll();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _mutating = false);
    }
  }

  Future<void> _reviewParticipant(int userId, bool approve) async {
    if (_event == null) return;
    try {
      if (approve) {
        await widget.appState.api.approveParticipant(_event!.id, userId);
        if (mounted) showAppSnack(context, 'Katılım isteği onaylandı.');
      } else {
        await widget.appState.api.rejectParticipant(_event!.id, userId);
        if (mounted) showAppSnack(context, 'Katılım isteği reddedildi.');
      }
      _changed = true;
      await _loadParticipants();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _handleEdit() async {
    if (_event == null) return;
    final updated = await EventFormDialog.show(
      context,
      widget.appState,
      existingEvent: _event,
    );
    if (updated != null) {
      _changed = true;
      await _loadAll();
      if (mounted) showAppSnack(context, 'Etkinlik güncellendi.');
    }
  }

  Future<void> _handleDelete() async {
    if (_event == null) return;
    final confirm = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Etkinliği Sil'),
        content: const Text(
            'Bu etkinliği kalıcı olarak silmek istediğinize emin misiniz?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Vazgeç'),
          ),
          ElevatedButton(
            style: ElevatedButton.styleFrom(backgroundColor: AppColors.danger),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Evet, Sil'),
          ),
        ],
      ),
    );
    if (confirm != true) return;

    setState(() => _mutating = true);
    try {
      await widget.appState.api.deleteEvent(_event!.id);
      if (mounted) {
        showAppSnack(context, 'Etkinlik silindi.');
        Navigator.of(context).pop(true);
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _mutating = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ev = _event;
    final club =
        ev?.clubId != null ? widget.appState.clubsById[ev!.clubId!] : null;

    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 780, maxHeight: 760),
        child: _loading && ev == null
            ? const SizedBox(
                height: 300,
                child: Center(child: CircularProgressIndicator()),
              )
            : ev == null
                ? Padding(
                    padding: const EdgeInsets.all(32),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Icon(Icons.event_busy_rounded,
                            size: 48, color: AppColors.textMuted),
                        const SizedBox(height: 12),
                        const Text('Etkinlik bulunamadı veya erişime kapalı.'),
                        const SizedBox(height: 16),
                        OutlinedButton(
                          onPressed: () => Navigator.of(context).pop(_changed),
                          child: const Text('Kapat'),
                        ),
                      ],
                    ),
                  )
                : Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      // Header
                      Padding(
                        padding: const EdgeInsets.fromLTRB(24, 20, 16, 12),
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Container(
                              padding: const EdgeInsets.all(12),
                              decoration: BoxDecoration(
                                color: AppColors.primarySoft,
                                borderRadius: BorderRadius.circular(14),
                              ),
                              child: Icon(
                                CampusCategories.iconFor(ev.category),
                                color: AppColors.primary,
                                size: 26,
                              ),
                            ),
                            const SizedBox(width: 14),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Wrap(
                                    spacing: 8,
                                    runSpacing: 6,
                                    crossAxisAlignment:
                                        WrapCrossAlignment.center,
                                    children: [
                                      StatusBadge(
                                        label: ev.category,
                                        bgColor: AppColors.primarySoft,
                                        textColor: AppColors.primary,
                                      ),
                                      StatusBadge(
                                        label: ev.isOpenJoin
                                            ? 'Açık Katılım'
                                            : 'Onay Gerektirir',
                                        bgColor: ev.isOpenJoin
                                            ? AppColors.successSoft
                                            : AppColors.accentSoft,
                                        textColor: ev.isOpenJoin
                                            ? AppColors.success
                                            : const Color(0xFFB45309),
                                        icon: ev.isOpenJoin
                                            ? Icons.bolt_rounded
                                            : Icons.approval_rounded,
                                      ),
                                      if (club != null) ...[
                                        StatusBadge(
                                          label: club.name,
                                          bgColor: AppColors.purpleSoft,
                                          textColor: AppColors.purple,
                                          icon: Icons.groups_rounded,
                                        ),
                                        if (club.isOfficial)
                                          const OfficialClubBadge(),
                                      ],
                                    ],
                                  ),
                                  const SizedBox(height: 8),
                                  Text(
                                    ev.title,
                                    style: const TextStyle(
                                      fontSize: 20,
                                      fontWeight: FontWeight.w800,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                            if (_isOrganizer) ...[
                              IconButton(
                                tooltip: 'Düzenle',
                                onPressed: _mutating ? null : _handleEdit,
                                icon: const Icon(Icons.edit_outlined,
                                    color: AppColors.primary),
                              ),
                              IconButton(
                                tooltip: 'Sil',
                                onPressed: _mutating ? null : _handleDelete,
                                icon: const Icon(Icons.delete_outline_rounded,
                                    color: AppColors.danger),
                              ),
                            ],
                            IconButton(
                              onPressed: () =>
                                  Navigator.of(context).pop(_changed),
                              icon: const Icon(Icons.close_rounded),
                            ),
                          ],
                        ),
                      ),
                      TabBar(
                        controller: _tabController,
                        labelColor: AppColors.primary,
                        unselectedLabelColor: AppColors.textSecondary,
                        indicatorColor: AppColors.primary,
                        tabs: [
                          const Tab(
                            icon: Icon(Icons.info_outline_rounded, size: 18),
                            text: 'Detaylar & Katılımcılar',
                          ),
                          Tab(
                            icon: Icon(
                              _canAccessChat
                                  ? Icons.forum_outlined
                                  : Icons.lock_outline_rounded,
                              size: 18,
                            ),
                            text: 'Canlı Etkinlik Sohbeti',
                          ),
                        ],
                      ),
                      const Divider(height: 1),
                      Expanded(
                        child: TabBarView(
                          controller: _tabController,
                          children: [
                            _buildDetailsAndParticipantsTab(ev),
                            _buildChatTab(ev),
                          ],
                        ),
                      ),
                    ],
                  ),
      ),
    );
  }

  Widget _buildDetailsAndParticipantsTab(CampusEvent ev) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Action Bar (Join / Leave / Status)
          _buildParticipationActionCard(ev),
          if (_needsBirthDateRedirect) ...[
            const SizedBox(height: 12),
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppColors.accentSoft,
                borderRadius: BorderRadius.circular(12),
              ),
              child: Row(
                children: [
                  const Icon(Icons.cake_outlined, color: Color(0xFFB45309)),
                  const SizedBox(width: 10),
                  const Expanded(
                    child: Text(
                      'Yaş kısıtlamalı bu etkinliğe katılmak için profilinize doğum tarihinizi ekleyin.',
                      style: TextStyle(fontSize: 13, color: Color(0xFF92400E)),
                    ),
                  ),
                  TextButton(
                    onPressed: () {
                      Navigator.of(context).pop(_changed);
                      widget.appState.setNavIndex(4);
                    },
                    child: const Text('Profile Git'),
                  ),
                ],
              ),
            ),
          ],
          const SizedBox(height: 18),

          // Description
          const Text(
            'Etkinlik Açıklaması',
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.w700,
              color: AppColors.textSecondary,
            ),
          ),
          const SizedBox(height: 6),
          Text(
            ev.description,
            style: const TextStyle(
              fontSize: 14.5,
              color: AppColors.textPrimary,
              height: 1.5,
            ),
          ),
          const SizedBox(height: 18),

          // Location & Time (Privacy-aware)
          Container(
            padding: const EdgeInsets.all(16),
            decoration: BoxDecoration(
              color: ev.detailsVisible
                  ? AppColors.successSoft.withOpacity(0.45)
                  : AppColors.surfaceAlt,
              borderRadius: BorderRadius.circular(14),
              border: Border.all(
                color: ev.detailsVisible
                    ? AppColors.success.withOpacity(0.3)
                    : AppColors.border,
              ),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Icon(
                      ev.detailsVisible
                          ? Icons.verified_user_outlined
                          : Icons.lock_clock_outlined,
                      size: 18,
                      color: ev.detailsVisible
                          ? AppColors.success
                          : AppColors.textSecondary,
                    ),
                    const SizedBox(width: 8),
                    Text(
                      ev.detailsVisible
                          ? 'Onaylı Üye Detayları Açık'
                          : 'Kısmi Görünüm (Gizlilik Koruması)',
                      style: TextStyle(
                        fontWeight: FontWeight.w700,
                        fontSize: 13,
                        color: ev.detailsVisible
                            ? AppColors.success
                            : AppColors.textSecondary,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 12),
                _infoRow(
                  Icons.calendar_today_rounded,
                  'Tarih / Saat',
                  ev.detailsVisible && ev.startTime != null
                      ? '${AppFormatters.formatDateTime(ev.startTime)}  →  ${AppFormatters.formatDateTime(ev.endTime)}'
                      : '${AppFormatters.formatDateStr(ev.startDate)} (Kesin saat onaylı katılımcılara görünür)',
                ),
                const SizedBox(height: 8),
                _infoRow(
                  Icons.place_outlined,
                  'Konum',
                  ev.detailsVisible && ev.location != null
                      ? '${ev.location}${ev.area != null ? " (${ev.area})" : ""}'
                      : '${ev.area ?? "Kampüs Bölgesi"} — Tam adres onay sonrası açılır',
                ),
                if (ev.detailsVisible &&
                    ev.latitude != null &&
                    ev.longitude != null) ...[
                  const SizedBox(height: 8),
                  _infoRow(
                    Icons.my_location_rounded,
                    'Koordinatlar',
                    '${ev.latitude!.toStringAsFixed(5)}, ${ev.longitude!.toStringAsFixed(5)}',
                  ),
                ],
                const SizedBox(height: 8),
                _infoRow(
                  Icons.people_outline_rounded,
                  'Kontenjan',
                  '${ev.capacity} Kişi',
                ),
                if (ev.ageMin != null || ev.ageMax != null) ...[
                  const SizedBox(height: 8),
                  _infoRow(
                    Icons.cake_outlined,
                    'Yaş Kriteri',
                    '${ev.ageMin ?? 18} - ${ev.ageMax ?? "Üst sınır yok"} yaş',
                  ),
                ],
              ],
            ),
          ),
          const SizedBox(height: 16),

          // Organizer card
          InkWell(
            onTap: () => UserProfileDialog.show(
                context, widget.appState, ev.organizerId),
            borderRadius: BorderRadius.circular(12),
            child: Container(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              decoration: BoxDecoration(
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: AppColors.border),
              ),
              child: Row(
                children: [
                  const CircleAvatar(
                    radius: 18,
                    backgroundColor: AppColors.primarySoft,
                    child: Icon(Icons.person_outline_rounded,
                        color: AppColors.primary, size: 20),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Text(
                          'Organizatör',
                          style: TextStyle(
                              fontSize: 11, color: AppColors.textSecondary),
                        ),
                        Text(
                          widget.appState.displayNameForUser(ev.organizerId),
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            color: AppColors.textPrimary,
                          ),
                        ),
                      ],
                    ),
                  ),
                  if (!_isOrganizer && widget.appState.isAuthenticated)
                    TextButton.icon(
                      onPressed: () {
                        Navigator.of(context).pop(_changed);
                        widget.appState.openDirectChatWith(ev.organizerId);
                      },
                      icon: const Icon(Icons.chat_bubble_outline_rounded,
                          size: 16),
                      label: const Text('DM'),
                    ),
                  const Icon(Icons.chevron_right_rounded,
                      color: AppColors.textMuted),
                ],
              ),
            ),
          ),

          if (ev.tags.isNotEmpty) ...[
            const SizedBox(height: 16),
            Wrap(
              spacing: 6,
              runSpacing: 6,
              children: ev.tags
                  .map(
                    (t) => StatusBadge(
                      label: '#$t',
                      bgColor: ev.matchedTags.contains(t.toLowerCase())
                          ? AppColors.accentSoft
                          : AppColors.surfaceAlt,
                      textColor: ev.matchedTags.contains(t.toLowerCase())
                          ? const Color(0xFFB45309)
                          : AppColors.textSecondary,
                      icon: ev.matchedTags.contains(t.toLowerCase())
                          ? Icons.auto_awesome_rounded
                          : null,
                    ),
                  )
                  .toList(),
            ),
          ],

          // Participants Section
          if (widget.appState.isAuthenticated) ...[
            const SizedBox(height: 24),
            const Divider(),
            const SizedBox(height: 14),
            Row(
              children: [
                const Icon(Icons.groups_outlined,
                    size: 20, color: AppColors.primary),
                const SizedBox(width: 8),
                Text(
                  _isOrganizer
                      ? 'Katılımcı & İstek Yönetimi (${_participants.length})'
                      : 'Onaylı Katılımcılar (${_participants.length})',
                  style: const TextStyle(
                    fontSize: 15,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ],
            ),
            if (_isOrganizer) ...[
              const SizedBox(height: 10),
              Wrap(
                spacing: 8,
                children: [
                  _filterChip('Tümü', null),
                  _filterChip('Bekleyenler', 'pending'),
                  _filterChip('Onaylananlar', 'approved'),
                  _filterChip('Reddedilenler', 'rejected'),
                ],
              ),
            ],
            const SizedBox(height: 12),
            if (_participants.isEmpty)
              const Padding(
                padding: EdgeInsets.symmetric(vertical: 12),
                child: Text(
                  'Henüz bu kriterde katılımcı bulunmuyor.',
                  style: TextStyle(color: AppColors.textSecondary),
                ),
              )
            else
              ..._participants.map(_buildParticipantTile).toList(),
          ],
        ],
      ),
    );
  }

  Widget _filterChip(String label, String? statusValue) {
    final selected = _participantFilter == statusValue;
    return ChoiceChip(
      label: Text(label),
      selected: selected,
      selectedColor: AppColors.primarySoft,
      labelStyle: TextStyle(
        color: selected ? AppColors.primary : AppColors.textSecondary,
        fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
        fontSize: 12,
      ),
      onSelected: (_) {
        setState(() => _participantFilter = statusValue);
        _loadParticipants();
      },
    );
  }

  Widget _buildParticipantTile(EventParticipant p) {
    final isMe = widget.appState.currentUser?.id == p.userId;
    Color badgeBg = AppColors.successSoft;
    Color badgeFg = AppColors.success;
    String statusTr = 'Onaylı';
    if (p.status == 'pending') {
      badgeBg = AppColors.accentSoft;
      badgeFg = const Color(0xFFB45309);
      statusTr = 'Onay Bekliyor';
    } else if (p.status == 'rejected') {
      badgeBg = AppColors.dangerSoft;
      badgeFg = AppColors.danger;
      statusTr = 'Reddedildi';
    }

    return Container(
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 16,
            backgroundColor: AppColors.surfaceAlt,
            child: Text(
              '#${p.userId}',
              style: const TextStyle(
                  fontSize: 11,
                  fontWeight: FontWeight.bold,
                  color: AppColors.textPrimary),
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: InkWell(
              onTap: () =>
                  UserProfileDialog.show(context, widget.appState, p.userId),
              child: Text(
                widget.appState.displayNameForUser(p.userId),
                style: const TextStyle(
                  fontWeight: FontWeight.w600,
                  color: AppColors.primary,
                ),
              ),
            ),
          ),
          StatusBadge(label: statusTr, bgColor: badgeBg, textColor: badgeFg),
          if (!isMe && p.status == 'approved' && _canAccessChat) ...[
            const SizedBox(width: 6),
            IconButton(
              tooltip: 'Direkt Mesaj Gönder',
              onPressed: () {
                Navigator.of(context).pop(_changed);
                widget.appState.openDirectChatWith(p.userId);
              },
              icon: const Icon(Icons.chat_bubble_outline_rounded,
                  size: 18, color: AppColors.primary),
            ),
          ],
          if (_isOrganizer && p.status != 'approved') ...[
            const SizedBox(width: 6),
            ElevatedButton(
              style: ElevatedButton.styleFrom(
                backgroundColor: AppColors.success,
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              ),
              onPressed: () => _reviewParticipant(p.userId, true),
              child: const Text('Onayla', style: TextStyle(fontSize: 12)),
            ),
          ],
          if (_isOrganizer && p.status != 'rejected') ...[
            const SizedBox(width: 6),
            OutlinedButton(
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.danger,
                padding:
                    const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
              ),
              onPressed: () => _reviewParticipant(p.userId, false),
              child: const Text('Reddet', style: TextStyle(fontSize: 12)),
            ),
          ],
        ],
      ),
    );
  }

  Widget _buildParticipationActionCard(CampusEvent ev) {
    if (_isOrganizer) {
      return Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.primarySoft,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Icon(Icons.stars_rounded, color: AppColors.primary),
            const SizedBox(width: 10),
            const Expanded(
              child: Text(
                'Bu etkinliğin organizatörüsünüz. Katılım isteklerini yönetebilir ve grup sohbetini kullanabilirsiniz.',
                style: TextStyle(
                    fontSize: 13,
                    color: AppColors.primary,
                    fontWeight: FontWeight.w600),
              ),
            ),
            TextButton(
              onPressed: () => _tabController.animateTo(1),
              child: const Text('Sohbete Geç →'),
            ),
          ],
        ),
      );
    }

    if (!widget.appState.isAuthenticated) {
      return Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.surfaceAlt,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Expanded(
              child: Text(
                'Etkinliğe katılmak, tam konumu görmek ve sohbete erişmek için giriş yapın.',
                style: TextStyle(fontSize: 13, color: AppColors.textSecondary),
              ),
            ),
            ElevatedButton(
              onPressed: _handleJoin,
              child: const Text('Giriş Yap'),
            ),
          ],
        ),
      );
    }

    if (_myParticipationStatus == 'approved' || ev.detailsVisible) {
      return Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.successSoft,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Icon(Icons.check_circle_rounded, color: AppColors.success),
            const SizedBox(width: 10),
            const Expanded(
              child: Text(
                'Onaylı katılımcısınız! Etkinlik grup sohbetine katılabilirsiniz.',
                style: TextStyle(
                  color: AppColors.success,
                  fontWeight: FontWeight.w600,
                  fontSize: 13,
                ),
              ),
            ),
            TextButton(
              onPressed: () => _tabController.animateTo(1),
              child: const Text('Sohbet'),
            ),
            const SizedBox(width: 6),
            OutlinedButton(
              onPressed: _mutating ? null : _handleLeave,
              style: OutlinedButton.styleFrom(
                foregroundColor: AppColors.danger,
                backgroundColor: Colors.white,
              ),
              child: const Text('Ayrıl'),
            ),
          ],
        ),
      );
    }

    if (_myParticipationStatus == 'pending') {
      return Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.accentSoft,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: [
            const Icon(Icons.hourglass_top_rounded, color: Color(0xFFB45309)),
            const SizedBox(width: 10),
            const Expanded(
              child: Text(
                'Katılım isteğiniz organizatör onayı bekliyor.',
                style: TextStyle(
                  color: Color(0xFF92400E),
                  fontWeight: FontWeight.w600,
                  fontSize: 13,
                ),
              ),
            ),
            OutlinedButton(
              onPressed: _mutating ? null : _handleLeave,
              child: const Text('İsteği İptal Et'),
            ),
          ],
        ),
      );
    }

    if (_myParticipationStatus == 'rejected') {
      return Container(
        padding: const EdgeInsets.all(14),
        decoration: BoxDecoration(
          color: AppColors.dangerSoft,
          borderRadius: BorderRadius.circular(12),
        ),
        child: Row(
          children: const [
            Icon(Icons.cancel_outlined, color: AppColors.danger),
            SizedBox(width: 10),
            Expanded(
              child: Text(
                'Bu etkinlik için katılım isteğiniz reddedildi.',
                style: TextStyle(
                  color: AppColors.danger,
                  fontWeight: FontWeight.w600,
                  fontSize: 13,
                ),
              ),
            ),
          ],
        ),
      );
    }

    return Row(
      children: [
        Expanded(
          child: ElevatedButton.icon(
            onPressed: _mutating ? null : _handleJoin,
            icon: _mutating
                ? const SizedBox(
                    width: 16,
                    height: 16,
                    child: CircularProgressIndicator(
                        strokeWidth: 2, color: Colors.white),
                  )
                : Icon(
                    ev.isOpenJoin
                        ? Icons.bolt_rounded
                        : Icons.how_to_reg_rounded,
                    size: 18,
                  ),
            label: Text(
              ev.isOpenJoin
                  ? 'Etkinliğe Hemen Katıl (Açık Mod)'
                  : 'Katılım İsteği Gönder (Onaylı Mod)',
            ),
          ),
        ),
      ],
    );
  }

  Widget _buildChatTab(CampusEvent ev) {
    if (!_canAccessChat) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                padding: const EdgeInsets.all(16),
                decoration: const BoxDecoration(
                  color: AppColors.surfaceAlt,
                  shape: BoxShape.circle,
                ),
                child: const Icon(Icons.lock_outline_rounded,
                    size: 36, color: AppColors.textSecondary),
              ),
              const SizedBox(height: 14),
              const Text(
                'Etkinlik Grup Sohbeti Kilitli',
                style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
              ),
              const SizedBox(height: 6),
              const Text(
                'Grup sohbetine yalnızca etkinlik organizatörü ve katılımı onaylanmış öğrenciler erişebilir.',
                textAlign: TextAlign.center,
                style: TextStyle(color: AppColors.textSecondary),
              ),
            ],
          ),
        ),
      );
    }

    return Column(
      children: [
        Container(
          padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 8),
          color: AppColors.surfaceAlt,
          child: Row(
            children: [
              Container(
                width: 8,
                height: 8,
                decoration: BoxDecoration(
                  color: _wsConnected ? AppColors.success : AppColors.accent,
                  shape: BoxShape.circle,
                ),
              ),
              const SizedBox(width: 8),
              Text(
                _wsConnected
                    ? 'Canlı WebSocket Bağlantısı Aktif'
                    : 'REST Modu Aktif',
                style: const TextStyle(
                    fontSize: 12, color: AppColors.textSecondary),
              ),
              const Spacer(),
              TextButton.icon(
                onPressed: () {
                  Navigator.of(context).pop(_changed);
                  widget.appState.openEventChatFor(ev.id);
                },
                icon: const Icon(Icons.open_in_new_rounded, size: 15),
                label: const Text('Tam Ekran Sohbet',
                    style: TextStyle(fontSize: 12)),
              ),
            ],
          ),
        ),
        Expanded(
          child: _chatLoading
              ? const Center(child: CircularProgressIndicator())
              : _messages.isEmpty
                  ? const Center(
                      child: Text(
                        'Henüz mesaj yok. İlk merhabayı sen yaz!',
                        style: TextStyle(color: AppColors.textSecondary),
                      ),
                    )
                  : ListView.builder(
                      controller: _chatScrollCtrl,
                      padding: const EdgeInsets.all(16),
                      itemCount:
                          _messages.length + (_hasOlderMessages ? 1 : 0),
                      itemBuilder: (ctx, idx) {
                        if (_hasOlderMessages && idx == 0) {
                          return Center(
                            child: TextButton(
                              onPressed: _loadOlderMessages,
                              child: const Text('Daha Eski Mesajları Yükle'),
                            ),
                          );
                        }
                        final msg =
                            _messages[idx - (_hasOlderMessages ? 1 : 0)];
                        final isMine =
                            msg.senderId == widget.appState.currentUser?.id;
                        return Align(
                          alignment: isMine
                              ? Alignment.centerRight
                              : Alignment.centerLeft,
                          child: Container(
                            margin: const EdgeInsets.only(bottom: 10),
                            constraints: const BoxConstraints(maxWidth: 460),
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
                                if (!isMine)
                                  InkWell(
                                    onTap: () => UserProfileDialog.show(
                                        context,
                                        widget.appState,
                                        msg.senderId),
                                    child: Text(
                                      widget.appState
                                          .displayNameForUser(msg.senderId),
                                      style: const TextStyle(
                                        fontSize: 11.5,
                                        fontWeight: FontWeight.w700,
                                        color: AppColors.primary,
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
                                  AppFormatters.formatTimeOnly(msg.createdAt),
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
          padding: const EdgeInsets.all(12),
          child: Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _chatCtrl,
                  onSubmitted: (_) => _sendChatMessage(),
                  decoration: const InputDecoration(
                    hintText: 'Etkinlik grubuna mesaj yaz...',
                  ),
                ),
              ),
              const SizedBox(width: 10),
              ElevatedButton.icon(
                onPressed: _sendChatMessage,
                icon: const Icon(Icons.send_rounded, size: 18),
                label: const Text('Gönder'),
              ),
            ],
          ),
        ),
      ],
    );
  }

  Widget _infoRow(IconData icon, String label, String value) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 17, color: AppColors.primary),
        const SizedBox(width: 8),
        SizedBox(
          width: 95,
          child: Text(
            label,
            style: const TextStyle(
              fontSize: 12.5,
              color: AppColors.textSecondary,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
        Expanded(
          child: Text(
            value,
            style: const TextStyle(
              fontSize: 13,
              color: AppColors.textPrimary,
              fontWeight: FontWeight.w600,
            ),
          ),
        ),
      ],
    );
  }
}


