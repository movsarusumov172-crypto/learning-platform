import UIKit

/// Минимальный разбор markdown: `**жирный**` и `` `код` ``. Остальную разметку контракт
/// называет подсказкой для отображения, поэтому она показывается как обычный текст.
enum InlineMarkdown {
    private static let boldMarker = "**"
    private static let codeMarker: Character = "`"

    static func attributedString(
        from markdown: String,
        style: UIFont.TextStyle,
        color: UIColor = .label
    ) -> NSAttributedString {
        let result = NSMutableAttributedString()
        var isBold = false
        var isCode = false
        var pendingText = ""

        func flushPendingText() {
            guard !pendingText.isEmpty else { return }
            let font: UIFont
            if isCode {
                font = .scaledMonospaced(style)
            } else {
                font = .scaled(style, weight: isBold ? .semibold : .regular)
            }
            result.append(
                NSAttributedString(
                    string: pendingText,
                    attributes: [.font: font, .foregroundColor: color]
                )
            )
            pendingText = ""
        }

        var index = markdown.startIndex
        while index < markdown.endIndex {
            if !isCode, markdown[index...].hasPrefix(boldMarker) {
                flushPendingText()
                isBold.toggle()
                index = markdown.index(index, offsetBy: boldMarker.count)
            } else if markdown[index] == codeMarker {
                flushPendingText()
                isCode.toggle()
                index = markdown.index(after: index)
            } else {
                pendingText.append(markdown[index])
                index = markdown.index(after: index)
            }
        }
        flushPendingText()
        return result
    }
}
