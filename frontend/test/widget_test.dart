import 'package:flutter_test/flutter_test.dart';
import 'package:social_campus/models/models.dart';

void main() {
  test('CampusEvent parses public and private fields accurately', () {
    final ev = CampusEvent.fromJson({
      'id': 1,
      'title': 'Flutter Kampüs Workshop',
      'description': 'Web ve mobil geliştirme atölyesi',
      'category': 'Teknoloji',
      'tags': ['flutter', 'dart'],
      'capacity': 40,
      'join_mode': 'open',
      'area': '26 Ağustos Kampüsü',
      'start_date': '2026-12-20',
      'organizer_id': 2,
      'details_visible': true,
      'location': 'Mühendislik A-304',
      'match_score': 2,
      'matched_tags': ['flutter', 'dart'],
    });
    expect(ev.title, 'Flutter Kampüs Workshop');
    expect(ev.detailsVisible, true);
    expect(ev.matchScore, 2);
  });
}
