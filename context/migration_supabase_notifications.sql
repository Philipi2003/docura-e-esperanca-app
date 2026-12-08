CREATE TABLE IF NOT EXISTS public.fcm_tokens (
    token text PRIMARY KEY CHECK (length(token) <= 4096),
    auth_uid text NOT NULL
        REFERENCES public.users (auth_uid) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS fcm_tokens_auth_uid_idx
    ON public.fcm_tokens (auth_uid);

ALTER TABLE public.fcm_tokens ENABLE ROW LEVEL SECURITY;
