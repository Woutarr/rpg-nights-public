'use client';

import { memo, useCallback, useEffect, useRef, useState } from 'react';
import { useEditor, EditorContent, useEditorState } from '@tiptap/react';
import type { Editor } from '@tiptap/core';
import StarterKit from '@tiptap/starter-kit';
import Link from '@tiptap/extension-link';
import Image from '@tiptap/extension-image';
import Placeholder from '@tiptap/extension-placeholder';
import { useTranslations } from 'next-intl';

interface RichTextEditorProps {
  label?: string;
  value: string;
  onChange: (html: string) => void;
  placeholder?: string;
}

function isHttpUrl(url: string): boolean {
  try {
    const parsed = new URL(url.trim());
    return parsed.protocol === 'http:' || parsed.protocol === 'https:';
  } catch {
    return false;
  }
}

const StableEditorContent = memo(function StableEditorContent({ editor }: { editor: Editor }) {
  return (
    <div className="relative w-full [&_.ProseMirror]:outline-none">
      <EditorContent editor={editor} />
    </div>
  );
});

export function RichTextEditor({ label, value, onChange, placeholder }: RichTextEditorProps) {
  const placeholderRef = useRef(placeholder ?? '');
  const [urlMode, setUrlMode] = useState<'link' | 'image' | null>(null);
  const [urlDraft, setUrlDraft] = useState('');

  useEffect(() => {
    placeholderRef.current = placeholder ?? '';
  }, [placeholder]);

  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  const editor = useEditor(
    {
      immediatelyRender: false,
      shouldRerenderOnTransaction: false,
      extensions: [
        StarterKit.configure({
          heading: false,
          strike: false,
          code: false,
          codeBlock: false,
          blockquote: false,
          horizontalRule: false,
        }),
        Link.configure({ openOnClick: false, autolink: true, linkOnPaste: true }),
        Image.configure({ allowBase64: false }),
        Placeholder.configure({
          placeholder: () => placeholderRef.current,
        }),
      ],
      content: value || '',
      editorProps: {
        attributes: {
          class:
            'prose prose-sm dark:prose-invert max-w-none px-3 py-2 focus:outline-none text-slate-900 dark:text-white w-full min-h-[12rem] [&_img]:max-w-full [&_a]:text-ludis-primary',
        },
      },
      onUpdate: ({ editor: ed }) => {
        onChangeRef.current(ed.getHTML());
      },
    },
    [],
  );

  useEffect(() => {
    if (!editor || editor.isDestroyed) return;
    const current = editor.getHTML();
    if (value !== current && value !== (current === '<p></p>' ? '' : current)) {
      editor.commands.setContent(value || '', false);
    }
  }, [editor, value]);

  const toggleLinkMode = useCallback(() => {
    if (!editor) return;
    if (editor.isActive('link')) {
      editor.chain().focus().extendMarkRange('link').unsetLink().run();
      setUrlMode(null);
      setUrlDraft('');
    }
  }, [editor]);

  const openLinkUrlField = useCallback(() => {
    if (!editor) return;
    if (editor.isActive('link')) {
      toggleLinkMode();
      return;
    }
    const previous = editor.getAttributes('link').href as string | undefined;
    setUrlDraft(previous ?? '');
    setUrlMode('link');
  }, [editor, toggleLinkMode]);

  const openImageUrlField = useCallback(() => {
    setUrlDraft('');
    setUrlMode('image');
  }, []);

  const applyUrl = useCallback(() => {
    if (!editor || !urlMode) return;
    const trimmed = urlDraft.trim();
    if (!trimmed) return;

    if (urlMode === 'link') {
      editor.chain().focus().extendMarkRange('link').setLink({ href: trimmed }).run();
    } else if (urlMode === 'image' && isHttpUrl(trimmed)) {
      editor.chain().focus().setImage({ src: trimmed }).run();
    } else {
      return;
    }
    setUrlMode(null);
    setUrlDraft('');
  }, [editor, urlDraft, urlMode]);

  const cancelUrl = useCallback(() => {
    setUrlMode(null);
    setUrlDraft('');
    editor?.chain().focus().run();
  }, [editor]);

  return (
    <div className="space-y-1">
      {label && (
        <label className="block text-sm font-medium text-slate-700 dark:text-slate-300">
          {label}
        </label>
      )}
      <div className="border border-slate-300 dark:border-slate-600 rounded-lg overflow-hidden bg-white dark:bg-slate-900">
        <RichTextEditorToolbar editor={editor} onOpenLink={openLinkUrlField} onOpenImage={openImageUrlField} />
        {urlMode && (
          <RichTextUrlBar
            editor={editor}
            urlMode={urlMode}
            urlDraft={urlDraft}
            onUrlDraftChange={setUrlDraft}
            onApplyUrl={applyUrl}
            onCancelUrl={cancelUrl}
            onRemoveLink={toggleLinkMode}
          />
        )}
        {editor && !editor.isDestroyed ? <StableEditorContent editor={editor} /> : null}
      </div>
    </div>
  );
}

type ToolbarProps = {
  editor: Editor | null;
  urlMode: 'link' | 'image' | null;
  urlDraft: string;
  onUrlDraftChange: (v: string) => void;
  onOpenLink: () => void;
  onOpenImage: () => void;
  onApplyUrl: () => void;
  onCancelUrl: () => void;
  onRemoveLink: () => void;
};

