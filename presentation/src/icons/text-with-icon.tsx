import { Icon } from "./icon";
import type { IconName } from "./icon-names";
import styles from "./text-with-icon.module.css";

/**
 * Text with an icon after it. The icon is glued to the last word, so a line break
 * can never leave the icon alone on the next line.
 */
export function TextWithIcon({ text, icon }: { text: string; icon?: IconName }) {
  if (!icon) return text;

  const lastSpace = text.lastIndexOf(" ");
  const head = text.slice(0, lastSpace + 1);
  const lastWord = text.slice(lastSpace + 1);
  return (
    <>
      {head}
      <span className={styles.lastWord}>
        {lastWord}
        <Icon name={icon} />
      </span>
    </>
  );
}
