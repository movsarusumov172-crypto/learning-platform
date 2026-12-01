import Foundation

struct Specialization: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
}

/// Форма ответа `GET /directions` в контракте не описана: здесь принят массив таких объектов.
struct Direction: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
    let specializations: [Specialization]
}
