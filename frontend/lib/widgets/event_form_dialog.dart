import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';

class EventFormDialog extends StatefulWidget {
  final AppState appState;
  final CampusEvent? existingEvent;
  final int? preselectedClubId;

  const EventFormDialog({
    Key? key,
    required this.appState,
    this.existingEvent,
    this.preselectedClubId,
  }) : super(key: key);

  static Future<CampusEvent?> show(
    BuildContext context,
    AppState appState, {
    CampusEvent? existingEvent,
    int? preselectedClubId,
  }) {
    return showDialog<CampusEvent>(
      context: context,
      builder: (_) => EventFormDialog(
        appState: appState,
        existingEvent: existingEvent,
        preselectedClubId: preselectedClubId,
      ),
    );
  }

  @override
  State<EventFormDialog> createState() => _EventFormDialogState();
}

class _EventFormDialogState extends State<EventFormDialog> {
  final _formKey = GlobalKey<FormState>();

  late final TextEditingController _titleCtrl;
  late final TextEditingController _descCtrl;
  late final TextEditingController _locationCtrl;
  late final TextEditingController _areaCtrl;
  late final TextEditingController _capacityCtrl;
  late final TextEditingController _latCtrl;
  late final TextEditingController _lngCtrl;
  late final TextEditingController _ageMinCtrl;
  late final TextEditingController _ageMaxCtrl;
  final TextEditingController _tagInputCtrl = TextEditingController();

  String _category = CampusCategories.all.first;
  String _joinMode = 'open';
  int? _selectedClubId;
  late DateTime _startDateTime;
  late DateTime _endDateTime;
  final List<String> _tags = [];

  List<Club> _myApprovedClubs = [];
  bool _submitting = false;

  bool get _isEditing => widget.existingEvent != null;

  @override
  void initState() {
    super.initState();
    final e = widget.existingEvent;
    _titleCtrl = TextEditingController(text: e?.title ?? '');
    _descCtrl = TextEditingController(text: e?.description ?? '');
    _locationCtrl = TextEditingController(text: e?.location ?? '');
    _areaCtrl = TextEditingController(text: e?.area ?? '');
    _capacityCtrl =
        TextEditingController(text: e != null ? e.capacity.toString() : '30');
    _latCtrl = TextEditingController(
        text: e?.latitude != null ? e!.latitude.toString() : '');
    _lngCtrl = TextEditingController(
        text: e?.longitude != null ? e!.longitude.toString() : '');
    _ageMinCtrl = TextEditingController(
        text: e?.ageMin != null ? e!.ageMin.toString() : '');
    _ageMaxCtrl = TextEditingController(
        text: e?.ageMax != null ? e!.ageMax.toString() : '');

    if (e != null) {
      if (CampusCategories.all.contains(e.category)) {
        _category = e.category;
      } else if (e.category.isNotEmpty) {
        _category = CampusCategories.all.first;
      }
      _joinMode = e.joinMode;
      _selectedClubId = e.clubId;
      _tags.addAll(e.tags);
      _startDateTime = e.startTime?.toLocal() ??
          DateTime.now().add(const Duration(days: 1, hours: 2));
      _endDateTime = e.endTime?.toLocal() ??
          _startDateTime.add(const Duration(hours: 2));
    } else {
      final base = DateTime.now().add(const Duration(days: 1));
      _startDateTime = DateTime(base.year, base.month, base.day, 15, 0);
      _endDateTime = DateTime(base.year, base.month, base.day, 17, 0);
      _selectedClubId = widget.preselectedClubId;
    }

    _loadMyApprovedClubs();
  }

  Future<void> _loadMyApprovedClubs() async {
    if (!widget.appState.isAuthenticated) return;
    try {
      final clubs = await widget.appState.api.getMyClubs();
      if (mounted) {
        setState(() {
          _myApprovedClubs =
              clubs.where((c) => c.status == 'approved').toList();
        });
      }
    } catch (_) {}
  }

  @override
  void dispose() {
    _titleCtrl.dispose();
    _descCtrl.dispose();
    _locationCtrl.dispose();
    _areaCtrl.dispose();
    _capacityCtrl.dispose();
    _latCtrl.dispose();
    _lngCtrl.dispose();
    _ageMinCtrl.dispose();
    _ageMaxCtrl.dispose();
    _tagInputCtrl.dispose();
    super.dispose();
  }

