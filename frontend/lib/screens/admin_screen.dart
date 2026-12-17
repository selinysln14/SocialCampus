import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/user_profile_dialog.dart';

class AdminScreen extends StatefulWidget {
  final AppState appState;

  const AdminScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<AdminScreen> createState() => _AdminScreenState();
}

class _AdminScreenState extends State<AdminScreen> {
  String? _statusFilter = 'pending'; // 'pending' | 'approved' | 'rejected' | null
  List<Club> _clubs = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final list =
          await widget.appState.api.adminGetClubs(status: _statusFilter);
      for (final c in list) {
        widget.appState.tryResolveUserProfile(c.ownerId);
      }
      await widget.appState.checkAdminAccess();
      await widget.appState.refreshPublicClubsCache();
      if (mounted) {
        setState(() => _clubs = list);
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _approve(Club club, {required bool official}) async {
    try {
      await widget.appState.api
          .adminApproveClub(club.id, grantOfficialBadge: official);
      if (mounted) {
        showAppSnack(
          context,
          official
              ? '"${club.name}" onaylandı ve Official Club rozeti verildi!'
              : '"${club.name}" rozetsiz olarak onaylandı.',
        );
      }
      await _load();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _reject(Club club) async {
    try {
      await widget.appState.api.adminRejectClub(club.id);
      if (mounted) {
        showAppSnack(context, '"${club.name}" başvurusu reddedildi.');
      }
      await _load();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _toggleOfficial(Club club) async {
    try {
      await widget.appState.api
          .adminSetOfficialBadge(club.id, !club.isOfficial);
      if (mounted) {
        showAppSnack(
          context,
          !club.isOfficial
              ? 'Official Club rozeti tanımlandı.'
              : 'Official Club rozeti kaldırıldı.',
        );
      }
      await _load();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Row(
          children: [
            Container(
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AppColors.dangerSoft,
                borderRadius: BorderRadius.circular(14),
              ),
              child: const Icon(Icons.admin_panel_settings_rounded,
                  color: AppColors.danger, size: 28),
            ),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Text(
                    'Yönetici Paneli — Kulüp Başvuruları & Rozet Yönetimi',
                    style: TextStyle(fontSize: 22, fontWeight: FontWeight.w800),
                  ),
                  SizedBox(height: 3),
                  Text(
                    'Kulüp başvurularını inceleyin, onaylayın/reddedin ve "Official Club" rozetini yönetin.',
                    style: TextStyle(color: AppColors.textSecondary),
                  ),
                ],
              ),
            ),
            IconButton(
              onPressed: _load,
              icon: const Icon(Icons.refresh_rounded),
            ),
          ],
        ),
        const SizedBox(height: 20),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            _filterTab('pending', 'Onay Bekleyenler'),
            _filterTab('approved', 'Onaylı Kulüpler'),
            _filterTab('rejected', 'Reddedilenler'),
            _filterTab(null, 'Tüm Kulüpler'),
          ],
        ),
        const SizedBox(height: 18),
        if (_loading)
          const Padding(
            padding: EdgeInsets.symmetric(vertical: 64),
            child: Center(child: CircularProgressIndicator()),
          )
        else if (_clubs.isEmpty)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(48),
              child: Column(
                children: const [
                  Icon(Icons.inbox_outlined,
                      size: 48, color: AppColors.textMuted),
                  SizedBox(height: 12),
                  Text(
                    'Bu durumda kulüp kaydı bulunmuyor.',
                    style: TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                ],
              ),
            ),
          )
        else
          ..._clubs.map((club) {
            return Card(
              margin: const EdgeInsets.only(bottom: 12),
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Wrap(
                      alignment: WrapAlignment.spaceBetween,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 12,
                      runSpacing: 8,
                      children: [
                        Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              club.name,
                              style: const TextStyle(
                                  fontSize: 18, fontWeight: FontWeight.w800),
                            ),
                            const SizedBox(width: 10),
                            StatusBadge(
                              label: club.status.toUpperCase(),
                              bgColor: club.status == 'approved'
                                  ? AppColors.successSoft
                                  : club.status == 'pending'
                                      ? AppColors.accentSoft
                                      : AppColors.dangerSoft,
                              textColor: club.status == 'approved'
                                  ? AppColors.success
                                  : club.status == 'pending'
                                      ? const Color(0xFFB45309)
                                      : AppColors.danger,
                            ),
                            if (club.isOfficial) ...[
                              const SizedBox(width: 8),
                              const OfficialClubBadge(),
                            ],
                          ],
                        ),
                        InkWell(
                          onTap: () => UserProfileDialog.show(
                              context, widget.appState, club.ownerId),
                          child: Text(
                            'Başvuran: ${widget.appState.displayNameForUser(club.ownerId)} (#${club.ownerId})',
                            style: const TextStyle(
                              color: AppColors.primary,
                              fontWeight: FontWeight.w600,
                              fontSize: 13,
                            ),
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Text(
                      club.description,
                      style: const TextStyle(
                          color: AppColors.textSecondary, height: 1.4),
                    ),
                    const SizedBox(height: 16),
                    Wrap(
                      spacing: 10,
                      runSpacing: 10,
                      children: [
                        if (club.status != 'approved') ...[
                          ElevatedButton.icon(
                            style: ElevatedButton.styleFrom(
                                backgroundColor: AppColors.success),
                            onPressed: () => _approve(club, official: true),
                            icon: const Icon(Icons.verified_rounded, size: 17),
                            label: const Text('Onayla + Official Club Rozeti'),
                          ),
                          OutlinedButton(
                            onPressed: () => _approve(club, official: false),
                            child: const Text('Rozetsiz Onayla'),
                          ),
                        ],
                        if (club.status == 'approved')
                          OutlinedButton.icon(
                            onPressed: () => _toggleOfficial(club),
                            icon: Icon(
                              club.isOfficial
                                  ? Icons.remove_moderator_outlined
                                  : Icons.verified_outlined,
                              size: 17,
                            ),
                            label: Text(club.isOfficial
                                ? 'Official Rozetini Kaldır'
                                : 'Official Club Rozeti Ver'),
                          ),
                        if (club.status != 'rejected')
                          OutlinedButton.icon(
                            style: OutlinedButton.styleFrom(
                                foregroundColor: AppColors.danger),
                            onPressed: () => _reject(club),
                            icon: const Icon(Icons.close_rounded, size: 17),
                            label: const Text('Reddet'),
                          ),
                      ],
                    ),
                  ],
                ),
              ),
            );
          }).toList(),
      ],
    );
  }

  Widget _filterTab(String? val, String label) {
    final active = _statusFilter == val;
    return ChoiceChip(
      label: Text(label),
      selected: active,
      selectedColor: AppColors.primary,
      labelStyle: TextStyle(
        color: active ? Colors.white : AppColors.textPrimary,
        fontWeight: FontWeight.w600,
      ),
      onSelected: (_) {
        setState(() => _statusFilter = val);
        _load();
      },
    );
  }
}
