import { useId } from "react";
import { AlignLeft, FileText } from "lucide-react";
import "./generation-state.css";

type Props = {
  variant: "course" | "lesson";
  title: string;
  description: string;
  note?: string;
};

function DocumentLines() {
  return <div className="generation-lines"><i /><i /><i /><i /></div>;
}

export function GenerationState({ variant, title, description, note }: Props) {
  const headingId = useId();
  const Heading = variant === "course" ? "h1" : "h2";

  return (
    <section className={`generation-state generation-state--${variant}`} aria-labelledby={headingId}>
      <div className="generation-visual" aria-hidden="true">
        <div className="generation-paper generation-paper--source">
          <AlignLeft size={17} />
          <DocumentLines />
          <span className="generation-scan" />
        </div>
        <span className="generation-transfer"><i /><i /><i /></span>
        <div className="generation-paper generation-paper--result">
          <FileText size={17} />
          <DocumentLines />
        </div>
      </div>
      <div className="generation-message" role="status">
        <Heading id={headingId}>{title}</Heading>
        <p>{description}</p>
      </div>
      {note && <small>{note}</small>}
    </section>
  );
}