  void _addTag([String? raw]) {
    final text = (raw ?? _tagInputCtrl.text).trim().toLowerCase().replaceAll('#', '');
    if (text.isEmpty) return;
    if (!_tags.contains(text)) {
      setState(() {
        _tags.add(text);
      });
    }
    _tagInputCtrl.clear();
  }

  Future<void> _pickDateTime({required bool isStart}) async {
    final initial = isStart ? _startDateTime : _endDateTime;
    final date = await showDatePicker(
      context: context,
      initialDate: initial,
      firstDate: DateTime.now().subtract(const Duration(days: 1)),
      lastDate: DateTime.now().add(const Duration(days: 365 * 2)),
    );
    if (date == null || !mounted) return;

    final time = await showTimePicker(
      context: context,
      initialTime: TimeOfDay.fromDateTime(initial),
    );
    if (time == null || !mounted) return;

    final combined =
        DateTime(date.year, date.month, date.day, time.hour, time.minute);
    setState(() {
      if (isStart) {
        _startDateTime = combined;
        if (!_endDateTime.isAfter(_startDateTime)) {
          _endDateTime = _startDateTime.add(const Duration(hours: 2));
        }
      } else {
        _endDateTime = combined;
      }
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    if (!_endDateTime.isAfter(_startDateTime)) {
      showAppSnack(context, 'Bitiş zamanı başlangıç zamanından sonra olmalıdır.',
          isError: true);
      return;
    }

    final latStr = _latCtrl.text.trim();
    final lngStr = _lngCtrl.text.trim();
    if (latStr.isNotEmpty != lngStr.isNotEmpty) {
      showAppSnack(
        context,
        'Enlem (Latitude) ve Boylam (Longitude) birlikte girilmeli veya ikisi de boş bırakılmalıdır.',
        isError: true,
      );
      return;
    }

    double? lat;
    double? lng;
    if (latStr.isNotEmpty) {
      lat = double.tryParse(latStr);
      lng = double.tryParse(lngStr);
      if (lat == null || lng == null || lat < -90 || lat > 90 || lng < -180 || lng > 180) {
        showAppSnack(context, 'Geçerli koordinat değerleri giriniz.', isError: true);
        return;
      }
    }

    int? ageMin;
    int? ageMax;
    if (_ageMinCtrl.text.trim().isNotEmpty) {
      ageMin = int.tryParse(_ageMinCtrl.text.trim());
    }
    if (_ageMaxCtrl.text.trim().isNotEmpty) {
      ageMax = int.tryParse(_ageMaxCtrl.text.trim());
    }
    if (ageMin != null && ageMax != null && ageMin > ageMax) {
      showAppSnack(
          context, 'Minimum yaş maksimum yaştan büyük olamaz.',
          isError: true);
      return;
    }

    if (_tagInputCtrl.text.trim().isNotEmpty) {
      _addTag();
    }

    final payload = <String, dynamic>{
      'title': _titleCtrl.text.trim(),
      'description': _descCtrl.text.trim(),
      'location': _locationCtrl.text.trim(),
      'area': _areaCtrl.text.trim().isEmpty ? null : _areaCtrl.text.trim(),
      'latitude': lat,
      'longitude': lng,
      'category': _category,
      'start_time': _startDateTime.toUtc().toIso8601String(),
      'end_time': _endDateTime.toUtc().toIso8601String(),
      'capacity': int.parse(_capacityCtrl.text.trim()),
      'age_min': ageMin,
      'age_max': ageMax,
      'tags': _tags,
      'join_mode': _joinMode,
    };

    setState(() => _submitting = true);
    try {
      CampusEvent result;
      if (_isEditing) {
        result = await widget.appState.api
            .updateEvent(widget.existingEvent!.id, payload);
      } else if (_selectedClubId != null) {
        result = await widget.appState.api
            .createClubEvent(_selectedClubId!, payload);
      } else {
        result = await widget.appState.api.createEvent(payload);
      }
      if (mounted) {
        Navigator.of(context).pop(result);
      }
    } catch (e) {
      if (mounted) showAppSnack(context, e.toString(), isError: true);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Dialog(
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 640, maxHeight: 760),
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(24, 20, 16, 12),
              child: Row(
                children: [
                  Icon(
                    _isEditing
                        ? Icons.edit_calendar_rounded
                        : Icons.add_circle_outline_rounded,
                    color: AppColors.primary,
                  ),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      _isEditing ? 'Etkinliği Düzenle' : 'Yeni Kampüs Etkinliği Oluştur',
                      style: const TextStyle(
                        fontSize: 18,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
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
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      if (!_isEditing && _myApprovedClubs.isNotEmpty) ...[
                        DropdownButtonFormField<int?>(
                          value: _selectedClubId,
                          decoration: const InputDecoration(
                            labelText: 'Yayınlayan Hesap / Kulüp',
                            prefixIcon: Icon(Icons.groups_outlined),
                          ),
                          items: [
                            const DropdownMenuItem<int?>(
                              value: null,
                              child: Text('Bireysel Öğrenci Etkinliği'),
                            ),
                            ..._myApprovedClubs.map(
                              (club) => DropdownMenuItem<int?>(
                                value: club.id,
                                child: Text(
                                  'Kulüp: ${club.name}${club.isOfficial ? " (Official)" : ""}',
                                ),
                              ),
                            ),
                          ],
                          onChanged: (val) =>
                              setState(() => _selectedClubId = val),
                        ),
                        const SizedBox(height: 14),
                      ],
                      TextFormField(
                        controller: _titleCtrl,
                        decoration: const InputDecoration(
                          labelText: 'Etkinlik Başlığı *',
                          hintText: 'Örn: Flutter & AI Kampüs Workshop',
                          prefixIcon: Icon(Icons.title_rounded),
                        ),
                        validator: (v) => (v == null || v.trim().isEmpty)
                            ? 'Başlık zorunludur.'
                            : null,
                      ),
                      const SizedBox(height: 14),
                      TextFormField(
                        controller: _descCtrl,
                        maxLines: 3,
                        decoration: const InputDecoration(
                          labelText: 'Açıklama *',
                          hintText: 'Etkinlik içeriği, kimler katılabilir...',
                        ),
                        validator: (v) => (v == null || v.trim().isEmpty)
                            ? 'Açıklama zorunludur.'
                            : null,
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: DropdownButtonFormField<String>(
                              value: _category,
                              decoration: const InputDecoration(
                                labelText: 'Kategori *',
                                prefixIcon: Icon(Icons.category_outlined),
                              ),
                              items: CampusCategories.all
                                  .map((c) => DropdownMenuItem(
                                        value: c,
                                        child: Text(c),
                                      ))
                                  .toList(),
                              onChanged: (v) {
                                if (v != null) setState(() => _category = v);
                              },
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: DropdownButtonFormField<String>(
                              value: _joinMode,
                              decoration: const InputDecoration(
                                labelText: 'Katılım Modu *',
                                prefixIcon: Icon(Icons.how_to_reg_outlined),
                              ),
                              items: const [
                                DropdownMenuItem(
                                  value: 'open',
                                  child: Text('Açık Katılım (Anında Onay)'),
                                ),
                                DropdownMenuItem(
                                  value: 'request',
                                  child: Text('İstekli (Organizatör Onaylı)'),
                                ),
                              ],
                              onChanged: (v) {
                                if (v != null) setState(() => _joinMode = v);
                              },
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Container(
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: AppColors.primarySoft,
                          borderRadius: BorderRadius.circular(12),
                        ),
                        child: Row(
                          children: const [
                            Icon(Icons.shield_outlined,
                                size: 18, color: AppColors.primary),
                            SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                'Gizlilik Koruması: "Genel Bölge (Area)" herkese görünür; "Tam Konum/Adres" ve kesin saat yalnızca onaylı katılımcılara açılır.',
                                style: TextStyle(
                                  fontSize: 12,
                                  color: AppColors.primary,
                                  fontWeight: FontWeight.w500,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: TextFormField(
                              controller: _areaCtrl,
                              decoration: const InputDecoration(
                                labelText: 'Genel Bölge (Herkese Açık)',
                                hintText: 'Örn: Yeditepe 26 Ağustos Kampüsü',
                                prefixIcon: Icon(Icons.map_outlined),
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: TextFormField(
                              controller: _locationCtrl,
                              decoration: const InputDecoration(
                                labelText: 'Tam Adres / Salon (Gizli) *',
                                hintText: 'Örn: Mühendislik Binası A-304',
                                prefixIcon: Icon(Icons.place_outlined),
                              ),
                              validator: (v) => (v == null || v.trim().isEmpty)
                                  ? 'Tam konum zorunludur.'
                                  : null,
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: InkWell(
                              onTap: () => _pickDateTime(isStart: true),
                              borderRadius: BorderRadius.circular(12),
                              child: InputDecorator(
                                decoration: const InputDecoration(
                                  labelText: 'Başlangıç Zamanı *',
                                  prefixIcon: Icon(Icons.schedule_rounded),
                                ),
                                child: Text(
                                  AppFormatters.formatDateTime(_startDateTime),
                                  style: const TextStyle(fontSize: 13),
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: InkWell(
                              onTap: () => _pickDateTime(isStart: false),
                              borderRadius: BorderRadius.circular(12),
                              child: InputDecorator(
                                decoration: const InputDecoration(
                                  labelText: 'Bitiş Zamanı *',
                                  prefixIcon: Icon(Icons.event_available_rounded),
                                ),
                                child: Text(
                                  AppFormatters.formatDateTime(_endDateTime),
                                  style: const TextStyle(fontSize: 13),
                                ),
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: TextFormField(
                              controller: _capacityCtrl,
                              keyboardType: TextInputType.number,
                              decoration: const InputDecoration(
                                labelText: 'Kontenjan *',
                                prefixIcon: Icon(Icons.people_outline_rounded),
                              ),
                              validator: (v) {
                                final n = int.tryParse(v?.trim() ?? '');
                                if (n == null || n <= 0) {
                                  return 'Geçerli sayı girin (>0)';
                                }
                                return null;
                              },
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: TextFormField(
                              controller: _ageMinCtrl,
                              keyboardType: TextInputType.number,
                              decoration: const InputDecoration(
                                labelText: 'Min Yaş (Opsiyonel)',
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: TextFormField(
                              controller: _ageMaxCtrl,
                              keyboardType: TextInputType.number,
                              decoration: const InputDecoration(
                                labelText: 'Maks Yaş (Opsiyonel)',
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: TextFormField(
                              controller: _latCtrl,
                              keyboardType: const TextInputType.numberWithOptions(
                                  decimal: true, signed: true),
                              decoration: const InputDecoration(
                                labelText: 'Enlem / Latitude (Opsiyonel)',
                                hintText: '40.9728',
                              ),
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: TextFormField(
                              controller: _lngCtrl,
                              keyboardType: const TextInputType.numberWithOptions(
                                  decimal: true, signed: true),
                              decoration: const InputDecoration(
                                labelText: 'Boylam / Longitude (Opsiyonel)',
                                hintText: '29.1522',
                              ),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 14),
                      Row(
                        children: [
                          Expanded(
                            child: TextField(
                              controller: _tagInputCtrl,
                              onSubmitted: (_) => _addTag(),
                              decoration: const InputDecoration(
                                labelText: 'Etiketler (İlgi Alanı Eşleşmesi İçin)',
                                hintText: 'flutter, yapayzeka, basketbol...',
                                prefixIcon: Icon(Icons.tag_rounded),
                              ),
                            ),
                          ),
                          const SizedBox(width: 8),
                          OutlinedButton(
                            onPressed: () => _addTag(),
                            child: const Text('Ekle'),
                          ),
                        ],
                      ),
                      if (_tags.isNotEmpty) ...[
                        const SizedBox(height: 10),
                        Wrap(
                          spacing: 6,
                          runSpacing: 6,
                          children: _tags
                              .map(
                                (t) => Chip(
                                  label: Text('#$t'),
                                  backgroundColor: AppColors.primarySoft,
                                  labelStyle: const TextStyle(
                                    color: AppColors.primary,
                                    fontWeight: FontWeight.w600,
                                    fontSize: 12,
                                  ),
                                  onDeleted: () =>
                                      setState(() => _tags.remove(t)),
                                ),
                              )
                              .toList(),
                        ),
                      ],
                    ],
                  ),
                ),
              ),
            ),
            const Divider(height: 1),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 16),
              child: Row(
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  OutlinedButton(
                    onPressed:
                        _submitting ? null : () => Navigator.of(context).pop(),
                    child: const Text('İptal'),
                  ),
                  const SizedBox(width: 12),
                  ElevatedButton.icon(
                    onPressed: _submitting ? null : _submit,
                    icon: _submitting
                        ? const SizedBox(
                            width: 16,
                            height: 16,
                            child: CircularProgressIndicator(
                                strokeWidth: 2, color: Colors.white),
                          )
                        : const Icon(Icons.check_rounded, size: 18),
                    label: Text(
                        _isEditing ? 'Değişiklikleri Kaydet' : 'Etkinliği Yayınla'),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}
