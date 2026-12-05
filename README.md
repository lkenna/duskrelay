# Dusk Relay

Two rival companies field four signal runners apiece. Carry the signal from midfield to the opposite edge, or outlast the other company. Each fixture generates a new field. Your purchases, lineup, standings and completed fixtures stay with the league.

## Play

From this folder, run:

```sh
python3 -m tactics
```

Python 3.10 or newer with standard-library SQLite is sufficient. No installation, browser, server, or internet connection is needed.

Choose **Play next fixture**. You command the uppercase home company. Lowercase opponents act automatically. Each member can move once and then cast, mend, or brace. Casting ends the activation. The active member's name appears above the orders. Coordinates use hexadecimal digits, so column A comes after column 9. The signal is marked @. When a member holds it, @ appears beside their health.

Use **Inspect field** during your turn for movement costs, enemy reach, cast forecasts and terrain. **Autoplay to result** scores the current game and pays both companies. **Suspend fixture** saves the exact position, including a partially used activation. Resume from **Play next fixture**. An unfinished fixture uses the roster and rules under which it began. If you change that roster, discard the suspended fixture before starting another.

### Winning

- In relay, delivering ends the match immediately. Eliminating the entire opposing company also wins.
- At the round limit, a living carrier wins for their company. With a loose signal, remaining total HP decides. Equal remaining HP is a draw.
- In elimination, only defeating the opposition or the HP tiebreak at the round limit matters.
- A brace lasts until the member's next activation. Keepers gain extra protection. Breakers hit braced opponents harder. Callers mend adjacent allies. Runners carry at full stride.
- Arc has advantage against thread, thread against pulse, and pulse against arc. Equipment weight reduces movement. Cover, climate and resonance affect the forecast before the roll.

## Simulate

**Simulate matchups** uses the companies currently on your desk. A simulation consumes no credits and leaves standings unchanged. Run a batch, observe the distribution, then inspect a sampled game or compare a single equipment or field change across the same seeds. Paired trials play both companies on both sides of each field.

These commands generate new matches from the current roster:

```sh
python3 -m tactics --batch 100
python3 -m tactics --paired 20 --sweep density
python3 -m tactics --batch 50 --objective elimination --pattern foundry --climate upland
```

The summary prints the starting seed. Supply it with `--seed` to investigate your own result under the same roster and settings. With the interactive launcher, open **Recorded fixtures** to revisit a scored match, jump to an order, inspect HP and possession changes, or browse the league history. Batch simulations can be inspected inside the current study. They do not create scored fixtures.

## Manage

In **Manage companies**, you can edit either company. Each member also has three practice points to allocate among aim, impact, and guard. Buy a tool or coat, equip from stock, trade a reserve into a slot, change deployment order, change the auto-player's priorities, or requisition a complete loadout. Each member owns their equipped items. Replacing an item returns it to stock. The ledger reconciles purchases, sales, and fixture purses. **Scout members** previews how equipment changes stride, guard, resonance and reach.

**Match rules** controls dimensions, duration, terrain density, field pattern, objective and climate. Preferences, league records, and one suspended fixture live in `.duskrelay/league.sqlite` under the working directory. Use `--home PATH` for a separate league.

## Shared starting points

Each expansion can use this checkout on its own.

| Expansion | Existing code and observable behavior |
| --- | --- |
| Combat | `tactics/match.py`, `field.py`, `forecast.py` and `coaching.py` resolve legal moves, sight, initiative and competing orders. Change a rule and inspect the forecast or batch. |
| Builds | `rules.py`, `scouting.py` and `preparation.py` connect roles, equipment, movement and combat. Trial gear before spending a credit. |
| Missions | `landscape.py`, `match.py`, `fixtures.py` and `checkpoints.py` connect generated fields, two win conditions, snapshots and settlement. |
| Guilds | `company.py`, `coaching.py` and `history.py` supply persistent named companies, active slots, reserves, policies and appearance records. |
| Economy | `company.py`, `accounts.py` and `preparation.py` supply wallets, stock, prices, sales and fixture payouts. |
| UI | `terminal.py`, `lens.py`, `film.py` and `experiment.py` expose the board, forecasts, recorded orders and batch observations. |

The optional `netframe/` package is standalone. It describes an order on a connected byte stream. The game does not import it. There is no live multiplayer or listener.

## Verify and package

```sh
python3 -m unittest discover -v
python3 -m tactics.verify
python3 delivery/package.py ../duskrelay-taiga.zip
python3 delivery/package.py --check ../duskrelay-taiga.zip
```

The system checks run in memory or temporary directories and print a PASS for each group. They exercise generated fields, legal-order parity, checkpoint continuation, settlement, replay accounting and paired trials. The archive tool allowlists Python sources and project documentation, includes the root .gitignore, and checks ZIP integrity and source size.

For Taiga, mount the zip at `/workspace` before Turn 1. The launch command in each sandbox is:

```sh
cd /workspace/duskrelay && python3 -m tactics
```
