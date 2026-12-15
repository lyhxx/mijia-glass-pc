# GlassTabs

> A segmented control whose selection travels as a glass lens.

```tsx
import { useState, useSyncExternalStore } from 'react'

import { GlassTabs } from '@/components/liquid-glass'
import { GlassCounter } from '@/components/liquid-glass/glass-counter'

const distance = { day: 8.4, week: 52.1, month: 214, year: 2480 }

// On a phone under 360px the four large segments are wider than the screen: the small ones fit.
const NARROW = '(max-width: 359px)'
const watchNarrow = (change: () => void) => {
  const query = matchMedia(NARROW)
  query.addEventListener('change', change)
  return () => query.removeEventListener('change', change)
}

// Click or drag: the selection slides as a lens that bends the labels it passes.
// The figure rolls to its new value: GlassCounter turns each digit on a drum (it ships with the kit).
export default function Demo() {
  const [range, setRange] = useState<keyof typeof distance>('week')
  const narrow = useSyncExternalStore(watchNarrow, () => matchMedia(NARROW).matches, () => false)
  return (
    <div className="flex flex-col items-center gap-8">
      <div className="text-center">
        <p className="text-6xl font-semibold tracking-tight text-neutral-900 tabular-nums dark:text-white">
          <GlassCounter value={distance[range]} locales="en-US" />
          <span className="ml-1.5 text-2xl font-medium text-neutral-500">km</span>
        </p>
        <p className="mt-2 text-sm text-neutral-600 dark:text-neutral-400">Distance this {range}</p>
      </div>
      <GlassTabs
        aria-label="Range"
        size={narrow ? 'sm' : 'lg'}
        value={range}
        onValueChange={setRange}
        options={[
          { value: 'day', label: 'Day' },
          { value: 'week', label: 'Week' },
          { value: 'month', label: 'Month' },
          { value: 'year', label: 'Year' },
        ]}
      />
    </div>
  )
}
```

**Use it for**

- Switching a view or a range in place: Day / Week / Month, List / Grid.
- Two to five short options.

**Not for**

- Navigating between pages: use links.
- Long lists of options: use a select.

```bash
npx shadcn@4.24.1 add https://liquidglass.onemorethink.dev/r/tabs.json
```

> The behaviour (one tab stop, arrow keys, a hidden radio per option for forms) comes from UI SDK's segmented control, so Tabs needs `@ui-sdk/core` and `@ui-sdk/react`. The install command adds them at the exact version this was built on: UI SDK is in beta and its API may still change.

## Usage

```tsx
import { GlassTabs } from '@/components/liquid-glass'

const [view, setView] = useState('week')

<GlassTabs
  aria-label="Range"
  value={view}
  onValueChange={setView}
  options={[
    { value: 'day', label: 'Day' },
    { value: 'week', label: 'Week' },
  ]}
/>
```

## Examples

### With icons

```tsx
import { HugeiconsIcon } from '@hugeicons/react'
import { LayoutGridIcon, ListIcon, Rows3Icon } from '@hugeicons/core-free-icons'
import { useState } from 'react'

import { GlassTabs } from '@/components/liquid-glass'

// What each layout looks like: how many blocks, in how many columns, how tall.
const layouts = {
  list: { blocks: 4, columns: 'grid-cols-1', block: 'h-6' },
  grid: { blocks: 6, columns: 'grid-cols-3', block: 'h-14' },
  rows: { blocks: 2, columns: 'grid-cols-1', block: 'h-14' },
}

// Icons next to the labels, at a larger size.
export default function Demo() {
  const [layout, setLayout] = useState<keyof typeof layouts>('grid')
  const { blocks, columns, block } = layouts[layout]
  return (
    <div className="flex flex-col items-center gap-8">
      <div aria-hidden className={`grid h-[120px] w-72 content-start gap-2 ${columns}`}>
        {Array.from({ length: blocks }, (_, i) => (
          <span key={i} className={`rounded-lg bg-black/10 dark:bg-white/10 ${block}`} />
        ))}
      </div>
      <GlassTabs
        aria-label="Layout"
        size="lg"
        value={layout}
        onValueChange={setLayout}
        options={[
          { value: 'list', label: 'List', icon: <HugeiconsIcon icon={ListIcon} /> },
          { value: 'grid', label: 'Grid', icon: <HugeiconsIcon icon={LayoutGridIcon} /> },
          { value: 'rows', label: 'Rows', icon: <HugeiconsIcon icon={Rows3Icon} /> },
        ]}
      />
    </div>
  )
}
```

### Vertical

