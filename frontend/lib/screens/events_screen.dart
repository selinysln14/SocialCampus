import 'package:flutter/material.dart';

import '../models/models.dart';
import '../state/app_state.dart';
import '../theme/app_theme.dart';
import '../widgets/event_detail_dialog.dart';
import '../widgets/event_form_dialog.dart';

class EventsScreen extends StatefulWidget {
  final AppState appState;

  const EventsScreen({Key? key, required this.appState}) : super(key: key);

  @override
  State<EventsScreen> createState() => _EventsScreenState();
}

class _EventsScreenState extends State<EventsScreen> {
  final TextEditingController _searchCtrl = TextEditingController();
  final TextEditingController _tagFilterCtrl = TextEditingController();

  List<CampusEvent> _events = [];
  bool _loading = true;
  String? _error;

  String? _selectedCategory;
  String? _selectedJoinMode; // null | 'open' | 'request'
  String _sort = 'relevance'; // 'relevance' | 'date'
  bool _includePast = false;
  DateTime? _dateFrom;
  DateTime? _dateTo;
  final List<String> _activeTags = [];

  @override
  void initState() {
    super.initState();
    _loadFeed();
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    _tagFilterCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadFeed() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await widget.appState.api.getEventFeed(
        q: _searchCtrl.text,
        category: _selectedCategory,
        tags: _activeTags.isEmpty ? null : _activeTags,
        dateFrom: _dateFrom != null ? AppFormatters.toIsoDate(_dateFrom!) : null,
        dateTo: _dateTo != null ? AppFormatters.toIsoDate(_dateTo!) : null,
        joinMode: _selectedJoinMode,
        includePast: _includePast,
        sort: _sort,
        limit: 60,
      );
      if (mounted) {
        setState(() {
          _events = list;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
        });
      }
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _resetFilters() {
    _searchCtrl.clear();
    _tagFilterCtrl.clear();
    setState(() {
      _selectedCategory = null;
      _selectedJoinMode = null;
      _sort = 'relevance';
      _includePast = false;
      _dateFrom = null;
      _dateTo = null;
      _activeTags.clear();
    });
    _loadFeed();
  }

  Future<void> _pickDateRange() async {
    final now = DateTime.now();
    final picked = await showDateRangePicker(
      context: context,
      firstDate: now.subtract(const Duration(days: 365)),
      lastDate: now.add(const Duration(days: 365 * 2)),
      initialDateRange: (_dateFrom != null && _dateTo != null)
          ? DateTimeRange(start: _dateFrom!, end: _dateTo!)
          : null,
    );
    if (picked != null) {
      setState(() {
        _dateFrom = picked.start;
        _dateTo = picked.end;
      });
      _loadFeed();
    }
  }

  Future<void> _openCreateEvent() async {
    if (!widget.appState.isAuthenticated) {
      widget.appState.exitGuestMode();
      return;
    }
    final created = await EventFormDialog.show(context, widget.appState);
    if (created != null) {
      if (mounted) {
        showAppSnack(context, 'Etkinlik başarıyla yayınlandı!');
      }
      await _loadFeed();
    }
  }

  @override
  Widget build(BuildContext context) {
    final interests = widget.appState.myProfile?.interests ?? const <String>[];

    return RefreshIndicator(
      onRefresh: _loadFeed,
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          // Top Welcome & Smart Matching Banner
          Container(
            padding: const EdgeInsets.all(22),
            decoration: BoxDecoration(
              gradient: const LinearGradient(
                colors: [Color(0xFF1E3A8A), Color(0xFF2563EB)],
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
              ),
              borderRadius: BorderRadius.circular(20),
            ),
            child: Wrap(
              alignment: WrapAlignment.spaceBetween,
              crossAxisAlignment: WrapCrossAlignment.center,
              runSpacing: 14,
              spacing: 16,
              children: [
                ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 560),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Text(
                        'Kampüs Etkinlik Akışı',
                        style: TextStyle(
                          color: Colors.white,
                          fontSize: 24,
                          fontWeight: FontWeight.w800,
                        ),
                      ),
                      const SizedBox(height: 6),
                      Text(
                        widget.appState.isAuthenticated
                            ? (interests.isNotEmpty
                                ? 'İlgi alanların (${interests.map((e) => "#$e").join(", ")}) ile eşleşen etkinlikler en üstte listeleniyor.'
                                : 'Profiline ilgi alanlarını ekleyerek sana en uygun etkinliklerin üstte çıkmasını sağlayabilirsin!')
                            : 'Misafir görünümündesiniz. Etkinliklere katılmak ve tam adresleri görmek için giriş yapın.',
                        style: TextStyle(
                          color: Colors.white.withOpacity(0.88),
                          fontSize: 13.5,
                          height: 1.4,
                        ),
                      ),
                    ],
                  ),
                ),
                Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    if (widget.appState.isAuthenticated && interests.isEmpty)
                      Padding(
                        padding: const EdgeInsets.only(right: 10),
                        child: OutlinedButton.icon(
                          style: OutlinedButton.styleFrom(
                            foregroundColor: Colors.white,
                            side: const BorderSide(color: Colors.white54),
                          ),
                          onPressed: () => widget.appState.setNavIndex(4),
                          icon: const Icon(Icons.auto_awesome_rounded, size: 16),
                          label: const Text('İlgi Alanı Ekle'),
                        ),
                      ),
                    ElevatedButton.icon(
                      style: ElevatedButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: AppColors.primary,
                      ),
                      onPressed: _openCreateEvent,
                      icon: const Icon(Icons.add_rounded, size: 20),
                      label: Text(widget.appState.isAuthenticated
                          ? 'Etkinlik Oluştur'
                          : 'Giriş Yap'),
                    ),
                  ],
                ),
              ],
            ),
          ),
          const SizedBox(height: 20),

          // Search & Filter Card
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Wrap(
                    spacing: 12,
                    runSpacing: 12,
                    crossAxisAlignment: WrapCrossAlignment.center,
                    children: [
                      SizedBox(
                        width: 300,
                        child: TextField(
                          controller: _searchCtrl,
                          onSubmitted: (_) => _loadFeed(),
                          decoration: InputDecoration(
                            hintText: 'Başlık, açıklama veya bölge ara...',
                            prefixIcon: const Icon(Icons.search_rounded),
                            suffixIcon: _searchCtrl.text.isNotEmpty
                                ? IconButton(
                                    icon: const Icon(Icons.clear_rounded,
                                        size: 18),
                                    onPressed: () {
                                      _searchCtrl.clear();
                                      _loadFeed();
                                    },
                                  )
                                : null,
                          ),
                        ),
                      ),
                      SizedBox(
                        width: 190,
                        child: DropdownButtonFormField<String?>(
                          value: _selectedJoinMode,
                          decoration: const InputDecoration(
                            labelText: 'Katılım Modu',
                          ),
                          items: const [
                            DropdownMenuItem(value: null, child: Text('Tümü')),
                            DropdownMenuItem(
                                value: 'open', child: Text('Açık Katılım')),
                            DropdownMenuItem(
                                value: 'request', child: Text('Onaylı Katılım')),
                          ],
                          onChanged: (v) {
                            setState(() => _selectedJoinMode = v);
                            _loadFeed();
                          },
                        ),
                      ),
                      SizedBox(
                        width: 205,
                        child: DropdownButtonFormField<String>(
                          value: _sort,
                          decoration: const InputDecoration(
                            labelText: 'Sıralama',
                          ),
                          items: const [
                            DropdownMenuItem(
                                value: 'relevance',
                                child: Text('İlgi Alanı Eşleşmesi')),
                            DropdownMenuItem(
                                value: 'date', child: Text('Yaklaşan Tarih')),
                          ],
                          onChanged: (v) {
                            if (v != null) {
                              setState(() => _sort = v);
                              _loadFeed();
                            }
                          },
                        ),
                      ),
                      OutlinedButton.icon(
                        onPressed: _pickDateRange,
                        icon: const Icon(Icons.date_range_rounded, size: 18),
                        label: Text(
                          (_dateFrom != null && _dateTo != null)
                              ? '${AppFormatters.toIsoDate(_dateFrom!)} → ${AppFormatters.toIsoDate(_dateTo!)}'
                              : 'Tarih Aralığı',
                        ),
                      ),
                      Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          Switch(
                            value: _includePast,
                            activeColor: AppColors.primary,
                            onChanged: (v) {
                              setState(() => _includePast = v);
                              _loadFeed();
                            },
                          ),
                          const Text(
                            'Geçmişi Göster',
                            style: TextStyle(
                                fontSize: 13, color: AppColors.textSecondary),
                          ),
                        ],
                      ),
                      ElevatedButton(
                        onPressed: _loadFeed,
                        child: const Text('Filtrele'),
                      ),
                      TextButton(
                        onPressed: _resetFilters,
                        child: const Text('Sıfırla'),
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  // Category filter chips
                  SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: Row(
                      children: [
                        _categoryChip(null, 'Tüm Kategoriler'),
                        ...CampusCategories.all
                            .map((c) => _categoryChip(c, c))
                            .toList(),
                      ],
                    ),
                  ),
                  if (_activeTags.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      crossAxisAlignment: WrapCrossAlignment.center,
                      children: [
                        const Text(
                          'Etiket Filtresi:',
                          style: TextStyle(
                              fontSize: 12,
                              fontWeight: FontWeight.w600,
                              color: AppColors.textSecondary),
                        ),
                        ..._activeTags.map(
                          (tag) => Chip(
                            label: Text('#$tag'),
                            backgroundColor: AppColors.primarySoft,
                            labelStyle: const TextStyle(
                                color: AppColors.primary, fontSize: 12),
                            onDeleted: () {
                              setState(() => _activeTags.remove(tag));
                              _loadFeed();
                            },
                          ),
                        ),
                      ],
                    ),
                  ],
                ],
              ),
            ),
          ),
          const SizedBox(height: 20),

          // Events Grid / States
          if (_loading)
            const Padding(
              padding: EdgeInsets.symmetric(vertical: 64),
              child: Center(child: CircularProgressIndicator()),
            )
          else if (_error != null)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(32),
                child: Column(
                  children: [
                    const Icon(Icons.cloud_off_rounded,
                        size: 44, color: AppColors.danger),
                    const SizedBox(height: 12),
                    Text(_error!, textAlign: TextAlign.center),
                    const SizedBox(height: 14),
                    ElevatedButton(
                      onPressed: _loadFeed,
                      child: const Text('Tekrar Dene'),
                    ),
                  ],
                ),
              ),
            )
          else if (_events.isEmpty)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(48),
                child: Column(
                  children: [
                    const Icon(Icons.event_note_rounded,
                        size: 52, color: AppColors.textMuted),
                    const SizedBox(height: 14),
                    const Text(
                      'Aradığınız kriterlere uygun etkinlik bulunamadı',
                      style:
                          TextStyle(fontSize: 17, fontWeight: FontWeight.w700),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'Filtreleri sıfırlayabilir veya hemen yeni bir kampüs etkinliği başlatabilirsiniz.',
                      style: TextStyle(color: AppColors.textSecondary),
                    ),
                    const SizedBox(height: 18),
                    ElevatedButton.icon(
                      onPressed: _openCreateEvent,
                      icon: const Icon(Icons.add_rounded),
                      label: const Text('İlk Etkinliği Sen Oluştur'),
                    ),
                  ],
                ),
              ),
            )
          else
            LayoutBuilder(
              builder: (context, constraints) {
                final cols = constraints.maxWidth >= 1060
                    ? 3
                    : (constraints.maxWidth >= 680 ? 2 : 1);
                const spacing = 16.0;
                final itemWidth =
                    (constraints.maxWidth - (cols - 1) * spacing) / cols;

                return Wrap(
                  spacing: spacing,
                  runSpacing: spacing,
                  children: _events
                      .map((ev) => SizedBox(
                            width: itemWidth,
                            child: _buildEventCard(ev),
                          ))
                      .toList(),
                );
              },
            ),
        ],
      ),
    );
  }

  Widget _categoryChip(String? value, String label) {
    final selected = _selectedCategory == value;
    return Padding(
      padding: const EdgeInsets.only(right: 8),
      child: ChoiceChip(
        label: Text(label),
        selected: selected,
        selectedColor: AppColors.primary,
        backgroundColor: AppColors.surfaceAlt,
        labelStyle: TextStyle(
          color: selected ? Colors.white : AppColors.textPrimary,
          fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
          fontSize: 12.5,
        ),
        onSelected: (_) {
          setState(() => _selectedCategory = value);
          _loadFeed();
        },
      ),
    );
  }

  Widget _buildEventCard(CampusEvent ev) {
    final club =
        ev.clubId != null ? widget.appState.clubsById[ev.clubId!] : null;

    return Card(
      child: InkWell(
        borderRadius: BorderRadius.circular(16),
        onTap: () async {
          final changed = await EventDetailDialog.show(
            context,
            widget.appState,
            ev.id,
            initialEvent: ev,
          );
          if (changed == true) {
            _loadFeed();
          }
        },
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              // Badges row
              Wrap(
                spacing: 6,
                runSpacing: 6,
                children: [
                  StatusBadge(
                    label: ev.category,
                    bgColor: AppColors.primarySoft,
                    textColor: AppColors.primary,
                    icon: CampusCategories.iconFor(ev.category),
                  ),
                  StatusBadge(
                    label: ev.isOpenJoin ? 'Açık Katılım' : 'Onaylı',
                    bgColor: ev.isOpenJoin
                        ? AppColors.successSoft
                        : AppColors.accentSoft,
                    textColor: ev.isOpenJoin
                        ? AppColors.success
                        : const Color(0xFFB45309),
                  ),
                  if (ev.matchScore > 0)
                    StatusBadge(
                      label: '${ev.matchScore} İlgi Eşleşmesi',
                      bgColor: AppColors.accentSoft,
                      textColor: const Color(0xFFB45309),
                      icon: Icons.auto_awesome_rounded,
                    ),
                ],
              ),
              if (club != null) ...[
                const SizedBox(height: 10),
                Row(
                  children: [
                    const Icon(Icons.groups_rounded,
                        size: 16, color: AppColors.purple),
                    const SizedBox(width: 6),
                    Flexible(
                      child: Text(
                        club.name,
                        overflow: TextOverflow.ellipsis,
                        style: const TextStyle(
                          fontSize: 12.5,
                          fontWeight: FontWeight.w700,
                          color: AppColors.purple,
                        ),
                      ),
                    ),
                    if (club.isOfficial) ...[
                      const SizedBox(width: 6),
                      const Icon(Icons.verified_rounded,
                          size: 15, color: AppColors.primary),
                    ],
                  ],
                ),
              ],
              const SizedBox(height: 12),
              Text(
                ev.title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 17,
                  fontWeight: FontWeight.w800,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                ev.description,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(
                  fontSize: 13.5,
                  color: AppColors.textSecondary,
                  height: 1.4,
                ),
              ),
              const SizedBox(height: 14),
              const Divider(height: 1),
              const SizedBox(height: 12),
              Row(
                children: [
                  const Icon(Icons.calendar_today_outlined,
                      size: 15, color: AppColors.textSecondary),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      ev.detailsVisible && ev.startTime != null
                          ? AppFormatters.formatDateTime(ev.startTime)
                          : AppFormatters.formatDateStr(ev.startDate),
                      style: const TextStyle(
                        fontSize: 12.5,
                        fontWeight: FontWeight.w600,
                        color: AppColors.textPrimary,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  Icon(
                    ev.detailsVisible
                        ? Icons.place_outlined
                        : Icons.lock_outline_rounded,
                    size: 15,
                    color: ev.detailsVisible
                        ? AppColors.success
                        : AppColors.textSecondary,
                  ),
                  const SizedBox(width: 6),
                  Expanded(
                    child: Text(
                      ev.detailsVisible && ev.location != null
                          ? ev.location!
                          : (ev.area != null
                              ? '${ev.area} (Tam konum gizli)'
                              : 'Kampüs (Tam konum onaylılara açık)'),
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: TextStyle(
                        fontSize: 12.5,
                        color: ev.detailsVisible
                            ? AppColors.success
                            : AppColors.textSecondary,
                        fontWeight: ev.detailsVisible
                            ? FontWeight.w600
                            : FontWeight.w500,
                      ),
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 6),
              Row(
                children: [
                  const Icon(Icons.people_outline_rounded,
                      size: 15, color: AppColors.textSecondary),
                  const SizedBox(width: 6),
                  Text(
                    'Kontenjan: ${ev.capacity}',
                    style: const TextStyle(
                        fontSize: 12, color: AppColors.textSecondary),
                  ),
                  if (ev.ageMin != null || ev.ageMax != null) ...[
                    const SizedBox(width: 10),
                    Text(
                      '• Yaş: ${ev.ageMin ?? 18}-${ev.ageMax ?? "+"}',
                      style: const TextStyle(
                          fontSize: 12, color: AppColors.textSecondary),
                    ),
                  ],
                ],
              ),
              if (ev.tags.isNotEmpty) ...[
                const SizedBox(height: 12),
                Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: ev.tags.take(4).map((t) {
                    final matched = ev.matchedTags.contains(t.toLowerCase());
                    return InkWell(
                      onTap: () {
                        if (!_activeTags.contains(t)) {
                          setState(() => _activeTags.add(t));
                          _loadFeed();
                        }
                      },
                      child: StatusBadge(
                        label: '#$t',
                        bgColor: matched
                            ? AppColors.accentSoft
                            : AppColors.surfaceAlt,
                        textColor: matched
                            ? const Color(0xFFB45309)
                            : AppColors.textSecondary,
                      ),
                    );
                  }).toList(),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
