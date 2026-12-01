import UIKit

/// Полупрозрачная плашка с системным индикатором поверх экрана. Блокирует нажатия,
/// пока идёт запрос.
final class LoadingOverlayView: UIView {
    private let indicator = UIActivityIndicatorView(style: .large)
    private let messageLabel = UILabel.make(.subheadline, color: .secondaryLabel)

    override init(frame: CGRect) {
        super.init(frame: frame)
        setUpLayout()
        alpha = 0
        isHidden = true
    }

    @available(*, unavailable)
    required init?(coder: NSCoder) {
        fatalError("Экран создаётся только в коде")
    }

    func setLoading(_ isLoading: Bool, message: String = L("Загрузка…")) {
        messageLabel.text = message
        if isLoading {
            isHidden = false
            indicator.startAnimating()
            UIAccessibility.post(notification: .announcement, argument: message)
            Motion.animate { self.alpha = 1 }
        } else {
            Motion.animate {
                self.alpha = 0
            }
            // Скрываем после анимации, иначе невидимая плашка продолжит перехватывать нажатия.
            let hideDelay = Motion.duration
            DispatchQueue.main.asyncAfter(deadline: .now() + hideDelay) { [weak self] in
                guard let self, self.alpha == 0 else { return }
                self.isHidden = true
                self.indicator.stopAnimating()
            }
        }
    }

    private func setUpLayout() {
        backgroundColor = .systemGroupedBackground.withAlphaComponent(0.85)

        let stack = UIStackView(arrangedSubviews: [indicator, messageLabel])
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = Layout.stackSpacing
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)

        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: safeAreaLayoutGuide.centerYAnchor)
        ])
    }
}
