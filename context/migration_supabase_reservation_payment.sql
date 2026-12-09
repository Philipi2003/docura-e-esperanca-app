-- Add payment details to existing reservations before deploying the API.
ALTER TABLE public.reservations
    ADD COLUMN IF NOT EXISTS payment_method text NOT NULL DEFAULT 'NAO_INFORMADO',
    ADD COLUMN IF NOT EXISTS cash_change_for numeric(10, 2);

ALTER TABLE public.reservations
    DROP CONSTRAINT IF EXISTS reservations_payment_method_check,
    DROP CONSTRAINT IF EXISTS reservations_cash_change_for_check,
    DROP CONSTRAINT IF EXISTS reservations_cash_change_method_check;

ALTER TABLE public.reservations
    ADD CONSTRAINT reservations_payment_method_check
        CHECK (
            payment_method IN ('PIX', 'DINHEIRO', 'CARTAO', 'NAO_INFORMADO')
        ),
    ADD CONSTRAINT reservations_cash_change_for_check
        CHECK (cash_change_for IS NULL OR cash_change_for > 0),
    ADD CONSTRAINT reservations_cash_change_method_check
        CHECK (cash_change_for IS NULL OR payment_method = 'DINHEIRO');