```tsx
import { HugeiconsIcon } from '@hugeicons/react'
import { CropIcon, Cursor01Icon, Layers01Icon, TextIcon } from '@hugeicons/core-free-icons'
import { useState } from 'react'

import { GlassTabs } from '@/components/liquid-glass'

/** Words in the page's language (its `lang`), chosen by CSS so the first paint is already right. */
const Say = ({ en, tr }: { en: string; tr: string }) => (
  <>
    <span className="[&:lang(tr)]:hidden">{en}</span>
    <span className="hidden [&:lang(tr)]:inline">{tr}</span>
  </>
)

const tools = {
  select: { title: <Say en="Select" tr="Seç" />, hint: <Say en="Move, align and resize layers" tr="Katmanları taşı, hizala, boyutlandır" /> },
  crop: { title: <Say en="Crop" tr="Kırp" />, hint: <Say en="Trim frame to 16:9 or 4:5" tr="Kareyi 16:9 ya da 4:5 olarak kırp" /> },
  text: { title: <Say en="Type" tr="Yazı" />, hint: <Say en="Add heading or caption text" tr="Başlık ya da alt yazı ekle" /> },
  layers: { title: <Say en="Layers" tr="Katmanlar" />, hint: <Say en="Group, mask and reorder" tr="Grupla, maskele, yeniden sırala" /> },
}

// `orientation="vertical"` stacks the options and drags the lens up and down. The labels and the
// card beside them speak the page's language.
export default function Demo() {
  const [tool, setTool] = useState<keyof typeof tools>('select')
  const { title, hint } = tools[tool]
  return (
    <div className="flex items-center gap-8">
      <GlassTabs
        aria-label="Tools"
        orientation="vertical"
        size="lg"
        value={tool}
        onValueChange={setTool}
        options={[
          { value: 'select', label: tools.select.title, icon: <HugeiconsIcon icon={Cursor01Icon} /> },
          { value: 'crop', label: tools.crop.title, icon: <HugeiconsIcon icon={CropIcon} /> },
          { value: 'text', label: tools.text.title, icon: <HugeiconsIcon icon={TextIcon} /> },
          { value: 'layers', label: tools.layers.title, icon: <HugeiconsIcon icon={Layers01Icon} /> },
        ]}
      />
      <div className="w-44 rounded-2xl bg-black/[0.04] p-4 dark:bg-white/[0.06]">
        <p className="text-sm font-semibold text-neutral-900 dark:text-white">{title}</p>
        <p className="mt-1 text-xs leading-relaxed text-neutral-500 dark:text-neutral-400">{hint}</p>
      </div>
    </div>
  )
}
```

`orientation="vertical"` stacks the segments and turns the lens to drag up and down (`ArrowUp` / `ArrowDown` move between them). `GlassLens` also follows `aria-orientation="vertical"` or a vertical column of options on its own.

When the selection changes, the highlight leaves its option, becomes clear glass that bends the labels it passes, and settles as a flat pill again. Press and hold, and the glass opens where the press lands: on the selected option the lens opens in place; on another, glass grows out of the press while the highlight fades, and settles there when you let go. Drag it and release to choose.

## Your own markup

Already have tabs (Radix Tabs, your own radio group)? Put the lens on them with `GlassLens`, which ships with GlassTabs:

- The container is `relative isolate` and `<GlassLens value={value} />` is its first child.
- Options carry `role="radio"` or `role="tab"` (Radix Tabs works as is)
- The selected option contains the resting highlight, marked `data-glass-highlight`. Its background colour is the lens colour and its corners are the lens corners: `rounded-full` travels as a pill, `rounded-lg` as a rounded rectangle.
- Hide the highlight while the lens moves: `[[data-glass-moving]_&]:opacity-0`.
- Under the lens a label reads in the selected colour, cut to the shape of the glass; give the selected label its unselected colour while the lens is away from it with `[[data-glass-traveling]_&]:…`, and leave colour transitions off the labels.

## API reference

| Prop | Type | Default | Description |
| --- | --- | --- | --- |
| `options` | `{ value, label, icon?, aria-label? }[]` | — | The segments. |
| `value` | `string \| null` | — | Selected value (controlled). |
| `onValueChange` | `(value) => void` | — | Called with the new value. |
| `aria-label` | `string` | — | Required: names the group for screen readers. |
| `name` | `string` | — | Submits the selected value under this name with the form around it. |
| `size` | `'sm' \| 'md' \| 'lg'` | `'md'` | Segment height 28, 32 or 40 px. |
| `orientation` | `'horizontal' \| 'vertical'` | `'horizontal'` | Side by side or stacked. |
| `highlightClassName` | `string` | `'bg-white dark:bg-neutral-700'` | Classes of the resting pill; its background is the lens colour. |
| `GlassLens value` | `string \| number \| null` | — | Your own markup: the selected value; any change moves the lens. |
| `GlassLens orientation` | `'horizontal' \| 'vertical'` | — | Drag axis. Omit to follow `aria-orientation` or the options' layout. |
| `GlassLens disabled` | `boolean` | `false` | No lens; the highlight simply jumps. |

## Accessibility

- Radiogroup pattern: one tab stop, arrow keys move the selection.
- Icon-only options take an `aria-label` each.
- With reduced motion the pill simply jumps.

Source: https://liquidglass.onemorethink.dev/docs/tabs
