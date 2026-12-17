import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/user_profile_dialog.dart';

class ProfileScreen extends StatefulWidget {
  final AppState appState;

  const ProfileScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  final _formKey = GlobalKey<FormState>();

  final _firstNameCtrl = TextEditingController();
  final _lastNameCtrl = TextEditingController();
  final _deptCtrl = TextEditingController();
  final _bioCtrl = TextEditingController();
  final _photoCtrl = TextEditingController();
  final _interestInputCtrl = TextEditingController();
  final _lookupUserCtrl = TextEditingController();
  final _blockUserCtrl = TextEditingController();

  int? _yearOfStudy;
  String? _birthDate; // YYYY-MM-DD
  bool _isProfilePublic = false;
  final List<String> _interests = [];

  List<UserFollow> _followers = [];
  List<UserFollow> _following = [];
  List<BlockedUser> _blockedUsers = [];

  bool _loading = true;
  bool _saving = false;

  static const List<String> _suggestedInterests = [
    'flutter',
    'yapayzeka',
    'yazılım',
    'basketbol',
    'müzik',
    'girişimcilik',
    'tasarım',
    'sinema',
    'robotik',
    'oyun',
  ];

  @override
  void initState() {
    super.initState();
    _loadAll();
  }

  @override
  void dispose() {
    _firstNameCtrl.dispose();
    _lastNameCtrl.dispose();
    _deptCtrl.dispose();
    _bioCtrl.dispose();
    _photoCtrl.dispose();
    _interestInputCtrl.dispose();
    _lookupUserCtrl.dispose();
    _blockUserCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadAll() async {
    setState(() => _loading = true);
    try {
      await widget.appState.reloadMyProfile();
      final p = widget.appState.myProfile;
      if (p != null) {
        _firstNameCtrl.text = p.firstName;
        _lastNameCtrl.text = p.lastName;
        _deptCtrl.text = p.department ?? '';
        _bioCtrl.text = p.bio ?? '';
        _photoCtrl.text = p.profilePhotoUrl ?? '';
        _yearOfStudy = p.yearOfStudy;
        _birthDate = p.birthDate;
        _isProfilePublic = p.isProfilePublic ?? false;
        _interests
          ..clear()
          ..addAll(p.interests);
      }

      final myId = widget.appState.currentUser!.id;
      _followers = await widget.appState.api.getUserFollowers(myId);
      _following = await widget.appState.api.getMyFollowingUsers();
      _blockedUsers = await widget.appState.api.getBlockedUsers();

      for (final f in _followers) {
        widget.appState.tryResolveUserProfile(f.followerId);
      }
      for (final f in _following) {
        widget.appState.tryResolveUserProfile(f.followingId);
      }
      await widget.appState.refreshFollowsAndBlocks();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _addInterest([String? raw]) {
    final val =
        (raw ?? _interestInputCtrl.text).trim().toLowerCase().replaceAll('#', '');
    if (val.isEmpty) return;
    if (_interests.length >= 20) {
      showAppSnack(context, 'En fazla 20 ilgi alanı ekleyebilirsiniz.',
          isError: true);
      return;
    }
    if (!_interests.contains(val)) {
      setState(() => _interests.add(val));
    }
    _interestInputCtrl.clear();
  }

  Future<void> _pickBirthDate() async {
    final initial = (_birthDate != null && DateTime.tryParse(_birthDate!) != null)
        ? DateTime.parse(_birthDate!)
        : DateTime(2003, 5, 15);
    final picked = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime(1950),
      lastDate: DateTime.now().subtract(const Duration(days: 1)),
    );
    if (picked != null) {
      setState(() => _birthDate = AppFormatters.toIsoDate(picked));
    }
  }

  Future<void> _saveProfile() async {
    if (!_formKey.currentState!.validate()) return;
    if (_interestInputCtrl.text.trim().isNotEmpty) {
      _addInterest();
    }

    setState(() => _saving = true);
    try {
      final payload = <String, dynamic>{
        'first_name': _firstNameCtrl.text.trim(),
        'last_name': _lastNameCtrl.text.trim(),
        'department':
            _deptCtrl.text.trim().isEmpty ? null : _deptCtrl.text.trim(),
        'year_of_study': _yearOfStudy,
        'birth_date': _birthDate,
        'bio': _bioCtrl.text.trim().isEmpty ? null : _bioCtrl.text.trim(),
        'profile_photo_url':
            _photoCtrl.text.trim().isEmpty ? null : _photoCtrl.text.trim(),
        'interests': _interests,
        'is_profile_public': _isProfilePublic,
      };
      await widget.appState.api.updateMyProfile(payload);
      await widget.appState.reloadMyProfile();
      if (mounted) {
        showAppSnack(context, 'Profil ve gizlilik ayarlarınız kaydedildi!');
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _unblock(int userId) async {
    try {
      await widget.appState.api.unblockUser(userId);
      await _loadAll();
      if (mounted) showAppSnack(context, 'Kullanıcı engeli kaldırıldı.');
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  Future<void> _manualBlock() async {
    final uid = int.tryParse(_blockUserCtrl.text.trim());
    if (uid == null || uid <= 0) return;
    try {
      await widget.appState.api.blockUser(uid);
      _blockUserCtrl.clear();
      await _loadAll();
      if (mounted) {
        showAppSnack(context, 'Kullanıcı #$uid sessizce engellendi.');
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) {
      return const Center(child: CircularProgressIndicator());
    }

    final user = widget.appState.currentUser!;

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        // Top Identity Card
        Card(
          child: Padding(
            padding: const EdgeInsets.all(22),
            child: Wrap(
              spacing: 16,
              runSpacing: 16,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                CircleAvatar(
                  radius: 34,
                  backgroundColor: AppColors.primarySoft,
                  backgroundImage: _photoCtrl.text.trim().isNotEmpty
                      ? NetworkImage(_photoCtrl.text.trim())
                      : null,
                  child: _photoCtrl.text.trim().isEmpty
                      ? Text(
                          user.initials,
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                            color: AppColors.primary,
                          ),
                        )
                      : null,
                ),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        Text(
                          '${_firstNameCtrl.text} ${_lastNameCtrl.text}',
                          style: const TextStyle(
                            fontSize: 22,
                            fontWeight: FontWeight.w800,
                          ),
                        ),
                        const SizedBox(width: 10),
                        StatusBadge(
                          label: 'ID #${user.id}',
                          bgColor: AppColors.surfaceAlt,
                          textColor: AppColors.textSecondary,
                        ),
                        if (widget.appState.isAdmin) ...[
                          const SizedBox(width: 8),
                          const StatusBadge(
                            label: 'Admin',
                            bgColor: AppColors.dangerSoft,
                            textColor: AppColors.danger,
                            icon: Icons.admin_panel_settings_rounded,
                          ),
                        ],
                      ],
                    ),
                    const SizedBox(height: 4),
                    Text(
                      user.email,
                      style: const TextStyle(color: AppColors.textSecondary),
                    ),
                    const SizedBox(height: 6),
                    Text(
                      '${_followers.length} Takipçi  •  ${_following.length} Takip Edilen',
                      style: const TextStyle(
                        fontWeight: FontWeight.w600,
                        fontSize: 13,
                        color: AppColors.primary,
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 20),

        // Profile Edit Form
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Form(
              key: _formKey,
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Profil Bilgileri & Gizlilik',
                    style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800),
                  ),
                  const SizedBox(height: 16),
                  SwitchListTile(
                    contentPadding: EdgeInsets.zero,
                    activeColor: AppColors.primary,
                    title: Text(
                      _isProfilePublic
                          ? 'Herkese Açık Profil (Diğer öğrenciler görebilir)'
                          : 'Gizli Profil (Yalnızca sen görebilirsin)',
                      style: const TextStyle(fontWeight: FontWeight.w700),
                    ),
                    subtitle: const Text(
                      'E-posta adresiniz ve doğum tarihiniz herkese açık profilde bile hiçbir zaman paylaşılmaz.',
                    ),
                    value: _isProfilePublic,
                    onChanged: (v) => setState(() => _isProfilePublic = v),
                  ),
                  const Divider(height: 24),
                  Row(
                    children: [
                      Expanded(
                        child: TextFormField(
                          controller: _firstNameCtrl,
                          decoration: const InputDecoration(labelText: 'Ad *'),
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Ad boş olamaz.'
                              : null,
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextFormField(
                          controller: _lastNameCtrl,
                          decoration:
                              const InputDecoration(labelText: 'Soyad *'),
                          validator: (v) => (v == null || v.trim().isEmpty)
                              ? 'Soyad boş olamaz.'
                              : null,
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        flex: 2,
                        child: TextFormField(
                          controller: _deptCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Bölüm / Fakülte',
                            hintText: 'Örn: Bilgisayar Mühendisliği',
                            prefixIcon: Icon(Icons.school_outlined),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: DropdownButtonFormField<int?>(
                          value: _yearOfStudy,
                          decoration:
                              const InputDecoration(labelText: 'Sınıf (1-6)'),
                          items: [
                            const DropdownMenuItem(
                                value: null, child: Text('Belirtilmedi')),
                            ...List.generate(
                              6,
                              (i) => DropdownMenuItem(
                                value: i + 1,
                                child: Text('${i + 1}. Sınıf'),
                              ),
                            ),
                          ],
                          onChanged: (v) => setState(() => _yearOfStudy = v),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  Row(
                    children: [
                      Expanded(
                        child: InkWell(
                          onTap: _pickBirthDate,
                          borderRadius: BorderRadius.circular(12),
                          child: InputDecorator(
                            decoration: const InputDecoration(
                              labelText: 'Doğum Tarihi (Yaş Kriterli Etkinlikler İçin)',
                              prefixIcon: Icon(Icons.cake_outlined),
                            ),
                            child: Row(
                              mainAxisAlignment: MainAxisAlignment.spaceBetween,
                              children: [
                                Text(_birthDate != null
                                    ? AppFormatters.formatDateStr(_birthDate!)
                                    : 'Seçilmedi'),
                                if (_birthDate != null)
                                  InkWell(
                                    onTap: () =>
                                        setState(() => _birthDate = null),
                                    child: const Icon(Icons.clear_rounded,
                                        size: 16),
                                  ),
                              ],
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(width: 12),
                      Expanded(
                        child: TextFormField(
                          controller: _photoCtrl,
                          decoration: const InputDecoration(
                            labelText: 'Profil Fotoğrafı URL',
                            prefixIcon: Icon(Icons.image_outlined),
                          ),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  TextFormField(
                    controller: _bioCtrl,
                    maxLines: 3,
                    maxLength: 500,
                    decoration: const InputDecoration(
                      labelText: 'Biyografi (Maks. 500 karakter)',
                      hintText: 'Kendinden ve kampüs ilgi alanlarından bahset...',
                    ),
                  ),
                  const SizedBox(height: 10),
                  const Text(
                    'İlgi Alanları (Etkinlik Eşleşme Puanını Belirler - Maks. 20)',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13.5),
                  ),
                  const SizedBox(height: 8),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: _interestInputCtrl,
                          onSubmitted: (_) => _addInterest(),
                          decoration: const InputDecoration(
                            hintText: 'Yeni ilgi alanı yazıp Enter\'a basın...',
                            prefixIcon: Icon(Icons.auto_awesome_outlined),
                          ),
                        ),
                      ),
                      const SizedBox(width: 8),
                      OutlinedButton(
                        onPressed: () => _addInterest(),
                        child: const Text('Ekle'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 6,
                    runSpacing: 6,
                    children: _suggestedInterests
                        .where((s) => !_interests.contains(s))
                        .map(
                          (s) => ActionChip(
                            label: Text('+ #$s',
                                style: const TextStyle(fontSize: 12)),
                            onPressed: () => _addInterest(s),
                          ),
                        )
                        .toList(),
                  ),
                  if (_interests.isNotEmpty) ...[
                    const SizedBox(height: 12),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      children: _interests
                          .map(
                            (tag) => Chip(
                              label: Text('#$tag'),
                              backgroundColor: AppColors.primarySoft,
                              labelStyle: const TextStyle(
                                color: AppColors.primary,
                                fontWeight: FontWeight.w700,
                              ),
                              onDeleted: () =>
                                  setState(() => _interests.remove(tag)),
                            ),
                          )
                          .toList(),
                    ),
                  ],
                  const SizedBox(height: 20),
                  Align(
                    alignment: Alignment.centerRight,
                    child: ElevatedButton.icon(
                      onPressed: _saving ? null : _saveProfile,
                      icon: _saving
                          ? const SizedBox(
                              width: 16,
                              height: 16,
                              child: CircularProgressIndicator(
                                  strokeWidth: 2, color: Colors.white),
                            )
                          : const Icon(Icons.save_outlined, size: 18),
                      label: const Text('Profili Kaydet'),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
        const SizedBox(height: 20),

        // Followers, Following & Student Lookup
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Takip Ağı & Öğrenci Profili Görüntüle',
                  style: TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                ),
                const SizedBox(height: 12),
                Row(
                  children: [
                    SizedBox(
                      width: 260,
                      child: TextField(
                        controller: _lookupUserCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          hintText: 'Öğrenci ID girin (Örn: 2)',
                          prefixIcon: Icon(Icons.person_search_outlined),
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    OutlinedButton(
                      onPressed: () {
                        final id = int.tryParse(_lookupUserCtrl.text.trim());
                        if (id != null && id > 0) {
                          UserProfileDialog.show(context, widget.appState, id);
                        }
                      },
                      child: const Text('Profili Aç'),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                Text(
                  'Takip Ettiklerim (${_following.length})',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                if (_following.isEmpty)
                  const Text('Henüz takip ettiğiniz bir öğrenci yok.',
                      style: TextStyle(color: AppColors.textSecondary))
                else
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _following
                        .map(
                          (f) => ActionChip(
                            avatar: const Icon(Icons.person_outline, size: 16),
                            label: Text(widget.appState
                                .displayNameForUser(f.followingId)),
                            onPressed: () async {
                              await UserProfileDialog.show(
                                  context, widget.appState, f.followingId);
                              _loadAll();
                            },
                          ),
                        )
                        .toList(),
                  ),
                const SizedBox(height: 16),
                Text(
                  'Takipçilerim (${_followers.length})',
                  style: const TextStyle(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 8),
                if (_followers.isEmpty)
                  const Text('Henüz takipçiniz yok.',
                      style: TextStyle(color: AppColors.textSecondary))
                else
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: _followers
                        .map(
                          (f) => ActionChip(
                            avatar: const Icon(Icons.person_outline, size: 16),
                            label: Text(widget.appState
                                .displayNameForUser(f.followerId)),
                            onPressed: () async {
                              await UserProfileDialog.show(
                                  context, widget.appState, f.followerId);
                              _loadAll();
                            },
                          ),
                        )
                        .toList(),
                  ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 20),

        // Ghost-Block Management
        Card(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: const [
                    Icon(Icons.visibility_off_outlined, color: AppColors.danger),
                    SizedBox(width: 8),
                    Text(
                      'Ghost-Block (Sessiz Engelleme) Yönetimi',
                      style:
                          TextStyle(fontSize: 17, fontWeight: FontWeight.w800),
                    ),
                  ],
                ),
                const SizedBox(height: 6),
                const Text(
                  'Engellediğiniz kullanıcıya bildirim gitmez; etkinlikleriniz, profiliniz ve grup sohbeti mesajlarınız karşılıklı gizlenir.',
                  style: TextStyle(color: AppColors.textSecondary, fontSize: 13),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    SizedBox(
                      width: 240,
                      child: TextField(
                        controller: _blockUserCtrl,
                        keyboardType: TextInputType.number,
                        decoration: const InputDecoration(
                          hintText: 'Engellenecek Kullanıcı ID',
                        ),
                      ),
                    ),
                    const SizedBox(width: 10),
                    OutlinedButton(
                      style: OutlinedButton.styleFrom(
                          foregroundColor: AppColors.danger),
                      onPressed: _manualBlock,
                      child: const Text('Sessiz Engelle'),
                    ),
                  ],
                ),
                const SizedBox(height: 14),
                if (_blockedUsers.isEmpty)
                  const Text('Engellenmiş kullanıcı bulunmuyor.',
                      style: TextStyle(color: AppColors.textSecondary))
                else
                  ..._blockedUsers.map(
                    (b) => ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: const CircleAvatar(
                        backgroundColor: AppColors.dangerSoft,
                        child: Icon(Icons.block_rounded,
                            color: AppColors.danger, size: 18),
                      ),
                      title: Text(
                          'Kullanıcı #${b.blockedId} (${widget.appState.displayNameForUser(b.blockedId)})'),
                      subtitle: Text(
                          'Engellenme: ${AppFormatters.formatDateTime(b.createdAt)}'),
                      trailing: OutlinedButton(
                        onPressed: () => _unblock(b.blockedId),
                        child: const Text('Engeli Kaldır'),
                      ),
                    ),
                  ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
