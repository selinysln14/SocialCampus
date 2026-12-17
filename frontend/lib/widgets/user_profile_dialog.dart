import 'package:flutter/material.dart';

import '../models/models.dart';
import '../services/api_service.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';

class UserProfileDialog extends StatefulWidget {
  final AppState appState;
  final int userId;

  const UserProfileDialog({
    Key? key,
    required this.appState,
    required this.userId,
  }) : super(key: key);

  static Future<void> show(
      BuildContext context, AppState appState, int userId) {
    return showDialog(
      context: context,
      builder: (_) => UserProfileDialog(appState: appState, userId: userId),
    );
  }

  @override
  State<UserProfileDialog> createState() => _UserProfileDialogState();
}

class _UserProfileDialogState extends State<UserProfileDialog> {
  bool _loading = true;
  bool _actionLoading = false;
  UserProfile? _profile;
  String? _privateNotice;
  int _followersCount = 0;

  bool get _isMe =>
      widget.appState.currentUser != null &&
      widget.appState.currentUser!.id == widget.userId;

  bool get _isFollowing =>
      widget.appState.followingUserIds.contains(widget.userId);

  bool get _isBlocked =>
      widget.appState.blockedUserIds.contains(widget.userId);

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _privateNotice = null;
    });

    if (!widget.appState.isAuthenticated) {
      setState(() {
        _loading = false;
        _privateNotice =
            'Öğrenci profillerini görüntülemek için giriş yapmalısınız.';
      });
      return;
    }

    try {
      if (_isMe) {
        final meProf = await widget.appState.api.getMyProfile();
        _profile = meProf;
        widget.appState.rememberUserName(meProf.id, meProf.fullName);
      } else {
        final prof = await widget.appState.api.getUserProfile(widget.userId);
        _profile = prof;
        widget.appState.publicProfilesById[prof.id] = prof;
        widget.appState.rememberUserName(prof.id, prof.fullName);
      }
    } on ApiException catch (e) {
      if (e.statusCode == 404) {
        _privateNotice =
            'Bu öğrencinin profili gizli olarak ayarlanmış veya erişime kapalı.';
      } else {
        _privateNotice = e.message;
      }
    } catch (_) {
      _privateNotice = 'Profil bilgileri alınamadı.';
    }

    try {
      final followers =
          await widget.appState.api.getUserFollowers(widget.userId);
      _followersCount = followers.length;
    } catch (_) {}

    if (mounted) {
      setState(() {
        _loading = false;
      });
    }
  }

  Future<void> _toggleFollow() async {
    setState(() => _actionLoading = true);
    try {
      if (_isFollowing) {
        await widget.appState.api.unfollowUser(widget.userId);
        widget.appState.followingUserIds.remove(widget.userId);
        if (_followersCount > 0) _followersCount--;
        if (mounted) showAppSnack(context, 'Takipten çıkıldı.');
      } else {
        await widget.appState.api.followUser(widget.userId);
        widget.appState.followingUserIds.add(widget.userId);
        _followersCount++;
        if (mounted) showAppSnack(context, 'Öğrenci takip edildi.');
      }
      widget.appState.refreshFollowsAndBlocks();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _actionLoading = false);
    }
  }

  Future<void> _toggleBlock() async {
    setState(() => _actionLoading = true);
    try {
      if (_isBlocked) {
        await widget.appState.api.unblockUser(widget.userId);
        widget.appState.blockedUserIds.remove(widget.userId);
        if (mounted) showAppSnack(context, 'Engel kaldırıldı.');
      } else {
        await widget.appState.api.blockUser(widget.userId);
        widget.appState.blockedUserIds.add(widget.userId);
        widget.appState.followingUserIds.remove(widget.userId);
        if (mounted) {
          showAppSnack(
            context,
            'Kullanıcı sessizce engellendi (Ghost-Block aktif).',
          );
          Navigator.of(context).pop();
          return;
        }
      }
      widget.appState.refreshFollowsAndBlocks();
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _actionLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final fallbackName = widget.appState.displayNameForUser(widget.userId);
    final displayName = _profile?.fullName ?? fallbackName;

    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 480),
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: _loading
              ? const SizedBox(
                  height: 180,
                  child: Center(child: CircularProgressIndicator()),
                )
              : Column(
                  mainAxisSize: MainAxisSize.min,
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      children: [
                        CircleAvatar(
                          radius: 28,
                          backgroundColor: AppColors.primarySoft,
                          backgroundImage: (_profile?.profilePhotoUrl != null &&
                                  _profile!.profilePhotoUrl!.trim().isNotEmpty)
                              ? NetworkImage(_profile!.profilePhotoUrl!)
                              : null,
                          child: (_profile?.profilePhotoUrl == null ||
                                  _profile!.profilePhotoUrl!.trim().isEmpty)
                              ? Text(
                                  _profile?.initials ?? '#',
                                  style: const TextStyle(
                                    color: AppColors.primary,
                                    fontWeight: FontWeight.bold,
                                    fontSize: 18,
                                  ),
                                )
                              : null,
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                displayName,
                                style: const TextStyle(
                                  fontSize: 18,
                                  fontWeight: FontWeight.w700,
                                  color: AppColors.textPrimary,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                'Kullanıcı ID: #${widget.userId} • $_followersCount Takipçi',
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                            ],
                          ),
                        ),
                        IconButton(
                          onPressed: () => Navigator.of(context).pop(),
                          icon: const Icon(Icons.close_rounded),
                        ),
                      ],
                    ),
                    const SizedBox(height: 18),
                    if (_profile != null) ...[
                      if ((_profile!.department != null &&
                              _profile!.department!.isNotEmpty) ||
                          _profile!.yearOfStudy != null)
                        Container(
                          padding: const EdgeInsets.all(12),
                          decoration: BoxDecoration(
                            color: AppColors.surfaceAlt,
                            borderRadius: BorderRadius.circular(12),
                          ),
                          child: Row(
                            children: [
                              const Icon(Icons.school_outlined,
                                  size: 18, color: AppColors.primary),
                              const SizedBox(width: 8),
                              Expanded(
                                child: Text(
                                  [
                                    if (_profile!.department != null &&
                                        _profile!.department!.isNotEmpty)
                                      _profile!.department!,
                                    if (_profile!.yearOfStudy != null)
                                      '${_profile!.yearOfStudy}. Sınıf',
                                  ].join(' • '),
                                  style: const TextStyle(
                                    fontWeight: FontWeight.w600,
                                    color: AppColors.textPrimary,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      if (_profile!.bio != null &&
                          _profile!.bio!.trim().isNotEmpty) ...[
                        const SizedBox(height: 14),
                        const Text(
                          'Hakkında',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          _profile!.bio!,
                          style: const TextStyle(
                            fontSize: 14,
                            color: AppColors.textPrimary,
                            height: 1.4,
                          ),
                        ),
                      ],
                      if (_profile!.interests.isNotEmpty) ...[
                        const SizedBox(height: 14),
                        const Text(
                          'İlgi Alanları',
                          style: TextStyle(
                            fontSize: 12,
                            fontWeight: FontWeight.w700,
                            color: AppColors.textSecondary,
                          ),
                        ),
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 6,
                          runSpacing: 6,
                          children: _profile!.interests
                              .map(
                                (tag) => StatusBadge(
                                  label: '#$tag',
                                  bgColor: AppColors.primarySoft,
                                  textColor: AppColors.primary,
                                ),
                              )
                              .toList(),
                        ),
                      ],
                    ] else if (_privateNotice != null) ...[
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          color: AppColors.surfaceAlt,
                          borderRadius: BorderRadius.circular(12),
                          border: Border.all(color: AppColors.border),
                        ),
                        child: Row(
                          children: [
                            const Icon(Icons.lock_outline_rounded,
                                color: AppColors.textSecondary),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                _privateNotice!,
                                style: const TextStyle(
                                  fontSize: 13,
                                  color: AppColors.textSecondary,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    ],
                    if (widget.appState.isAuthenticated && !_isMe) ...[
                      const SizedBox(height: 22),
                      const Divider(),
                      const SizedBox(height: 12),
                      Wrap(
                        spacing: 10,
                        runSpacing: 10,
                        children: [
                          ElevatedButton.icon(
                            onPressed: _actionLoading ? null : _toggleFollow,
                            icon: Icon(
                              _isFollowing
                                  ? Icons.person_remove_outlined
                                  : Icons.person_add_alt_1_rounded,
                              size: 18,
                            ),
                            label: Text(
                                _isFollowing ? 'Takipten Çık' : 'Takip Et'),
                          ),
                          OutlinedButton.icon(
                            onPressed: _actionLoading
                                ? null
                                : () {
                                    Navigator.of(context).pop();
                                    widget.appState
                                        .openDirectChatWith(widget.userId);
                                  },
                            icon: const Icon(Icons.chat_bubble_outline_rounded,
                                size: 18),
                            label: const Text('Direkt Mesaj'),
                          ),
                          TextButton.icon(
                            onPressed: _actionLoading ? null : _toggleBlock,
                            style: TextButton.styleFrom(
                              foregroundColor: AppColors.danger,
                            ),
                            icon: Icon(
                              _isBlocked
                                  ? Icons.lock_open_rounded
                                  : Icons.visibility_off_outlined,
                              size: 18,
                            ),
                            label: Text(
                              _isBlocked
                                  ? 'Engeli Kaldır'
                                  : 'Ghost-Block (Engelle)',
                            ),
                          ),
                        ],
                      ),
                    ],
                  ],
                ),
        ),
      ),
    );
  }
}
