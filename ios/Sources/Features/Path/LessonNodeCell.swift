import UIKit

/// Где узел урока стоит на тропе и куда от него тянутся пунктирные линии.
struct LessonNodePlacement {
    /// Смещение центра узла от середины экрана; положительное — вправо.
    let offset: CGFloat
    /// Смещение соседних узлов. `nil` — соседа нет (начало этапа или конец карты).
    let previousOffset: CGFloat?
    let nextOffset: CGFloat?
    let isPreviousCompleted: Bool
}

extension LessonNodePlacement {
    /// Смещения узлов по кругу: тропа плавно виляет влево и вправо.
    private static let offsetPattern: [CGFloat] = [0, 0.6, 1, 0.6, 0, -0.6, -1, -0.6]
    private static let pathAmplitude: CGFloat = 96

    /// Смещение центра узла с номером `index` на тропе.
    static func offset(forLessonAt index: Int) -> CGFloat {
        offsetPattern[index % offsetPattern.count] * pathAmplitude
    }
}

/// Узел урока на карте: круг со статусом на извилистой тропе, название сбоку и пунктир
/// к соседним узлам. Пройденный урок — индиго с галочкой, текущий — салатовый с «играть»
/// и пульсирующим кольцом, закрытый — серый с замком.
final class LessonNodeCell: UITableViewCell {
    static let reuseIdentifier = "LessonNodeCell"

    private static let minimumRowHeight: CGFloat = 116
    private static let nodeSize: CGFloat = 76
    private static let haloSize: CGFloat = 92
    private static let haloBorderWidth: CGFloat = 3
    private static let haloPulseScale: CGFloat = 1.08
    private static let haloPulseKey = "haloPulse"
    private static let haloPulseSeconds: TimeInterval = 1.1
    private static let nodeSymbolPointSize: CGFloat = 28
    private static let titleGap: CGFloat = 10
    private static let rowInset: CGFloat = 8
    private static let dashLineWidth: CGFloat = 5
    private static let dashPattern: [NSNumber] = [1, 10]
    /// Узлы правее этого смещения подписываются слева, остальные справа.
    private static let leftTitleThreshold: CGFloat = 40

    private let haloView = UIView()
    private let nodeView = UIView()
    private let symbolView = UIImageView()
    private let titleLabel = UILabel.make(.headline)
    private let captionLabel = UILabel.make(.footnote, weight: .semibold, color: .secondaryLabel)
    private let textStack = UIStackView()
    private let upperLine = CAShapeLayer()
    private let lowerLine = CAShapeLayer()

    private var placement = LessonNodePlacement(
        offset: 0,
        previousOffset: nil,
        nextOffset: nil,
        isPreviousCompleted: false
    )
    private var isCompleted = false

