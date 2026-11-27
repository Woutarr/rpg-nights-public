'use client';

import { useEffect } from 'react';
import { useEditor, EditorContent } from '@tiptap/react';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import Image from '@tiptap/extension-image';
import { useTranslations } from 'next-intl';

interface RichTextEditorProps {
  label?: string;
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
}

export function RichTextEditor({ label, value, onChange, placeholder }: RichTextEditorProps) {
  const t = useTranslations('Nights');

  const editor = useEditor({
    immediatelyRender: false,
    extensions: [
      StarterKit,
      Link.configure({ openOnClick: false, autolink: true }),
      Image.configure({ allowBase64: false }),
    ],
    content: value || '',
    editorProps: {
      attributes: {
        class: 'px-3 py-2 focus:outline-none text-slate-900 dark:text-white w-full',
      },
    },
    onUpdate: ({ editor: ed }) => {
      onChange(ed.getHTML());
    },
  });

  const isEmpty =
    editor != null
      ? editor.getText().trim().length === 0
      : !value || value === '<p></p>' || value.trim() === '';
  const showPlaceholder = Boolean(placeholder && isEmpty);

  useEffect(() => {
    if (!editor) return;
    const current = editor.getHTML();
    if (value !== current && value !== (current === '<p></p>' ? '' : current)) {
      editor.commands.setContent(value || '', false);
    }
  }, [editor, value]);

  const addLink = () => {
    if (!editor) return;
    const url = window.prompt(t('editorLinkPrompt'));
    if (!url) return;
    editor.chain().focus().extendMarkRange('link').setLink({ href: url }).run();
  };

  const addImage = () => {
    if (!editor) return;
    const url = window.prompt(t('editorImagePrompt'));
    if (!url) return;
    editor.chain().focus().setImage({ src: url }).run();
  };

  return (
    <div className="space-y-1">
      {label && (
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
          {label}
        </label>
      )}
      <div className="border border-slate-300 dark:border-slate-600 rounded-lg overflow-hidden bg-white dark:bg-slate-900">
        <div className="flex flex-wrap gap-1 p-2 border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
          <ToolbarButton
            onClick={() => editor?.chain().focus().toggleBold().run()}
            active={editor?.isActive('bold')}
            label={t('editorBold')}
          >
            B
          </ToolbarButton>
          <ToolbarButton
            onClick={() => editor?.chain().focus().toggleBulletList().run()}
            active={editor?.isActive('bulletList')}
            label={t('editorBulletList')}
          >
            •
          </ToolbarButton>
          <ToolbarButton onClick={addLink} label={t('editorLink')}>
            Link
          </ToolbarButton>
          <ToolbarButton onClick={addImage} label={t('editorImage')}>
            Img
          </ToolbarButton>
        </div>
        <div className="relative w-full min-h-[12rem] [&_.ProseMirror]:min-h-[12rem] [&_.ProseMirror]:outline-none">
          <EditorContent editor={editor} />
          {showPlaceholder && (
            <p className="absolute top-0 left-0 px-3 py-2 pointer-events-none text-sm text-slate-400 dark:text-slate-500">
              {placeholder}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}

function ToolbarButton({
  children,
  onClick,
  active,
  label,
}: {
  children: React.ReactNode;
  onClick: () => void;
  active?: boolean;
  label: string;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className={`px-2 py-1 text-xs font-medium rounded border ${
        active
          ? 'bg-ludis-primary text-white border-ludis-primary'
          : 'bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-600 text-slate-800 dark:text-slate-200'
      }`}
    >
      {children}
    </button>
  );
}
