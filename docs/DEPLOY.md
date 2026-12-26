# Putting Bankora online

One Vercel project runs both parts (`vercel.json`): the website (`web/`) is public, the API (`src/`) is private and only the website can call it. The data stays in Supabase. Everything here fits the free plans.

Do the steps in this order. Never write a value into a file of the project, a commit or a chat.

## Step 1. Before the first push

1. Commit the Vercel version after you have looked at it.
2. Clean the Git history with `git filter-repo` (you decided this; `data/raw_web` is still in commit `37f5886`). Make a copy of the whole folder first. All commit numbers change after this.
3. Create a **private** repository on GitHub and push.

## Step 2. Supabase

1. Open **SQL Editor**, paste all of `sql/04_bankora_api.sql`, and press **Run**. Supabase may warn about destructive statements, because the file replaces its own policies and has functions that delete old rows. It changes no fee, rule or account.
2. Check that old chats will be deleted. Run:

   ```sql
   select jobname, schedule, active from cron.job;
   ```

   There must be one row, `bankora-clean`, every 10 minutes, active. If there is an error or no row, open **Integrations > Cron**, enable it, and run:

   ```sql
   select cron.schedule('bankora-clean', '*/10 * * * *', 'select public.api_clean()');
   ```

3. Check that the new tables are closed. Run:

   ```sql
   select relname, relrowsecurity from pg_class where relname in ('api_chat', 'api_count', 'api_log') and relkind = 'r';
   ```

   Three rows, all `true`.
4. Give the new login a password. Make a long one from letters and digits only, because it becomes part of an address. Run this with your password, then delete the query from the SQL Editor:

   ```sql
   alter role bankora_api password '...';
   ```

5. Press **Connect** at the top and choose **Transaction pooler** (port 6543). Copy the address and change two parts of it:
   - the user, from `postgres.<project ref>` to `bankora_api.<project ref>`
   - the password, to the one from point 4

   This is the value of `SUPABASE_DB_URL` for Vercel. Your own `.env` stays as it is: the programs that load data need the old login.
6. Note the region of the project (**Project Settings**). You need it in step 3.

## Step 3. Vercel

1. **Add New > Project**, and import the GitHub repository. Leave **Root Directory** at the top folder. Vercel reads `vercel.json` and shows two services, `web` and `api`.
2. Make the key that the website shows to the API. Run this on your computer and keep the result for the next point:

   ```
   python -c "import secrets; print(secrets.token_urlsafe(32))"
   ```

3. Before you press Deploy, add these **Environment Variables** for Production and Preview. Mark the first four as sensitive.

   | Name | What it is |
   |---|---|
   | `SUPABASE_DB_URL` | The address from step 2, point 5 |
   | `GROQ_API_KEY` | As in your `.env` |
   | `GEMINI_API_KEY` | As in your `.env` |
   | `BANKORA_PROXY_KEY` | The key from point 2 |
   | `BANKORA_SHARED` | The number 1. Limits, log and chats are in Supabase. Without it they are lost between servers |

   Only if you want other limits:

   | Name | Without it |
   |---|---|
   | `BANKORA_DAY_VISITOR` | 50 chat messages for one visitor in a day |
   | `BANKORA_DAY_CALLS` | 300 requests to the language models in a day, all visitors together |

   Do **not** set `BANKORA_API` (it comes from `vercel.json`), `BANKORA_DOCS` (it would open the API docs), or any other name from your `.env`. Never begin a name with `NEXT_PUBLIC_`: those values are sent to the browser.
4. Press **Deploy**. The build also downloads the search model (about 250 MB) from Hugging Face.
5. Open **Settings > Functions** and choose the region that is nearest to your Supabase project. Redeploy once, so that it counts.
6. Open **Firewall > Configure** and add one rate limit rule (Hobby allows one): path starts with `/api/`, 100 requests in 60 seconds for one IP address, action 429. Publish it. It stops a flood before it uses your free hours.

## Step 4. Check the site

1. Open every page on a phone and on a computer, light and dark.
2. Ask in the chat: "HBL cheque book fee?", then "and UBL?". The second answer must be about UBL. This shows that chats are stored.
3. Ask something with a made-up CNIC such as 42101-1234567-1. Then run in Supabase:

   ```sql
   select began, state->>'question' as question from public.api_chat order by began desc limit 5;
   ```

   It must say `[removed]` in place of the number.
4. Look at the log. There must be new lines, with no error:

   ```sql
   select at, route, status, ms, model, blocked, error from public.api_log order by at desc limit 20;
   ```

5. After 20 minutes, check that the deletion runs:

   ```sql
   select status, start_time from cron.job_run_details order by start_time desc limit 5;
   ```

## If something is wrong

| What you see | Reason |
|---|---|
| The build says the function is too large | The API is about 470 MB and the limit is 500 MB. Set `VERCEL_SUPPORT_LARGE_FUNCTIONS` to 1 and redeploy (beta, up to 5 GB). `VERCEL_ANALYZE_BUILD_OUTPUT` set to 1 lists what is large |
| Every answer is "This server only answers the Bankora website" | `BANKORA_PROXY_KEY` is missing, or was changed without a new deploy |
| "The fee data can not be reached" | `SUPABASE_DB_URL`: user without the project ref, wrong password, or port. Or Supabase has paused the project |
| The chat forgets the last question, or `api_log` stays empty | `BANKORA_SHARED` is not 1, or the SQL of step 2 has not run |
| "The language models have reached their limit" | The cap of the day, or the free limit of Groq and Google. Fees still work |
| The first request after a pause is slow | The server starts again and loads the model |

## Later

- Supabase pauses a free project after one week without activity. Open the site or the dashboard now and then, and always before a presentation.
- If the free hours of Vercel are used up, the site stops until the next period. See **Usage**.
- The fee lists end on 30 June 2027.
- To go back to the version before: **Deployments**, open the older one, **Instant Rollback**.
- To take the SQL back: the lines are at the end of `sql/04_bankora_api.sql`.

## Not proved yet

This was tested on Windows and on a local Postgres, not on Vercel: the size of the finished function, the time of the first start, and the automatic deletion by `pg_cron`. Vercel Services is still a beta. Step 4 checks what matters.