    private var nodeCenterXConstraint = NSLayoutConstraint()
    private var titleOnRightConstraints: [NSLayoutConstraint] = []
    private var titleOnLeftConstraints: [NSLayoutConstraint] = []

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        setUpLayout()
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        haloView.layer.removeAnimation(forKey: Self.haloPulseKey)
    }

    /// Анимации слоя пропадают, когда ячейка уходит из окна или приложение — в фон.
    override func didMoveToWindow() {
        super.didMoveToWindow()
        if window != nil {
            startHaloPulse()
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        updateLines()
    }

    override func traitCollectionDidChange(_ previousTraitCollection: UITraitCollection?) {
        super.traitCollectionDidChange(previousTraitCollection)
        // CGColor не следит за светлой и тёмной темой сам.
        updateLineColors()
        haloView.layer.borderColor = Palette.accent.resolvedColor(with: traitCollection).cgColor
    }

    func configure(lesson: LessonSummary, placement: LessonNodePlacement) {
        self.placement = placement
        isCompleted = lesson.status == .completed

        titleLabel.text = lesson.title
        titleLabel.textColor = lesson.status == .locked ? .secondaryLabel : .label
        captionLabel.text = lesson.status.title
        captionLabel.textColor = lesson.status == .available || lesson.status == .inProgress
            ? Palette.accent
            : .secondaryLabel

        applyNodeStyle(for: lesson.status)
        applyTitleSide()

        let isOpenable = lesson.status == .available || lesson.status == .inProgress
        isAccessibilityElement = true
        accessibilityLabel = "\(lesson.title). \(lesson.status.title)"
        accessibilityTraits = isOpenable ? .button : .staticText

        haloView.layer.borderColor = Palette.accent.resolvedColor(with: traitCollection).cgColor
        updateLineColors()
        setNeedsLayout()
    }

    // MARK: - Оформление узла

    private func applyNodeStyle(for status: LessonAvailability) {
        let symbolName: String
        switch status {
        case .completed:
            nodeView.backgroundColor = Palette.buttonFill
            symbolView.tintColor = .white
            symbolName = SymbolName.nodeCompleted
        case .available, .inProgress:
            nodeView.backgroundColor = Palette.lime
            symbolView.tintColor = Palette.night
            symbolName = SymbolName.nodeStart
        case .locked:
            nodeView.backgroundColor = .tertiarySystemFill
            symbolView.tintColor = .tertiaryLabel
            symbolName = SymbolName.locked
        }

        let image = UIImage.symbol(symbolName, pointSize: Self.nodeSymbolPointSize)
        let boldConfiguration = UIImage.SymbolConfiguration(weight: .bold)
        symbolView.image = image.applyingSymbolConfiguration(boldConfiguration) ?? image

        let isCurrent = status == .available || status == .inProgress
        haloView.isHidden = !isCurrent
        haloView.layer.removeAnimation(forKey: Self.haloPulseKey)
        startHaloPulse()
    }

    /// Кольцо вокруг текущего урока слегка пульсирует; при «Уменьшении движения» стоит на месте.
    private func startHaloPulse() {
        guard !haloView.isHidden,
              !UIAccessibility.isReduceMotionEnabled,
              haloView.layer.animation(forKey: Self.haloPulseKey) == nil
        else { return }

        let pulse = CABasicAnimation(keyPath: "transform.scale")
        pulse.fromValue = 1
        pulse.toValue = Self.haloPulseScale
        pulse.duration = Self.haloPulseSeconds
        pulse.autoreverses = true
        pulse.repeatCount = .infinity
        pulse.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
        haloView.layer.add(pulse, forKey: Self.haloPulseKey)
    }

    /// Название стоит с той стороны узла, где больше места.
    private func applyTitleSide() {
        let isTitleOnLeft = placement.offset > Self.leftTitleThreshold
        nodeCenterXConstraint.constant = placement.offset

        NSLayoutConstraint.deactivate(titleOnRightConstraints + titleOnLeftConstraints)
        let titleConstraints = isTitleOnLeft ? titleOnLeftConstraints : titleOnRightConstraints
        NSLayoutConstraint.activate(titleConstraints)

        let alignment: NSTextAlignment = isTitleOnLeft ? .right : .left
        titleLabel.textAlignment = alignment
        captionLabel.textAlignment = alignment
        textStack.alignment = isTitleOnLeft ? .trailing : .leading
    }

    // MARK: - Пунктир

    private func updateLines() {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        defer { CATransaction.commit() }

        let centerX = contentView.bounds.midX
        let nodeCenter = CGPoint(x: centerX + placement.offset, y: contentView.bounds.midY)

        upperLine.path = nil
        if let previousOffset = placement.previousOffset {
            let edge = CGPoint(x: centerX + (placement.offset + previousOffset) / 2, y: 0)
            upperLine.path = Self.segment(from: edge, to: nodeCenter)
        }

        lowerLine.path = nil
        if let nextOffset = placement.nextOffset {
            let edge = CGPoint(
                x: centerX + (placement.offset + nextOffset) / 2,
                y: contentView.bounds.maxY
            )
            lowerLine.path = Self.segment(from: nodeCenter, to: edge)
        }
    }

    private static func segment(from start: CGPoint, to end: CGPoint) -> CGPath {
        let path = UIBezierPath()
        path.move(to: start)
        path.addLine(to: end)
        return path.cgPath
    }

    /// Пройденный отрезок — акцентный, дальше — серый.
    private func updateLineColors() {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        defer { CATransaction.commit() }

        let doneColor = Palette.accent.resolvedColor(with: traitCollection).cgColor
        let upcomingColor = UIColor.tertiaryLabel.resolvedColor(with: traitCollection).cgColor
        upperLine.strokeColor = placement.isPreviousCompleted ? doneColor : upcomingColor
        lowerLine.strokeColor = isCompleted ? doneColor : upcomingColor
    }

    private func styleLine(_ line: CAShapeLayer) {
        line.fillColor = nil
        line.lineWidth = Self.dashLineWidth
        line.lineCap = .round
        line.lineDashPattern = Self.dashPattern
        contentView.layer.insertSublayer(line, at: 0)
    }

    // MARK: - Сборка

    private func setUpLayout() {
        selectionStyle = .none
        backgroundColor = .clear
        styleLine(upperLine)
        styleLine(lowerLine)

        haloView.layer.borderWidth = Self.haloBorderWidth
        haloView.layer.cornerRadius = Self.haloSize / 2
        haloView.isUserInteractionEnabled = false
        haloView.translatesAutoresizingMaskIntoConstraints = false

        nodeView.layer.cornerRadius = Self.nodeSize / 2
        nodeView.isUserInteractionEnabled = false
        nodeView.translatesAutoresizingMaskIntoConstraints = false

        symbolView.contentMode = .center
        symbolView.translatesAutoresizingMaskIntoConstraints = false
        nodeView.addSubview(symbolView)

        textStack.axis = .vertical
        textStack.spacing = 2
        textStack.addArrangedSubview(titleLabel)
        textStack.addArrangedSubview(captionLabel)
        textStack.translatesAutoresizingMaskIntoConstraints = false

        contentView.addSubview(haloView)
        contentView.addSubview(nodeView)
        contentView.addSubview(textStack)

        nodeCenterXConstraint = nodeView.centerXAnchor.constraint(
            equalTo: contentView.centerXAnchor
        )
        let heightConstraint = contentView.heightAnchor.constraint(
            greaterThanOrEqualToConstant: Self.minimumRowHeight
        )
        // Строка растёт под крупный шрифт; минимальная высота не должна спорить с системной.
        heightConstraint.priority = .defaultHigh

        let margins = contentView.layoutMarginsGuide
        titleOnRightConstraints = [
            textStack.leadingAnchor.constraint(
                equalTo: haloView.trailingAnchor,
                constant: Self.titleGap
            ),
            textStack.trailingAnchor.constraint(lessThanOrEqualTo: margins.trailingAnchor)
        ]
        titleOnLeftConstraints = [
            textStack.trailingAnchor.constraint(
                equalTo: haloView.leadingAnchor,
                constant: -Self.titleGap
            ),
            textStack.leadingAnchor.constraint(greaterThanOrEqualTo: margins.leadingAnchor)
        ]

        NSLayoutConstraint.activate([
            heightConstraint,
            nodeCenterXConstraint,
            nodeView.centerYAnchor.constraint(equalTo: contentView.centerYAnchor),
            nodeView.widthAnchor.constraint(equalToConstant: Self.nodeSize),
            nodeView.heightAnchor.constraint(equalToConstant: Self.nodeSize),

            haloView.centerXAnchor.constraint(equalTo: nodeView.centerXAnchor),
            haloView.centerYAnchor.constraint(equalTo: nodeView.centerYAnchor),
            haloView.widthAnchor.constraint(equalToConstant: Self.haloSize),
            haloView.heightAnchor.constraint(equalToConstant: Self.haloSize),

            symbolView.centerXAnchor.constraint(equalTo: nodeView.centerXAnchor),
            symbolView.centerYAnchor.constraint(equalTo: nodeView.centerYAnchor),

            textStack.centerYAnchor.constraint(equalTo: nodeView.centerYAnchor),
            textStack.topAnchor.constraint(
                greaterThanOrEqualTo: contentView.topAnchor,
                constant: Self.rowInset
            ),
            textStack.bottomAnchor.constraint(
                lessThanOrEqualTo: contentView.bottomAnchor,
                constant: -Self.rowInset
            )
        ])
    }
}
