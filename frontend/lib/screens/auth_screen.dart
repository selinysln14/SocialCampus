import 'package:flutter/material.dart';

import '../state/app_state.dart';
import '../theme/app_theme.dart';

class AuthScreen extends StatefulWidget {
  final AppState appState;

  const AuthScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  int _mode = 0; // 0: Login, 1: Student Register, 2: Club Account Register
  bool _loading = false;
  bool _obscurePassword = true;

  final _formKey = GlobalKey<FormState>();

  final _emailCtrl = TextEditingController();
  final _passwordCtrl = TextEditingController();
  final _firstNameCtrl = TextEditingController();
  final _lastNameCtrl = TextEditingController();
  final _clubNameCtrl = TextEditingController();
  final _clubDescCtrl = TextEditingController();
  final _clubLogoCtrl = TextEditingController();
  String _clubCategory = CampusCategories.all.first;

  @override
  void dispose() {
    _emailCtrl.dispose();
    _passwordCtrl.dispose();
    _firstNameCtrl.dispose();
    _lastNameCtrl.dispose();
    _clubNameCtrl.dispose();
    _clubDescCtrl.dispose();
    _clubLogoCtrl.dispose();
    super.dispose();
  }

  Future<void> _quickDemoLogin(String email, String password) async {
    _emailCtrl.text = email;
    _passwordCtrl.text = password;
    setState(() {
      _mode = 0;
      _loading = true;
    });
    try {
      await widget.appState.login(email, password);
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() => _loading = true);
    try {
      if (_mode == 0) {
        await widget.appState.login(_emailCtrl.text, _passwordCtrl.text);
      } else if (_mode == 1) {
        await widget.appState.registerAndLogin(
          firstName: _firstNameCtrl.text,
          lastName: _lastNameCtrl.text,
          email: _emailCtrl.text,
          password: _passwordCtrl.text,
        );
        if (mounted) {
          showAppSnack(context, 'Hoş geldiniz! Öğrenci hesabınız oluşturuldu.');
        }
      } else {
        await widget.appState.registerClubAndLogin(
          firstName: _firstNameCtrl.text,
          lastName: _lastNameCtrl.text,
          email: _emailCtrl.text,
          password: _passwordCtrl.text,
          clubName: _clubNameCtrl.text,
          description: _clubDescCtrl.text,
          category: _clubCategory,
          logoUrl: _clubLogoCtrl.text,
        );
        if (mounted) {
          showAppSnack(
            context,
            'Kulüp hesabınız oluşturuldu ve kulüp başvurunuz Admin onayına gönderildi!',
          );
        }
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final width = MediaQuery.of(context).size.width;
    final isWide = width >= 940;

    return Scaffold(
      backgroundColor: AppColors.bg,
      body: Row(
        children: [
          if (isWide)
            Expanded(
              flex: 5,
              child: Container(
                padding: const EdgeInsets.all(56),
                decoration: const BoxDecoration(
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      Color(0xFF0F172A),
                      Color(0xFF1E3A8A),
                      Color(0xFF2563EB),
                    ],
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    Container(
                      padding: const EdgeInsets.symmetric(
                          horizontal: 14, vertical: 8),
                      decoration: BoxDecoration(
                        color: Colors.white.withOpacity(0.14),
                        borderRadius: BorderRadius.circular(999),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: const [
                          Icon(Icons.school_rounded,
                              color: Colors.white, size: 18),
                          SizedBox(width: 8),
                          Text(
                            'Yeditepe Üniversitesi Kampüs Ağı',
                            style: TextStyle(
                              color: Colors.white,
                              fontWeight: FontWeight.w600,
                              fontSize: 13,
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 28),
                    const Text(
                      'SocialCampus',
                      style: TextStyle(
                        color: Colors.white,
                        fontSize: 46,
                        fontWeight: FontWeight.w900,
                        letterSpacing: -1,
                      ),
                    ),
                    const SizedBox(height: 16),
                    Text(
                      'Kampüs etkinliklerini ilgi alanlarına göre keşfet, üniversite kulüplerine katıl, onaylı katılımcılarla canlı mesajlaş ve güvenle sosyalleş.',
                      style: TextStyle(
                        color: Colors.white.withOpacity(0.86),
                        fontSize: 17,
                        height: 1.55,
                      ),
                    ),
                    const SizedBox(height: 36),
                    _featureBullet(
                      Icons.auto_awesome_rounded,
                      'İlgi Alanı Eşleşmeli Akıllı Feed',
                      'Profilindeki ilgi alanlarına göre kişiselleştirilmiş etkinlik sıralaması.',
                    ),
                    const SizedBox(height: 18),
                    _featureBullet(
                      Icons.verified_rounded,
                      'Resmi Kulüpler & Admin Onayı',
                      'Official Club rozetli öğrenci kulüplerini takip et, anında bildirim al.',
                    ),
                    const SizedBox(height: 18),
                    _featureBullet(
                      Icons.shield_outlined,
                      'Gizlilik Kalkanı & Canlı WebSocket Sohbet',
                      'Kesin konum ve grup sohbeti yalnızca onaylı katılımcılara açılır; Ghost-Block ile tam güvenlik.',
                    ),
                  ],
                ),
              ),
            ),
          Expanded(
            flex: 6,
            child: Center(
              child: SingleChildScrollView(
                padding:
                    const EdgeInsets.symmetric(horizontal: 28, vertical: 36),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 480),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (!isWide) ...[
                        Row(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: const [
                            Icon(Icons.school_rounded,
                                color: AppColors.primary, size: 32),
                            SizedBox(width: 10),
                            Text(
                              'SocialCampus',
                              style: TextStyle(
                                fontSize: 28,
                                fontWeight: FontWeight.w900,
                                color: AppColors.textPrimary,
                              ),
                            ),
                          ],
                        ),
                        const SizedBox(height: 24),
                      ],
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(28),
                          child: Form(
                            key: _formKey,
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                // Mode selector
                                Container(
                                  padding: const EdgeInsets.all(4),
                                  decoration: BoxDecoration(
                                    color: AppColors.surfaceAlt,
                                    borderRadius: BorderRadius.circular(12),
                                  ),
                                  child: Row(
                                    children: [
                                      _modeTab(0, 'Giriş Yap'),
                                      _modeTab(1, 'Öğrenci Kaydı'),
                                      _modeTab(2, 'Kulüp Kaydı'),
                                    ],
                                  ),
                                ),
                                const SizedBox(height: 22),
                                Text(
                                  _mode == 0
                                      ? 'Hesabına Giriş Yap'
                                      : _mode == 1
                                          ? 'Yeni Öğrenci Hesabı'
                                          : 'Kulüp Hesabı & Başvuru',
                                  style: const TextStyle(
                                    fontSize: 21,
                                    fontWeight: FontWeight.w800,
                                    color: AppColors.textPrimary,
                                  ),
                                ),
                                const SizedBox(height: 6),
                                Text(
                                  _mode == 0
                                      ? '@std.yeditepe.edu.tr hesabınızla kampüse bağlanın.'
                                      : _mode == 1
                                          ? 'Yalnızca @std.yeditepe.edu.tr uzantılı öğrenci e-postaları kabul edilir.'
                                          : 'Kulüp sorumlusu öğrenci hesabınızı (@std.yeditepe.edu.tr) oluşturun ve kulübünüzü Admin onayına gönderin.',
                                  style: const TextStyle(
                                    fontSize: 13,
                                    color: AppColors.textSecondary,
                                  ),
                                ),
                                const SizedBox(height: 20),

                                if (_mode != 0) ...[
                                  Row(
                                    children: [
                                      Expanded(
                                        child: TextFormField(
                                          controller: _firstNameCtrl,
                                          decoration: const InputDecoration(
                                            labelText: 'Ad *',
                                            prefixIcon:
                                                Icon(Icons.person_outline),
                                          ),
                                          validator: (v) =>
                                              (v == null || v.trim().isEmpty)
                                                  ? 'Ad gerekli'
                                                  : null,
                                        ),
                                      ),
                                      const SizedBox(width: 12),
                                      Expanded(
                                        child: TextFormField(
                                          controller: _lastNameCtrl,
                                          decoration: const InputDecoration(
                                            labelText: 'Soyad *',
                                          ),
                                          validator: (v) =>
                                              (v == null || v.trim().isEmpty)
                                                  ? 'Soyad gerekli'
                                                  : null,
                                        ),
                                      ),
                                    ],
                                  ),
                                  const SizedBox(height: 14),
                                ],

                                TextFormField(
                                  controller: _emailCtrl,
                                  keyboardType: TextInputType.emailAddress,
                                  decoration: const InputDecoration(
                                    labelText: 'Öğrenci E-postası (@std.yeditepe.edu.tr) *',
                                    hintText: 'ornek@std.yeditepe.edu.tr',
                                    prefixIcon: Icon(Icons.alternate_email),
                                  ),
                                  validator: (v) {
                                    final val = v?.trim() ?? '';
                                    if (val.isEmpty) return 'E-posta zorunlu.';
                                    final parts = val.toLowerCase().split('@');
                                    if (parts.length != 2 ||
                                        parts[0].isEmpty ||
                                        parts[1] != 'std.yeditepe.edu.tr') {
                                      return 'Sadece @std.yeditepe.edu.tr uzantılı e-posta kabul edilir.';
                                    }
                                    return null;
                                  },
                                ),
                                const SizedBox(height: 14),

                                TextFormField(
                                  controller: _passwordCtrl,
                                  obscureText: _obscurePassword,
                                  onFieldSubmitted: (_) => _submit(),
                                  decoration: InputDecoration(
                                    labelText: 'Şifre *',
                                    hintText: _mode == 0
                                        ? 'Şifreniz'
                                        : 'En az 8 karakter',
                                    prefixIcon:
                                        const Icon(Icons.lock_outline_rounded),
                                    suffixIcon: IconButton(
                                      icon: Icon(
                                        _obscurePassword
                                            ? Icons.visibility_outlined
                                            : Icons.visibility_off_outlined,
                                      ),
                                      onPressed: () => setState(() =>
                                          _obscurePassword = !_obscurePassword),
                                    ),
                                  ),
                                  validator: (v) {
                                    if (v == null || v.isEmpty) {
                                      return 'Şifre zorunlu.';
                                    }
                                    if (_mode != 0 && v.length < 8) {
                                      return 'Şifre en az 8 karakter olmalıdır.';
                                    }
                                    return null;
                                  },
                                ),

                                if (_mode == 2) ...[
                                  const SizedBox(height: 18),
                                  const Divider(),
                                  const SizedBox(height: 12),
                                  const Text(
                                    'Kulüp Başvuru Bilgileri',
                                    style: TextStyle(
                                      fontWeight: FontWeight.w700,
                                      fontSize: 14,
                                      color: AppColors.primary,
                                    ),
                                  ),
                                  const SizedBox(height: 12),
                                  TextFormField(
                                    controller: _clubNameCtrl,
                                    decoration: const InputDecoration(
                                      labelText: 'Kulüp Adı *',
                                      hintText: 'Örn: Yeditepe Bilişim Kulübü',
                                      prefixIcon: Icon(Icons.groups_outlined),
                                    ),
                                    validator: (v) =>
                                        (v == null || v.trim().length < 2)
                                            ? 'En az 2 karakter girin.'
                                            : null,
                                  ),
                                  const SizedBox(height: 12),
                                  DropdownButtonFormField<String>(
                                    value: _clubCategory,
                                    decoration: const InputDecoration(
                                      labelText: 'Kategori',
                                      prefixIcon:
                                          Icon(Icons.category_outlined),
                                    ),
                                    items: CampusCategories.all
                                        .map((c) => DropdownMenuItem(
                                              value: c,
                                              child: Text(c),
                                            ))
                                        .toList(),
                                    onChanged: (v) {
                                      if (v != null) {
                                        setState(() => _clubCategory = v);
                                      }
                                    },
                                  ),
                                  const SizedBox(height: 12),
                                  TextFormField(
                                    controller: _clubDescCtrl,
                                    maxLines: 3,
                                    decoration: const InputDecoration(
                                      labelText: 'Kulüp Açıklaması *',
                                      hintText:
                                          'Kulübün vizyonu ve etkinlikleri...',
                                    ),
                                    validator: (v) =>
                                        (v == null || v.trim().isEmpty)
                                            ? 'Kulüp açıklaması zorunludur.'
                                            : null,
                                  ),
                                  const SizedBox(height: 12),
                                  TextFormField(
                                    controller: _clubLogoCtrl,
                                    decoration: const InputDecoration(
                                      labelText: 'Logo URL (Opsiyonel)',
                                      prefixIcon: Icon(Icons.image_outlined),
                                    ),
                                  ),
                                ],

                                const SizedBox(height: 22),
                                ElevatedButton(
                                  onPressed: _loading ? null : _submit,
                                  child: _loading
                                      ? const SizedBox(
                                          height: 20,
                                          width: 20,
                                          child: CircularProgressIndicator(
                                              strokeWidth: 2,
                                              color: Colors.white),
                                        )
                                      : Text(
                                          _mode == 0
                                              ? 'Giriş Yap'
                                              : _mode == 1
                                                  ? 'Kayıt Ol ve Başla'
                                                  : 'Kulüp Başvurusu Oluştur',
                                        ),
                                ),
                                const SizedBox(height: 12),
                                OutlinedButton.icon(
                                  onPressed: _loading
                                      ? null
                                      : () => widget.appState.enterGuestMode(),
                                  icon: const Icon(Icons.explore_outlined,
                                      size: 18),
                                  label: const Text(
                                      'Misafir Olarak Etkinliklere Göz At'),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ),
                      const SizedBox(height: 16),
                      // Quick Demo Accounts card
                      Card(
                        color: AppColors.surface,
                        child: Padding(
                          padding: const EdgeInsets.all(18),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                children: const [
                                  Icon(Icons.bolt_rounded,
                                      color: AppColors.accent, size: 18),
                                  SizedBox(width: 6),
                                  Text(
                                    'Canlı Test İçin Hazır Demo Hesaplar (Tek Tıkla Giriş)',
                                    style: TextStyle(
                                      fontSize: 12.5,
                                      fontWeight: FontWeight.w700,
                                      color: AppColors.textPrimary,
                                    ),
                                  ),
                                ],
                              ),
                              const SizedBox(height: 10),
                              Wrap(
                                spacing: 8,
                                runSpacing: 8,
                                children: [
                                  _demoChip(
                                    label: 'Öğrenci (Ayşe)',
                                    email: 'ayse.yilmaz@std.yeditepe.edu.tr',
                                    icon: Icons.person_outline,
                                    color: AppColors.primary,
                                  ),
                                  _demoChip(
                                    label: 'Öğrenci 2 (Mehmet)',
                                    email: 'mehmet.kaya@std.yeditepe.edu.tr',
                                    icon: Icons.person_outline,
                                    color: AppColors.secondary,
                                  ),
                                  _demoChip(
                                    label: 'Kulüp Başkanı (Zeynep)',
                                    email: 'zeynep.demir@std.yeditepe.edu.tr',
                                    icon: Icons.groups_outlined,
                                    color: AppColors.purple,
                                  ),
                                  _demoChip(
                                    label: 'Admin Paneli',
                                    email: 'admin@std.yeditepe.edu.tr',
                                    icon: Icons.admin_panel_settings_outlined,
                                    color: AppColors.danger,
                                  ),
                                ],
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _modeTab(int index, String title) {
    final active = _mode == index;
    return Expanded(
      child: InkWell(
        onTap: () => setState(() => _mode = index),
        borderRadius: BorderRadius.circular(9),
        child: Container(
          padding: const EdgeInsets.symmetric(vertical: 10),
          decoration: BoxDecoration(
            color: active ? AppColors.surface : Colors.transparent,
            borderRadius: BorderRadius.circular(9),
            boxShadow: active
                ? [
                    BoxShadow(
                      color: Colors.black.withOpacity(0.05),
                      blurRadius: 4,
                      offset: const Offset(0, 1),
                    )
                  ]
                : null,
          ),
          child: Text(
            title,
            textAlign: TextAlign.center,
            style: TextStyle(
              fontSize: 12.5,
              fontWeight: active ? FontWeight.w700 : FontWeight.w500,
              color: active ? AppColors.primary : AppColors.textSecondary,
            ),
          ),
        ),
      ),
    );
  }

  Widget _demoChip({
    required String label,
    required String email,
    required IconData icon,
    required Color color,
  }) {
    return ActionChip(
      avatar: Icon(icon, size: 15, color: color),
      backgroundColor: color.withOpacity(0.08),
      label: Text(
        label,
        style: TextStyle(
          color: color,
          fontWeight: FontWeight.w600,
          fontSize: 12,
        ),
      ),
      onPressed: _loading ? null : () => _quickDemoLogin(email, 'Campus123!'),
    );
  }

  Widget _featureBullet(IconData icon, String title, String subtitle) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(
            color: Colors.white.withOpacity(0.14),
            borderRadius: BorderRadius.circular(12),
          ),
          child: Icon(icon, color: Colors.white, size: 22),
        ),
        const SizedBox(width: 14),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                title,
                style: const TextStyle(
                  color: Colors.white,
                  fontWeight: FontWeight.w700,
                  fontSize: 15,
                ),
              ),
              const SizedBox(height: 3),
              Text(
                subtitle,
                style: TextStyle(
                  color: Colors.white.withOpacity(0.75),
                  fontSize: 13.5,
                  height: 1.4,
                ),
              ),
            ],
          ),
        ),
      ],
    );
  }
}
