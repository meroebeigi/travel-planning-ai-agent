# Team workflow

| Teammate | GitHub | Module | Branch |
| --- | --- | --- | --- |
| Nariman | narimanFatma | modules/accommodation.py | — |
| Meroe | meroebeigi | modules/restaurants/main_restaurant.py | feature/restaurants |
| Luiza | luizamarnet | modules/activities.py | feature/activities |

`main` is the shared working/integration version. Make small commits on your feature branch and open pull requests into main. Request a teammate review before merging. Preserve uncommitted work, fetch, and synchronize main into your branch regularly. Avoid rebasing or force-pushing teammates' shared work.

All three modules receive the same complete preferences dictionary. Use shared/models.py and the [shared form guide](SHARED_PREFERENCES.md); do not rename fields independently. Coordinate changes to the form/schema through a focused pull request. Tests and sample JSON must change with the schema.

On 18 November the shared preferences PR #2 was merged. The three empty/obsolete codex module branches, feature/integration and the merged form branch were removed. The three feature branches and main remain. Closed restaurant PR #1 was not merged.

Shared form/UI and coordinator changes need team coordination. Keep API keys and real traveler data local. A private repository branch does not hide code from other collaborators.
