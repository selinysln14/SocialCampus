class AppUser {
  final int id;
  final String firstName;
  final String lastName;
  final String email;
  final DateTime? createdAt;

  AppUser({
    required this.id,
    required this.firstName,
    required this.lastName,
    required this.email,
    this.createdAt,
  });

  String get fullName => '$firstName $lastName'.trim();

  String get initials {
    final f = firstName.isNotEmpty ? firstName[0].toUpperCase() : '';
    final l = lastName.isNotEmpty ? lastName[0].toUpperCase() : '';
    final res = '$f$l';
    return res.isEmpty ? '?' : res;
  }

  factory AppUser.fromJson(Map<String, dynamic> json) {
    return AppUser(
      id: (json['id'] as num).toInt(),
      firstName: (json['first_name'] ?? '') as String,
      lastName: (json['last_name'] ?? '') as String,
      email: (json['email'] ?? '') as String,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class UserProfile {
  final int id;
  final String firstName;
  final String lastName;
  final String? email;
  final String? department;
  final int? yearOfStudy;
  final String? birthDate; // YYYY-MM-DD
  final String? bio;
  final List<String> interests;
  final String? profilePhotoUrl;
  final bool? isProfilePublic;

  UserProfile({
    required this.id,
    required this.firstName,
    required this.lastName,
    this.email,
    this.department,
    this.yearOfStudy,
    this.birthDate,
    this.bio,
    required this.interests,
    this.profilePhotoUrl,
    this.isProfilePublic,
  });

  String get fullName => '$firstName $lastName'.trim();

  String get initials {
    final f = firstName.isNotEmpty ? firstName[0].toUpperCase() : '';
    final l = lastName.isNotEmpty ? lastName[0].toUpperCase() : '';
    final res = '$f$l';
    return res.isEmpty ? '?' : res;
  }

  factory UserProfile.fromJson(Map<String, dynamic> json) {
    final rawInterests = json['interests'];
    final parsedInterests = <String>[];
    if (rawInterests is List) {
      for (final item in rawInterests) {
        if (item != null) {
          parsedInterests.add(item.toString());
        }
      }
    }
    return UserProfile(
      id: (json['id'] as num).toInt(),
      firstName: (json['first_name'] ?? '') as String,
      lastName: (json['last_name'] ?? '') as String,
      email: json['email']?.toString(),
      department: json['department']?.toString(),
      yearOfStudy: json['year_of_study'] != null
          ? (json['year_of_study'] as num).toInt()
          : null,
      birthDate: json['birth_date']?.toString(),
      bio: json['bio']?.toString(),
      interests: parsedInterests,
      profilePhotoUrl: json['profile_photo_url']?.toString(),
      isProfilePublic: json['is_profile_public'] as bool?,
    );
  }
}

class CampusEvent {
  final int id;
  final String title;
  final String description;
  final String category;
  final List<String> tags;
  final int capacity;
  final String joinMode; // "open" | "request"
  final String? area;
  final String startDate; // YYYY-MM-DD
  final int? ageMin;
  final int? ageMax;
  final int organizerId;
  final int? clubId;
  final DateTime? createdAt;
  final bool detailsVisible;

  // Private fields (only visible to organizer & approved participants)
  final String? location;
  final double? latitude;
  final double? longitude;
  final DateTime? startTime;
  final DateTime? endTime;

  // Feed matching fields
  final int matchScore;
  final List<String> matchedTags;

  CampusEvent({
    required this.id,
    required this.title,
    required this.description,
    required this.category,
    required this.tags,
    required this.capacity,
    required this.joinMode,
    this.area,
    required this.startDate,
    this.ageMin,
    this.ageMax,
    required this.organizerId,
    this.clubId,
    this.createdAt,
    required this.detailsVisible,
    this.location,
    this.latitude,
    this.longitude,
    this.startTime,
    this.endTime,
    this.matchScore = 0,
    this.matchedTags = const [],
  });

  bool get isOpenJoin => joinMode == 'open';

  factory CampusEvent.fromJson(Map<String, dynamic> json) {
    List<String> parseList(dynamic raw) {
      if (raw is List) {
        return raw.map((e) => e.toString()).toList();
      }
      return <String>[];
    }

    return CampusEvent(
      id: (json['id'] as num).toInt(),
      title: (json['title'] ?? '') as String,
      description: (json['description'] ?? '') as String,
      category: (json['category'] ?? '') as String,
      tags: parseList(json['tags']),
      capacity: (json['capacity'] as num?)?.toInt() ?? 0,
      joinMode: (json['join_mode'] ?? 'open') as String,
      area: json['area']?.toString(),
      startDate: (json['start_date'] ?? '') as String,
      ageMin: json['age_min'] != null ? (json['age_min'] as num).toInt() : null,
      ageMax: json['age_max'] != null ? (json['age_max'] as num).toInt() : null,
      organizerId: (json['organizer_id'] as num).toInt(),
      clubId: json['club_id'] != null ? (json['club_id'] as num).toInt() : null,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
      detailsVisible: (json['details_visible'] as bool?) ?? false,
      location: json['location']?.toString(),
      latitude: json['latitude'] != null
          ? (json['latitude'] as num).toDouble()
          : null,
      longitude: json['longitude'] != null
          ? (json['longitude'] as num).toDouble()
          : null,
      startTime: json['start_time'] != null
          ? DateTime.tryParse(json['start_time'].toString())
          : null,
      endTime: json['end_time'] != null
          ? DateTime.tryParse(json['end_time'].toString())
          : null,
      matchScore: (json['match_score'] as num?)?.toInt() ?? 0,
      matchedTags: parseList(json['matched_tags']),
    );
  }
}

class EventParticipant {
  final int id;
  final int eventId;
  final int userId;
  final String status; // "pending" | "approved" | "rejected"
  final DateTime? createdAt;

  EventParticipant({
    required this.id,
    required this.eventId,
    required this.userId,
    required this.status,
    this.createdAt,
  });

  factory EventParticipant.fromJson(Map<String, dynamic> json) {
    return EventParticipant(
      id: (json['id'] as num).toInt(),
      eventId: (json['event_id'] as num).toInt(),
      userId: (json['user_id'] as num).toInt(),
      status: (json['status'] ?? '') as String,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class Club {
  final int id;
  final String name;
  final String description;
  final String? category;
  final String? logoUrl;
  final int ownerId;
  final String status; // "pending" | "approved" | "rejected"
  final bool isOfficial;
  final String? badge; // "Official Club" or null
  final int? approvedById;
  final DateTime? approvedAt;
  final DateTime? createdAt;
  final int followersCount;
  final bool isFollowing;

  Club({
    required this.id,
    required this.name,
    required this.description,
    this.category,
    this.logoUrl,
    required this.ownerId,
    required this.status,
    required this.isOfficial,
    this.badge,
    this.approvedById,
    this.approvedAt,
    this.createdAt,
    this.followersCount = 0,
    this.isFollowing = false,
  });

  factory Club.fromJson(Map<String, dynamic> json) {
    return Club(
      id: (json['id'] as num).toInt(),
      name: (json['name'] ?? '') as String,
      description: (json['description'] ?? '') as String,
      category: json['category']?.toString(),
      logoUrl: json['logo_url']?.toString(),
      ownerId: (json['owner_id'] as num).toInt(),
      status: (json['status'] ?? 'pending') as String,
      isOfficial: (json['is_official'] as bool?) ?? false,
      badge: json['badge']?.toString(),
      approvedById: json['approved_by_id'] != null
          ? (json['approved_by_id'] as num).toInt()
          : null,
      approvedAt: json['approved_at'] != null
          ? DateTime.tryParse(json['approved_at'].toString())
          : null,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
      followersCount: (json['followers_count'] as num?)?.toInt() ?? 0,
      isFollowing: (json['is_following'] as bool?) ?? false,
    );
  }
}

class ChatMessage {
  final int id;
  final int senderId;
  final int? recipientId;
  final int? eventId;
  final String content;
  final DateTime? createdAt;

  ChatMessage({
    required this.id,
    required this.senderId,
    this.recipientId,
    this.eventId,
    required this.content,
    this.createdAt,
  });

  factory ChatMessage.fromJson(Map<String, dynamic> json) {
    return ChatMessage(
      id: (json['id'] as num).toInt(),
      senderId: (json['sender_id'] as num).toInt(),
      recipientId: json['recipient_id'] != null
          ? (json['recipient_id'] as num).toInt()
          : null,
      eventId:
          json['event_id'] != null ? (json['event_id'] as num).toInt() : null,
      content: (json['content'] ?? '') as String,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class AppNotification {
  final int id;
  final int recipientId;
  final int? actorId;
  final String notificationType;
  final String title;
  final String message;
  final int? clubId;
  final int? eventId;
  final bool isRead;
  final DateTime? createdAt;

  AppNotification({
    required this.id,
    required this.recipientId,
    this.actorId,
    required this.notificationType,
    required this.title,
    required this.message,
    this.clubId,
    this.eventId,
    required this.isRead,
    this.createdAt,
  });

  factory AppNotification.fromJson(Map<String, dynamic> json) {
    return AppNotification(
      id: (json['id'] as num).toInt(),
      recipientId: (json['recipient_id'] as num).toInt(),
      actorId:
          json['actor_id'] != null ? (json['actor_id'] as num).toInt() : null,
      notificationType: (json['notification_type'] ?? '') as String,
      title: (json['title'] ?? '') as String,
      message: (json['message'] ?? '') as String,
      clubId: json['club_id'] != null ? (json['club_id'] as num).toInt() : null,
      eventId:
          json['event_id'] != null ? (json['event_id'] as num).toInt() : null,
      isRead: (json['is_read'] as bool?) ?? false,
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class BlockedUser {
  final int blockedId;
  final DateTime? createdAt;

  BlockedUser({required this.blockedId, this.createdAt});

  factory BlockedUser.fromJson(Map<String, dynamic> json) {
    return BlockedUser(
      blockedId: (json['blocked_id'] as num).toInt(),
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class UserFollow {
  final int followerId;
  final int followingId;
  final DateTime? createdAt;

  UserFollow({
    required this.followerId,
    required this.followingId,
    this.createdAt,
  });

  factory UserFollow.fromJson(Map<String, dynamic> json) {
    return UserFollow(
      followerId: (json['follower_id'] as num).toInt(),
      followingId: (json['following_id'] as num).toInt(),
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}

class ClubFollow {
  final int followerId;
  final int clubId;
  final DateTime? createdAt;

  ClubFollow({
    required this.followerId,
    required this.clubId,
    this.createdAt,
  });

  factory ClubFollow.fromJson(Map<String, dynamic> json) {
    return ClubFollow(
      followerId: (json['follower_id'] as num).toInt(),
      clubId: (json['club_id'] as num).toInt(),
      createdAt: json['created_at'] != null
          ? DateTime.tryParse(json['created_at'].toString())
          : null,
    );
  }
}
