import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/event_detail_dialog.dart';

class NotificationsScreen extends StatefulWidget {
  final AppState appState;

  const NotificationsScreen({Key? key, required this.appState})
      : super(key: key);

  @override
  State<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends State<NotificationsScreen> {
  List<AppNotification> _items = [];
  bool _loading = true;
  bool _unreadOnly = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final list = await widget.appState.api.getNotifications(
        unreadOnly: _unreadOnly,
        limit: 80,
      );
      await widget.appState.refreshUnreadCount();
      if (mounted) {
        setState(() => _items = list);
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _markAllRead() async {
    try {
      final count = await widget.appState.api.markAllNotificationsRead();
      await _load();
      if (mounted) {
        showAppSnack(context, '$count bildirim okundu olarak işaretlendi.');
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _markOneRead(AppNotification item) async {
    if (!item.isRead) {
      try {
        await widget.appState.api.markNotificationRead(item.id);
        await _load();
      } catch (_) {}
    }
    if (item.eventId != null && mounted) {
      await EventDetailDialog.show(context, widget.appState, item.eventId!);
    } else if (item.clubId != null) {
      widget.appState.setNavIndex(1);
    }
  }

  Future<void> _deleteOne(AppNotification item) async {
    try {
      await widget.appState.api.deleteNotification(item.id);
      setState(() => _items.removeWhere((x) => x.id == item.id));
      widget.appState.refreshUnreadCount();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  IconData _iconForType(String type) {
    if (type.contains('event')) return Icons.event_available_rounded;
    if (type.contains('club_approved')) return Icons.verified_rounded;
    if (type.contains('club_rejected')) return Icons.cancel_outlined;
    if (type.contains('participation')) return Icons.how_to_reg_rounded;
    if (type.contains('follower')) return Icons.person_add_alt_1_rounded;
    return Icons.notifications_outlined;
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Wrap(
          alignment: WrapAlignment.spaceBetween,
          crossAxisAlignment: WrapCrossAlignment.center,
          runSpacing: 12,
          children: [
            Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: const [
                Text(
                  'Bildirim Merkezi',
                  style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800),
                ),
                SizedBox(height: 4),
                Text(
                  'Takip ettiğiniz kulüplerin yeni etkinlikleri, katılım onayları ve kulüp başvuru durumları.',
                  style: TextStyle(color: AppColors.textSecondary),
                ),
              ],
            ),
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                FilterChip(
                  label: const Text('Sadece Okunmamışlar'),
                  selected: _unreadOnly,
                  selectedColor: AppColors.primarySoft,
                  onSelected: (v) {
                    setState(() => _unreadOnly = v);
                    _load();
                  },
                ),
                const SizedBox(width: 10),
                OutlinedButton.icon(
                  onPressed: _markAllRead,
                  icon: const Icon(Icons.done_all_rounded, size: 18),
                  label: const Text('Tümünü Okundu Yap'),
                ),
                const SizedBox(width: 8),
                IconButton(
                  tooltip: 'Yenile',
                  onPressed: _load,
                  icon: const Icon(Icons.refresh_rounded),
                ),
              ],
            ),
          ],
        ),
        const SizedBox(height: 20),
        if (_loading)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 64),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (_items.isEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(48),
              child: Column(
                children: const [
                  Icon(Icons.notifications_none_rounded,
                      size: 52, color: AppColors.textMuted),
                  SizedBox(height: 12),
                  Text(
                    'Henüz bildiriminiz bulunmuyor',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                ],
              ),
            ),
          )
        else
          ..._items.map((n) {
            return Card(
              margin: const EdgeInsets.only(bottom: 10),
              color: n.isRead ? AppColors.surface : AppColors.primarySoft,
              child: ListTile(
                contentPadding:
                    const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
                onTap: () => _markOneRead(n),
                leading: CircleAvatar(
                  backgroundColor:
                      n.isRead ? AppColors.surfaceAlt : AppColors.primary,
                  child: Icon(
                    _iconForType(n.notificationType),
                    color: n.isRead ? AppColors.textSecondary : Colors.white,
                    size: 20,
                  ),
                ),
                title: Row(
                  children: [
                    Expanded(
                      child: Text(
                        n.title,
                        style: TextStyle(
                          fontWeight:
                              n.isRead ? FontWeight.w600 : FontWeight.w800,
                        ),
                      ),
                    ),
                    Text(
                      AppFormatters.formatDateTime(n.createdAt),
                      style: const TextStyle(
                          fontSize: 11.5, color: AppColors.textSecondary),
                    ),
                  ],
                ),
                subtitle: Padding(
                  padding: const EdgeInsets.only(top: 4),
                  child: Text(
                    n.message,
                    style: const TextStyle(color: AppColors.textPrimary),
                  ),
                ),
                trailing: IconButton(
                  tooltip: 'Sil',
                  onPressed: () => _deleteOne(n),
                  icon: const Icon(Icons.delete_outline_rounded,
                      color: AppColors.textSecondary, size: 20),
                ),
              ),
            );
          }).toList(),
      ],
    );
  }
}
