import type { IconName } from "./icon-names";
import styles from "./icon.module.css";

/** Decorative: the text next to it or the button around it carries the meaning. */
export function Icon({ name }: { name: IconName }) {
  return (
    <svg className={styles.icon} aria-hidden="true">
      <use href={`/icons/sprite.svg#${name}`} />
    </svg>
  );
}
