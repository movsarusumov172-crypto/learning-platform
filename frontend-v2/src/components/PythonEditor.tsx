import { indentWithTab } from "@codemirror/commands";
import { python } from "@codemirror/lang-python";
import { indentUnit } from "@codemirror/language";
import { Compartment, EditorState, Transaction } from "@codemirror/state";
import { oneDark } from "@codemirror/theme-one-dark";
import { EditorView, keymap } from "@codemirror/view";
import { basicSetup } from "codemirror";
import { useEffect, useRef } from "react";

const MAX_SOURCE_LENGTH = 20_000;

type Props = {
  label: string;
  value: string;
  disabled: boolean;
  onChange: (source: string) => void;
};

function editing(disabled: boolean) {
  return [
    EditorState.readOnly.of(disabled),
    EditorView.editable.of(!disabled),
    EditorView.contentAttributes.of({ "aria-readonly": String(disabled) }),
  ];
}

export default function PythonEditor({ label, value, disabled, onChange }: Props) {
  const mount = useRef<HTMLDivElement>(null);
  const editor = useRef<EditorView | null>(null);
  const access = useRef(new Compartment());
  const latest = useRef({ value, disabled, onChange });
  useEffect(() => { latest.current = { value, disabled, onChange }; }, [value, disabled, onChange]);

  useEffect(() => {
    if (!mount.current) return;
    const view = new EditorView({
      parent: mount.current,
      doc: latest.current.value,
      extensions: [
        basicSetup,
        python(),
        oneDark,
        keymap.of([indentWithTab]),
        EditorState.tabSize.of(4),
        indentUnit.of("    "),
        access.current.of(editing(latest.current.disabled)),
        EditorView.contentAttributes.of({
          "aria-label": label,
          "aria-multiline": "true",
          spellcheck: "false",
          autocapitalize: "off",
          autocomplete: "off",
          autocorrect: "off",
        }),
        EditorState.changeFilter.of((transaction) => transaction.newDoc.length <= MAX_SOURCE_LENGTH),
        EditorView.updateListener.of(({ docChanged, state }) => {
          if (!docChanged) return;
          const next = state.doc.toString();
          if (next !== latest.current.value) latest.current.onChange(next);
        }),
      ],
    });
    editor.current = view;
    return () => { view.destroy(); editor.current = null; };
  }, [label]);

  useEffect(() => {
    const view = editor.current;
    if (!view || value === view.state.doc.toString()) return;
    view.dispatch({
      changes: { from: 0, to: view.state.doc.length, insert: value },
      annotations: Transaction.addToHistory.of(false),
      filter: false,
    });
  }, [value]);

  useEffect(() => {
    editor.current?.dispatch({ effects: access.current.reconfigure(editing(disabled)) });
  }, [disabled]);

  return <div ref={mount} className="python-editor-mount" />;
}
