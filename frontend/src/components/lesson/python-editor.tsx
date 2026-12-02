"use client";

import { useEffect, useRef } from "react";
import { basicSetup, EditorView } from "codemirror";
import { Compartment, EditorState } from "@codemirror/state";
import { python } from "@codemirror/lang-python";
import { oneDark } from "@codemirror/theme-one-dark";

export function PythonEditor({
  label, value, disabled, onChange,
}: {
  label: string;
  value: string;
  disabled: boolean;
  onChange: (source: string) => void;
}) {
  const parent = useRef<HTMLDivElement>(null);
  const editor = useRef<EditorView | null>(null);
  const readonly = useRef(new Compartment());
  const change = useRef(onChange);
  const updating = useRef(false);
  useEffect(() => { change.current = onChange; }, [onChange]);

  useEffect(() => {
    if (!parent.current) return;
    const view = new EditorView({
      parent: parent.current,
      doc: value,
      extensions: [
        basicSetup, python(), oneDark, EditorState.tabSize.of(4),
        readonly.current.of([
          EditorState.readOnly.of(disabled), EditorView.editable.of(!disabled),
        ]),
        EditorView.contentAttributes.of({ "aria-label": label }),
        EditorView.theme({}, { dark: true }),
        EditorView.updateListener.of((update) => {
          if (update.docChanged && !updating.current) change.current(update.state.doc.toString());
        }),
      ],
    });
    editor.current = view;
    return () => { view.destroy(); editor.current = null; };
    // Initial document and label belong to the exercise; later edits use transactions below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [label]);

  useEffect(() => {
    const view = editor.current;
    if (view && value !== view.state.doc.toString()) {
      updating.current = true;
      try {
        view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
      } finally {
        updating.current = false;
      }
    }
  }, [value]);
  useEffect(() => {
    editor.current?.dispatch({ effects: readonly.current.reconfigure([
      EditorState.readOnly.of(disabled), EditorView.editable.of(!disabled),
    ]) });
  }, [disabled]);

  return <div className="python-editor" ref={parent} />;
}
