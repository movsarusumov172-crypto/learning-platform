import Foundation

struct Specialization: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
}

/// Элемент каталога `GET /directions` (`backend/app/models/learning.py`).
struct Direction: Decodable, Hashable, Identifiable, Sendable {
    let id: String
    let title: String
    let specializations: [Specialization]
}
