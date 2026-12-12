# Saring — Demo Video Script

Landscape 1920×1080, English narration, under 3 minutes. All figures are from
live runs on 12 Dec 2026. Data provided by CoinGecko (https://www.coingecko.com).
Not financial advice.

## Segment 1 — Title (title card)

"This is Saring, a due-diligence agent for Solana tokens, built on CoinGecko
data. It answers one question before you trust a ticker: is this token
actually what it claims to be?"

## Segment 2 — The copycat problem (card)

"On Solana, anyone can mint a token with a popular ticker. Search for BONK,
and you may find a copycat with eighty-four holders sitting next to the real
Bonk with over a million. Same ticker does not mean same token."

## Segment 3 — Run: BONK (screenshot `docs/screenshots/bonk-en.png`)

"Run Saring on BONK. It collects every mint sharing the symbol, ranks them by
verified status, FDV, reserve, and holder count, and selects the real Bonk,
while explicitly warning about the copycat it rejected. On December 12, 2026,
the real Bonk scored 38.3 out of 100: Moderate."

## Segment 4 — Run: the copycat (screenshot `docs/screenshots/copycat-en.png`)

"Score the copycat directly, and the contrast is stark: 56.4 out of 100, High
risk. Its top ten holders control one hundred percent of supply, and its total
DEX reserve is sixteen dollars and fifty-nine cents."

## Segment 5 — Transparency (card)

"Every score is a weighted sum of ten components: holder concentration,
liquidity, mint and freeze authority, pool age, drawdown, and more. Weights
and thresholds are documented in the README, and every number cites the exact
CoinGecko endpoint and field it came from. No black box."

## Segment 6 — Bilingual memo (screenshot `docs/screenshots/bonk-id.png`)

"The memo is bilingual: English by default, Indonesian with one flag, because
due diligence should be readable by the people who need it."

## Segment 7 — CoinGecko endpoints + Solana (card)

"Under the hood, Saring uses CoinGecko's onchain endpoints: pool search, token
data and info, top pools, hourly OHLCV, and the Analyst-tier top holders
endpoint, which powers the concentration component. Solana is the chain
throughout: mints, pools, and holders are all Solana-native."

## Segment 8 — Close (card)

"Saring: verify the mint before you trust the ticker. Data provided by
CoinGecko. Not financial advice."
