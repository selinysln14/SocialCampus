import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/event_detail_dialog.dart';
import '../widgets/event_form_dialog.dart';
import '../widgets/user_profile_dialog.dart';

class ClubsScreen extends StatefulWidget {
  final AppState appState;

  const ClubsScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<ClubsScreen> createState() => _ClubsScreenState();
}

class _ClubsScreenState extends State<ClubsScreen> {
  int _tabIndex = 0; // 0: Public Approved, 1: Following, 2: My Clubs
  String? _selectedCategory;
  bool _officialOnly = false;

  List<Club> _clubs = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _loadClubs();
  }

  Future<void> _loadClubs() async {
    setState(() => _loading = true);
    try {
      List<Club> list;
      if (_tabIndex == 0 || !widget.appState.isAuthenticated) {
        list = await widget.appState.api.getClubs(
          category: _selectedCategory,
          officialOnly: _officialOnly,
        );
      } else if (_tabIndex == 1) {
        list = await widget.appState.api.getFollowedClubs();
      } else {
        list = await widget.appState.api.getMyClubs();
      }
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

  Future<void> _openApplyClubDialog({Club? existingClub}) async {
    if (!widget.appState.isAuthenticated) {
      widget.appState.exitGuestMode();
      return;
    }

    final nameCtrl = TextEditingController(text: existingClub?.name ?? '');
    final descCtrl =
        TextEditingController(text: existingClub?.description ?? '');
    final logoCtrl = TextEditingController(text: existingClub?.logoUrl ?? '');
    String category =
        (existingClub?.category != null &&
                CampusCategories.all.contains(existingClub!.category))
            ? existingClub.category!
            : CampusCategories.all.first;
    final formKey = GlobalKey<FormState>();

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) {
        bool saving = false;
        return StatefulBuilder(
          builder: (ctx, setModalState) {
            return AlertDialog(
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(20)),
              title: Text(existingClub == null
                  ? 'Yeni Kulüp Başvurusu'
                  : 'Kulüp Bilgilerini Güncelle'),
              content: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 460),
                child: Form(
                  key: formKey,
                  child: SingleChildScrollView(
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        if (existingClub == null)
                          Container(
                            margin: const EdgeInsets.only(bottom: 14),
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: AppColors.primarySoft,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: const Text(
                              'Başvurunuz "pending" (onay bekliyor) durumunda başlar. Admin onayladığında kulübünüz listelenir ve Official Club rozeti alabilir.',
                              style: TextStyle(
                                  fontSize: 12.5, color: AppColors.primary),
                            ),
                          ),
                        TextFormField(
                          controller: nameCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Kulüp Adı *',
                            prefixIcon: Icon(Icons.groups_outlined),
                          ),
                          validator: (v) =>
                              (v == null || v.trim().length < 2)
                                  ? 'En az 2 karakter olmalıdır.'
                                  : null,
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<String>(
                          value: category,
                          decoration: const InputDecoration(
                            labelText: 'Kategori',
                            prefixIcon: Icon(Icons.category_outlined),
                          ),
                          items: CampusCategories.all
                              .map((c) => DropdownMenuItem(
                                    value: c,
                                    child: Text(c),
                                  ))
                              .toList(),
                          onChanged: (v) {
                            if (v != null) {
                              setModalState(() => category = v);
                            }
                          },
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: descCtrl,
                          maxLines: 3,
                          decoration: const InputDecoration(
                            labelText: 'Açıklama *',
                          ),
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Açıklama zorunludur.'
                              : null,
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: logoCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Logo URL (Opsiyonel)',
                            prefixIcon: Icon(Icons.image_outlined),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              actions: [
                TextButton(
                  onPressed: saving ? null : () => Navigator.of(ctx).pop(false),
                  child: const Text('İptal'),
                ),
                ElevatedButton(
                  onPressed: saving
                      ? null
                      : () async {
                          if (!formKey.currentState!.validate()) return;
                          setModalState(() => saving = true);
                          try {
                            if (existingClub == null) {
                              await widget.appState.api.applyForClub(
                                name: nameCtrl.text,
                                description: descCtrl.text,
                                category: category,
                                logoUrl: logoCtrl.text,
                              );
                            } else {
                              await widget.appState.api
                                  .updateClub(existingClub.id, {
                                'name': nameCtrl.text.trim(),
                                'description': descCtrl.text.trim(),
                                'category': category,
                                'logo_url': logoCtrl.text.trim().isEmpty
                                    ? null
                                    : logoCtrl.text.trim(),
                              });
                            }
                            if (mounted) Navigator.of(ctx).pop(true);
                          } catch (e) {
                            if (mounted) {
                              showAppSnack(ctx, e.toString(), isError: true);
                            }
                            setModalState(() => saving = false);
                          }
                        },
                  child: Text(
                      existingClub == null ? 'Başvuruyu Gönder' : 'Kaydet'),
                ),
              ],
            );
          },
        );
      },
    );

    if (saved == true) {
      if (existingClub == null) {
        setState(() => _tabIndex = 2); // Switch to My Clubs
        if (mounted) {
          showAppSnack(
              context, 'Kulüp başvurunuz alındı! Admin onayı bekleniyor.');
        }
      } else {
        if (mounted) showAppSnack(context, 'Kulüp bilgileri güncellendi.');
      }
      await widget.appState.checkAdminAccess();
      await _loadClubs();
    }
  }

  Future<void> _openClubDetail(Club summary) async {
    await showDialog(
      context: context,
      builder: (_) => _ClubDetailDialog(
        appState: widget.appState,
        clubId: summary.id,
        onEditClub: (club) => _openApplyClubDialog(existingClub: club),
        onChanged: _loadClubs,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: const [
                  Text(
                    'Üniversite Öğrenci Kulüpleri',
                    style: TextStyle(
                      fontSize: 24,
                      fontWeight: FontWeight.w800,
                      color: AppColors.textPrimary,
                    ),
                  ),
                  SizedBox(height: 4),
                  Text(
                    'Resmi öğrenci kulüplerini takip edin, yeni etkinliklerden anında bildirim alın veya kendi kulübünüzü kurun.',
                    style: TextStyle(color: AppColors.textSecondary),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 12),
            ElevatedButton.icon(
              onPressed: () => _openApplyClubDialog(),
              icon: const Icon(Icons.add_business_rounded, size: 18),
              label: const Text('Kulüp Başvurusu'),
            ),
          ],
        ),
        const SizedBox(height: 20),

        // Tabs & Filters
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  children: [
                    _viewTab(0, 'Onaylı Kulüpler', Icons.verified_outlined),
                    if (widget.appState.isAuthenticated) ...[
                      _viewTab(1, 'Takip Ettiklerim',
                          Icons.favorite_border_rounded),
                      _viewTab(
                          2, 'Kulüplerim & Başvurularım', Icons.manage_accounts_outlined),
                    ],
                  ],
                ),
                if (_tabIndex == 0) ...[
                  const SizedBox(height: 14),
                  Wrap(
                    spacing: 12,
                    runSpacing: 10,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      SizedBox(
                        width: 220,
                        child: DropdownButtonFormField<String?>(
                          value: _selectedCategory,
                          decoration: const InputDecoration(
                            labelText: 'Kategori Filtresi',
                          ),
                          items: [
                            const DropdownMenuItem(
                                value: null, child: Text('Tüm Kategoriler')),
                            ...CampusCategories.all
                                .map((c) => DropdownMenuItem(
                                      value: c,
                                      child: Text(c),
                                    ))
                                .toList(),
                          ],
                          onChanged: (v) {
                            setState(() => _selectedCategory = v);
                            _loadClubs();
                          },
                        ),
                      ),
                      FilterChip(
                        selected: _officialOnly,
                        selectedColor: AppColors.primarySoft,
                        checkmarkColor: AppColors.primary,
                        label: const Text('Sadece "Official Club" Rozetliler'),
                        labelStyle: TextStyle(
                          color: _officialOnly
                              ? AppColors.primary
                              : AppColors.textPrimary,
                          fontWeight: FontWeight.w600,
                        ),
                        onSelected: (val) {
                          setState(() => _officialOnly = val);
                          _loadClubs();
                        },
                      ),
                    ],
                  ),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 20),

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
                children: [
                  const Icon(Icons.groups_outlined,
                      size: 52, color: AppColors.textMuted),
                  const SizedBox(height: 12),
                  Text(
                    _tabIndex == 1
                        ? 'Henüz takip ettiğiniz bir kulüp yok.'
                        : _tabIndex == 2
                            ? 'Henüz bir kulüp başvurunuz bulunmuyor.'
                            : 'Bu filtreye uygun onaylı kulüp bulunamadı.',
                    style: const TextStyle(
                        fontSize: 16, fontWeight: FontWeight.w700),
                  ),
                ],
              ),
            ),
          )
        else
          LayoutBuilder(
            builder: (context, constraints) {
              final cols = constraints.maxWidth >= 980
                  ? 3
                  : (constraints.maxWidth >= 640 ? 2 : 1);
              const spacing = 16.0;
              final width =
                  (constraints.maxWidth - (cols - 1) * spacing) / cols;

              return Wrap(
                spacing: spacing,
                runSpacing: spacing,
                children: _clubs
                    .map((club) => SizedBox(
                          width: width,
                          child: _buildClubCard(club),
                        ))
                    .toList(),
              );
            },
          ),
      ],
    );
  }

  Widget _viewTab(int idx, String label, IconData icon) {
    final active = _tabIndex == idx;
    return ChoiceChip(
      avatar: Icon(icon,
          size: 16, color: active ? Colors.white : AppColors.textSecondary),
      label: Text(label),
      selected: active,
      selectedColor: AppColors.primary,
      labelStyle: TextStyle(
        color: active ? Colors.white : AppColors.textPrimary,
        fontWeight: FontWeight.w600,
      ),
      onSelected: (_) {
        setState(() => _tabIndex = idx);
        _loadClubs();
      },
    );
  }

  Widget _buildClubCard(Club club) {
    Color statusBg = AppColors.successSoft;
    Color statusFg = AppColors.success;
    String statusLabel = 'Onaylı';
    if (club.status == 'pending') {
      statusBg = AppColors.accentSoft;
      statusFg = const Color(0xFFB45309);
      statusLabel = 'Admin Onayı Bekliyor';
    } else if (club.status == 'rejected') {
      statusBg = AppColors.dangerSoft;
      statusFg = AppColors.danger;
      statusLabel = 'Reddedildi';
    }

    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () => _openClubDetail(club),
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                children: [
                  CircleAvatar(
                    radius: 24,
                    backgroundColor: AppColors.primarySoft,
                    backgroundImage: (club.logoUrl != null &&
                            club.logoUrl!.trim().isNotEmpty)
                        ? NetworkImage(club.logoUrl!)
                        : null,
                    child:
                        (club.logoUrl == null || club.logoUrl!.trim().isEmpty)
                            ? Text(
                                club.name.isNotEmpty
                                    ? club.name[0].toUpperCase()
                                    : 'K',
                                style: const TextStyle(
                                  color: AppColors.primary,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 18,
                                ),
                              )
                            : null,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          club.name,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: const TextStyle(
                            fontSize: 16.5,
                            fontWeight: FontWeight.w800,
                            color: AppColors.textPrimary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Wrap(
                          spacing: 6,
                          runSpacing: 4,
                          children: [
                            if (club.isOfficial) const OfficialClubBadge(),
                            if (club.category != null &&
                                club.category!.isNotEmpty)
                              StatusBadge(
                                label: club.category!,
                                bgColor: AppColors.surfaceAlt,
                                textColor: AppColors.textSecondary,
                              ),
                          ],
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 14),
              Text(
                club.description,
                maxLines: 3,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 13.5,
                  color: AppColors.textSecondary,
                  height: 1.45,
                ),
              ),
              const SizedBox(height: 14),
              Row(
                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                children: [
                  StatusBadge(
                    label: statusLabel,
                    bgColor: statusBg,
                    textColor: statusFg,
                  ),
                  const Text(
                    'Detaylar →',
                    style: TextStyle(
                      fontSize: 13,
                      fontWeight: FontWeight.w700,
                      color: AppColors.primary,
                    ),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ClubDetailDialog extends StatefulWidget {
  final AppState appState;
  final int clubId;
  final Future<void> Function(Club club) onEditClub;
  final VoidCallback onChanged;

  const _ClubDetailDialog({
    Key? key,
    required this.appState,
    required this.clubId,
    required this.onEditClub,
    required this.onChanged,
  }) : super(key: key);

  @override
  State<_ClubDetailDialog> createState() => _ClubDetailDialogState();
}

class _ClubDetailDialogState extends State<_ClubDetailDialog> {
  Club? _club;
  List<CampusEvent> _events = [];
  List<ClubFollow> _followers = [];
  bool _loading = true;
  bool _togglingFollow = false;

  bool get _canManage =>
      _club != null &&
      widget.appState.currentUser != null &&
      (_club!.ownerId == widget.appState.currentUser!.id ||
          widget.appState.isAdmin);

  bool get _isOwner =>
      _club != null &&
      widget.appState.currentUser != null &&
      _club!.ownerId == widget.appState.currentUser!.id;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final detail = await widget.appState.api.getClubDetail(widget.clubId);
      _club = detail;
      widget.appState.tryResolveUserProfile(detail.ownerId);

      final evs = await widget.appState.api.getClubEvents(widget.clubId);
      _events = evs;

      final fols = await widget.appState.api.getClubFollowers(widget.clubId);
      _followers = fols;
      for (final f in fols) {
        widget.appState.tryResolveUserProfile(f.followerId);
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _toggleFollow() async {
    if (!widget.appState.isAuthenticated || _club == null) {
      Navigator.of(context).pop();
      widget.appState.exitGuestMode();
      return;
    }
    setState(() => _togglingFollow = true);
    try {
      if (_club!.isFollowing) {
        await widget.appState.api.unfollowClub(_club!.id);
        if (mounted) showAppSnack(context, 'Kulüp takibi bırakıldı.');
      } else {
        await widget.appState.api.followClub(_club!.id);
        if (mounted) {
          showAppSnack(
              context, 'Kulüp takip edildi! Yeni etkinliklerden haberdar olacaksınız.');
        }
      }
      widget.onChanged();
      await _load();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _togglingFollow = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final club = _club;
    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 680, maxHeight: 740),
        child: _loading || club == null
            ? const SizedBox(
                height: 240,
                child: Center(child: CircularProgressIndicator()),
              )
            : Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Padding(
                    padding: const EdgeInsets.fromLTRB(24, 20, 16, 14),
                    child: Row(
                      children: [
                        CircleAvatar(
                          radius: 26,
                          backgroundColor: AppColors.primarySoft,
                          child: Text(
                            club.name[0].toUpperCase(),
                            style: const TextStyle(
                              fontSize: 20,
                              fontWeight: FontWeight.w800,
                              color: AppColors.primary,
                            ),
                          ),
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: [
                                  Flexible(
                                    child: Text(
                                      club.name,
                                      style: const TextStyle(
                                        fontSize: 20,
                                        fontWeight: FontWeight.w800,
                                      ),
                                    ),
                                  ),
                                  if (club.isOfficial) ...[
                                    const SizedBox(width: 8),
                                    const OfficialClubBadge(),
                                  ],
                                ],
                              ),
                              const SizedBox(height: 4),
                              Text(
                                '${club.followersCount} Takipçi • Durum: ${club.status.toUpperCase()}',
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                            ],
                          ),
                        ),
                        if (_canManage)
                          IconButton(
                            tooltip: 'Kulübü Düzenle',
                            onPressed: () async {
                              Navigator.of(context).pop();
                              await widget.onEditClub(club);
                            },
                            icon: const Icon(Icons.edit_outlined,
                                color: AppColors.primary),
                          ),
                        IconButton(
                          onPressed: () => Navigator.of(context).pop(),
                          icon: const Icon(Icons.close_rounded),
                        ),
                      ],
                    ),
                  ),
                  const Divider(height: 1),
                  Expanded(
                    child: SingleChildScrollView(
                      padding: const EdgeInsets.all(24),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            club.description,
                            style: const TextStyle(fontSize: 14.5, height: 1.5),
                          ),
                          const SizedBox(height: 16),
                          Wrap(
                            spacing: 10,
                            runSpacing: 10,
                            children: [
                              if (club.status == 'approved')
                                ElevatedButton.icon(
                                  onPressed:
                                      _togglingFollow ? null : _toggleFollow,
                                  icon: Icon(
                                    club.isFollowing
                                        ? Icons.notifications_off_outlined
                                        : Icons.notifications_active_outlined,
                                    size: 18,
                                  ),
                                  label: Text(club.isFollowing
                                      ? 'Takibi Bırak'
                                      : 'Kulübü Takip Et'),
                                ),
                              if (_isOwner && club.status == 'approved')
                                OutlinedButton.icon(
                                  onPressed: () async {
                                    final created = await EventFormDialog.show(
                                      context,
                                      widget.appState,
                                      preselectedClubId: club.id,
                                    );
                                    if (created != null) {
                                      await _load();
                                      if (mounted) {
                                        showAppSnack(context,
                                            'Kulüp etkinliği yayınlandı ve takipçilere bildirim gönderildi!');
                                      }
                                    }
                                  },
                                  icon: const Icon(Icons.add_rounded, size: 18),
                                  label:
                                      const Text('Kulüp Adına Etkinlik Yayınla'),
                                ),
                              OutlinedButton.icon(
                                onPressed: () => UserProfileDialog.show(
                                    context, widget.appState, club.ownerId),
                                icon: const Icon(Icons.person_outline_rounded,
                                    size: 18),
                                label: Text(
                                    'Kulüp Başkanı: ${widget.appState.displayNameForUser(club.ownerId)}'),
                              ),
                            ],
                          ),
                          const SizedBox(height: 24),
                          Text(
                            'Kulüp Etkinlikleri (${_events.length})',
                            style: const TextStyle(
                                fontSize: 16, fontWeight: FontWeight.w700),
                          ),
                          const SizedBox(height: 10),
                          if (_events.isEmpty)
                            const Text(
                              'Henüz yayınlanmış bir kulüp etkinliği bulunmuyor.',
                              style: TextStyle(color: AppColors.textSecondary),
                            )
                          else
                            ..._events.map(
                              (ev) => Card(
                                margin: const EdgeInsets.only(bottom: 10),
                                child: ListTile(
                                  onTap: () async {
                                    await EventDetailDialog.show(
                                      context,
                                      widget.appState,
                                      ev.id,
                                      initialEvent: ev,
                                    );
                                    _load();
                                  },
                                  leading: CircleAvatar(
                                    backgroundColor: AppColors.primarySoft,
                                    child: Icon(
                                      CampusCategories.iconFor(ev.category),
                                      color: AppColors.primary,
                                      size: 18,
                                    ),
                                  ),
                                  title: Text(
                                    ev.title,
                                    style: const TextStyle(
                                        fontWeight: FontWeight.w700),
                                  ),
                                  subtitle: Text(
                                    '${AppFormatters.formatDateStr(ev.startDate)} • ${ev.area ?? "Kampüs"}',
                                  ),
                                  trailing:
                                      const Icon(Icons.chevron_right_rounded),
                                ),
                              ),
                            ),
                          if (_followers.isNotEmpty) ...[
                            const SizedBox(height: 20),
                            Text(
                              'Takipçiler (${_followers.length})',
                              style: const TextStyle(
                                  fontSize: 15, fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 8),
                            Wrap(
                              spacing: 8,
                              runSpacing: 8,
                              children: _followers
                                  .map(
                                    (f) => ActionChip(
                                      label: Text(widget.appState
                                          .displayNameForUser(f.followerId)),
                                      onPressed: () => UserProfileDialog.show(
                                        context,
                                        widget.appState,
                                        f.followerId,
                                      ),
                                    ),
                                  )
                                  .toList(),
                            ),
                          ],
                        ],
                      ),
                    ),
                  ),
                ],
              ),
      ),
    );
  }
}
