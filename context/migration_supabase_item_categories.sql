ALTER TABLE public.item_types
    ADD COLUMN IF NOT EXISTS category text;

UPDATE public.item_types
SET category = 'Outros'
WHERE category IS NULL OR btrim(category) = '';

ALTER TABLE public.item_types
    ALTER COLUMN category SET DEFAULT 'Outros',
    ALTER COLUMN category SET NOT NULL;

ALTER TABLE public.reservation_items
    ADD COLUMN IF NOT EXISTS category_snapshot text;

UPDATE public.reservation_items AS ri
SET category_snapshot = COALESCE(NULLIF(btrim(it.category), ''), 'Outros')
FROM public.item_types AS it
WHERE it.id = ri.item_type_id_snapshot
  AND ri.category_snapshot IS NULL;

UPDATE public.reservation_items
SET category_snapshot = 'Outros'
WHERE category_snapshot IS NULL OR btrim(category_snapshot) = '';

ALTER TABLE public.reservation_items
    ALTER COLUMN category_snapshot SET DEFAULT 'Outros',
    ALTER COLUMN category_snapshot SET NOT NULL;