function RichTextEditorToolbar({
  editor,
  onOpenLink,
  onOpenImage,
}: Pick<ToolbarProps, 'editor' | 'onOpenLink' | 'onOpenImage'>) {
  const t = useTranslations('Nights');

  const toolbar = useEditorState({
    editor,
    selector: ({ editor: ed }) => {
      if (!ed) {
        return {
          isBold: false,
          isItalic: false,
          isBulletList: false,
          isOrderedList: false,
          isLink: false,
          canBold: false,
          canItalic: false,
          canBulletList: false,
          canOrderedList: false,
          canUndo: false,
          canRedo: false,
        };
      }
      return {
        isBold: ed.isActive('bold'),
        isItalic: ed.isActive('italic'),
        isBulletList: ed.isActive('bulletList'),
        isOrderedList: ed.isActive('orderedList'),
        isLink: ed.isActive('link'),
        canBold: ed.can().toggleBold(),
        canItalic: ed.can().toggleItalic(),
        canBulletList: ed.can().toggleBulletList(),
        canOrderedList: ed.can().toggleOrderedList(),
        canUndo: ed.can().undo(),
        canRedo: ed.can().redo(),
      };
    },
  });

  return (
    <div className="flex flex-wrap gap-1 p-2 border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
      <ToolbarButton
        onClick={() => editor?.chain().focus().toggleBold().run()}
        active={Boolean(toolbar?.isBold)}
        disabled={!toolbar?.canBold}
        label={t('editorBold')}
      >
        B
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor?.chain().focus().toggleItalic().run()}
        active={Boolean(toolbar?.isItalic)}
        disabled={!toolbar?.canItalic}
        label={t('editorItalic')}
      >
        <span className="italic">I</span>
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor?.chain().focus().toggleBulletList().run()}
        active={Boolean(toolbar?.isBulletList)}
        disabled={!toolbar?.canBulletList}
        label={t('editorBulletList')}
      >
        •
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor?.chain().focus().toggleOrderedList().run()}
        active={Boolean(toolbar?.isOrderedList)}
        disabled={!toolbar?.canOrderedList}
        label={t('editorOrderedList')}
      >
        1.
      </ToolbarButton>
      <ToolbarButton onClick={onOpenLink} active={Boolean(toolbar?.isLink)} label={t('editorLink')}>
        Link
      </ToolbarButton>
      <ToolbarButton onClick={onOpenImage} label={t('editorImage')}>
        Img
      </ToolbarButton>
      <span className="w-px h-6 bg-slate-300 dark:bg-slate-600 self-center mx-0.5" aria-hidden />
      <ToolbarButton
        onClick={() => editor?.chain().focus().undo().run()}
        disabled={!toolbar?.canUndo}
        label={t('editorUndo')}
      >
        ↶
      </ToolbarButton>
      <ToolbarButton
        onClick={() => editor?.chain().focus().redo().run()}
        disabled={!toolbar?.canRedo}
        label={t('editorRedo')}
      >
        ↷
      </ToolbarButton>
    </div>
  );
}

function RichTextUrlBar({
  editor,
  urlMode,
  urlDraft,
  onUrlDraftChange,
  onApplyUrl,
  onCancelUrl,
  onRemoveLink,
}: Pick<
  ToolbarProps,
  | 'editor'
  | 'urlMode'
  | 'urlDraft'
  | 'onUrlDraftChange'
  | 'onApplyUrl'
  | 'onCancelUrl'
  | 'onRemoveLink'
>) {
  const t = useTranslations('Nights');
  const isLink = useEditorState({
    editor,
    selector: ({ editor: ed }) => Boolean(ed?.isActive('link')),
  });

  if (!urlMode) return null;

  return (
    <div className="flex flex-wrap items-center gap-2 p-2 border-b border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800">
      <label className="sr-only" htmlFor="rich-text-url">
        {urlMode === 'link' ? t('editorLinkUrlLabel') : t('editorImageUrlLabel')}
      </label>
      <input
        id="rich-text-url"
        type="url"
        value={urlDraft}
        onChange={(e) => onUrlDraftChange(e.target.value)}
        placeholder={urlMode === 'link' ? t('editorLinkPrompt') : t('editorImagePrompt')}
        className="flex-1 min-w-[12rem] text-sm px-2 py-1 rounded border border-slate-300 dark:border-slate-600 bg-white dark:bg-slate-900 text-slate-900 dark:text-white"
        onKeyDown={(e) => {
          if (e.key === 'Enter') {
            e.preventDefault();
            onApplyUrl();
          }
          if (e.key === 'Escape') {
            e.preventDefault();
            onCancelUrl();
          }
        }}
      />
      <button
        type="button"
        className="text-xs font-medium px-2 py-1 rounded bg-ludis-primary text-white"
        onClick={onApplyUrl}
      >
        {t('editorApplyUrl')}
      </button>
      <button
        type="button"
        className="text-xs font-medium px-2 py-1 rounded border border-slate-300 dark:border-slate-600"
        onClick={onCancelUrl}
      >
        {t('editorCancelUrl')}
      </button>
      {isLink && urlMode === 'link' && (
        <button
          type="button"
          className="text-xs font-medium px-2 py-1 rounded border border-red-300 text-red-700 dark:border-red-700 dark:text-red-400"
          onClick={onRemoveLink}
        >
          {t('editorRemoveLink')}
        </button>
      )}
    </div>
  );
}

function ToolbarButton({
  children,
  onClick,
  active,
  disabled,
  label,
}: {
  children: React.ReactNode;
  onClick: () => void;
  active?: boolean;
  disabled?: boolean;
  label: string;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      aria-pressed={active === true ? true : undefined}
      disabled={disabled}
      onClick={onClick}
      className={`px-2 py-1 text-xs font-medium rounded border disabled:opacity-40 disabled:cursor-not-allowed ${
        active
          ? 'bg-ludis-primary text-white border-ludis-primary'
          : 'bg-white dark:bg-slate-900 border-slate-300 dark:border-slate-600 text-slate-800 dark:text-slate-200'
      }`}
    >
      {children}
    </button>
  );
}