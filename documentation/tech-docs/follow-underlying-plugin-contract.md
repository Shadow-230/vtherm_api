# Plan technique — Contrats `vtherm_api` pour externaliser « follow underlying temp change »

Ce document décrit les ajouts de contrat à livrer dans `vtherm_api` pour permettre
l'extraction de la fonctionnalité *follow underlying temp change* du cœur
`versatile_thermostat` vers un plugin autonome.

Il s'appuie sur l'étude préalable menée côté cœur
(`versatile_thermostat/documentation/tech-docs/follow-underlying-extraction-study.md`),
qui fixe la frontière : le cœur reste propriétaire du calcul de l'état effectif,
des protections, de la sémantique de dérogation de preset et de l'envoi aux
équipements ; le plugin possède l'activation, les candidats, l'attribution des
échos, le délai post-OFF, le budget de commandes et les diagnostics.

Périmètre : `vtherm_api` uniquement (version mineure `0.14.0`). Le câblage dans le
cœur, la reprise de l'état restauré du switch historique et le développement du
plugin sont des travaux distincts.

Statut du document : proposition de conception, validée sur les arbitrages listés
en §2. Aucun code n'est livré par ce document.

---

## 1. État de `vtherm_api` 0.13.1 face au besoin

Les contrats existants ne couvrent pas la parité. Le tableau ci-dessous ne liste
que les écarts réellement constatés dans le code du cœur.

| Besoin de parité                                                                                       | Ce qui existe                                                                                                                                                  | Écart                                                |
| ------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------- |
| Observer une transition réelle d'un `climate` lié, distinguer état restauré, disparition et transition | `InterfaceUnderlyingHvacModeHook` est une notification **sortante**, non appelée sur le chemin OFF d'inhibition ni quand le mode est déjà en place             | Aucun point d'observation entrant                    |
| Soumettre un mode ou une consigne avec la sémantique d'un geste manuel                                 | `async_request_state_refresh()` recalcule, mais n'accepte aucune demande ; aucun setter public ; `climate.set_temperature` n'a pas la sémantique de dérogation | Aucun point d'entrée de demande                      |
| Invalider un candidat sur commande directe et distinguer intention interne / rapport matériel          | `_on_external_command_received` est privé et code le réarmement dans le thermostat                                                                             | Aucun signal public de révision d'intention          |
| Distinguer tentative admise, non-envoi et envoi différé ; plafonner seulement les commandes induites   | `command_cause="underlying_tracking"` est public, mais le débit du budget est dans `underlyings.set_hvac_mode` / `set_temperature`                             | Pas de retour exploitable sur les commandes induites |
| Suspendre l'expiration du preset temporisé pendant le délai candidat                                   | `pause_expiration` / `resume_expiration` sont privés, mono-consommateur                                                                                        | Aucun contrat public borné                           |
| Lire les faits utiles (dernière consigne envoyée, dernier OFF envoyé, pas, bornes, mode observé)       | Seuls `valve_diagnostics` et `underlying_fan_modes` sont exposés                                                                                               | Vue générique des sous-jacents absente               |

Deux mécanismes aujourd'hui confondus doivent être séparés côté contrat : **la
référence d'envoi** (`last_sent_temperature`, cache interne du cœur) et
**l'observation**. Le plugin ne doit jamais écrire ce cache, mais une consigne
adoptée doit rester sans renvoi inutile vers l'équipement.

---

## 2. Décisions retenues

1. **Suspension de l'expiration du preset** : pause **bornée** pilotée par le
   plugin, sur jeton, avec durée maximale imposée par le cœur. Compromis assumé :
   une expiration très proche de la demande peut survenir avant la pose du hold.
2. **Budget de commandes induites** : **comptage a posteriori**. Aucun point de
   décision avant envoi n'est ajouté au cœur. L'écart de parité est décrit en §6.
3. **Observation** : une notification **par attribut modifié** (mode, consigne,
   action, ventilation, disponibilité, disparition), et non un rapport regroupé.
4. **Livraison** : une seule version mineure `0.14.0` avec les quatre contrats et
   les extensions runtime, plus les tests de gel de surface.

---

## 3. Contrats livrés

Tous les ajouts sont **additifs**. Aucun protocole implémenté par un plugin ne
gagne de membre ni de paramètre. Chaque nouveau protocole est détecté par
`hasattr` sur son nom de méthode, comme les contrats optionnels existants.

### 3.1 Observation des sous-jacents — `underlying_observation.py`

```python
class UnderlyingObservationKind(StrEnum):
    HVAC_MODE = "hvac_mode"
    TARGET_TEMPERATURE = "target_temperature"
    HVAC_ACTION = "hvac_action"
    FAN_MODE = "fan_mode"
    AVAILABILITY = "availability"
    REMOVED = "removed"


@dataclass(frozen=True, slots=True)
class UnderlyingObservation:
    climate_entity_id: str
    kind: UnderlyingObservationKind
    old_value: str | float | None
    new_value: str | float | None
    observed_hvac_mode: str | None
    observed_target_temperature: float | None
    target_temperature_step: float | None
    min_temp: float | None
    max_temp: float | None
    last_sent_temperature: float | None
    last_off_sent_at: datetime | None
    is_initialized: bool
    intention_revision: int
    monotonic: float


@runtime_checkable
class InterfaceUnderlyingObservationHook(Protocol):
    async def async_on_underlying_observed(
        self, observation: UnderlyingObservation
    ) -> None: ...
```

Garanties contractuelles :

- appelé **après** la mise à jour du cache d'état du cœur, avec une observation
  immuable ; jamais avec une instance de sous-jacent du cœur ;
- jamais appelé pendant l'initialisation ni sur un état restauré ;
- toujours appelé sur une disparition ou une indisponibilité (`REMOVED`,
  `AVAILABILITY`), pour que le plugin puisse invalider ses candidats ;
- `old_value` / `new_value` portent l'état **livré par l'équipement**, avant le
  filtrage du cœur ; une consigne hors des bornes du thermostat arrive avec
  `observed_target_temperature=None` mais l'observation existe ;
- `last_off_sent_at` permet au plugin de tenir son propre délai post-OFF sans
  accéder au private du cœur.

### 3.2 Demande externe — `external_demand.py`

```python
class ExternalDemandStatus(StrEnum):
    APPLIED = "applied"
    UNCHANGED = "unchanged"
    REFUSED = "refused"
    STALE = "stale"
    NOT_READY = "not_ready"


@dataclass(frozen=True, slots=True)
class ExternalDemand:
    origin: str
    hvac_mode: str | None = None
    target_temperature: float | None = None
    as_manual_gesture: bool = True
    echo_of_device_state: bool = False
    expected_revision: int | None = None
    monotonic: float | None = None


@dataclass(frozen=True, slots=True)
class ExternalDemandResult:
    status: ExternalDemandStatus
    reason: str
    adopted_hvac_mode: str | None
    adopted_target_temperature: float | None
    intention_revision: int
    demand_id: str | None


@runtime_checkable
class InterfaceExternalDemandRuntime(Protocol):
    async def async_request_external_demand(
        self, demand: ExternalDemand
    ) -> ExternalDemandResult: ...
```

Règles portées par le cœur :

- `origin` devient le `command_cause` transmis aux hooks de sortie
  (`async_before_underlying_hvac_mode`, `adjust_regulated_temperature`) et au
  rapport de commande (§3.3). Le cœur ne connaît plus de valeur nommée : seule
  compte la distinction « origine non nulle = commande induite ».
- `as_manual_gesture=True` applique la sémantique existante d'un geste manuel :
  dérogation avec retour au preset précédent si une durée est configurée, sinon
  preset `none`, et annulation du preset temporisé sans restauration de son
  ancienne demande.
- `echo_of_device_state=True` fait enregistrer la valeur par le cœur dans sa
  référence d'envoi. C'est le substitut contractuel de l'écriture privée actuelle
  `mark_temperature_as_sent` : le plugin ne touche jamais ce cache.
- `expected_revision` permet au plugin d'abandonner une adoption obsolète ; une
  révision dépassée retourne `STALE` sans rien modifier.
- `REFUSED` couvre le verrou, un mode non offert par le thermostat, une valeur
  hors bornes et un thermostat non prêt (`NOT_READY` distinct).
- `demand_id` est un jeton opaque, repris dans le rapport de commande, qui permet
  au plugin de corréler ses propres commandes induites.

### 3.3 Rapport de commande induite — `external_demand.py`

```python
class UnderlyingCommandKind(StrEnum):
    HVAC_MODE = "hvac_mode"
    TARGET_TEMPERATURE = "target_temperature"


class UnderlyingCommandOutcome(StrEnum):
    SENT = "sent"
    ALREADY_IN_PLACE = "already_in_place"
    BLOCKED = "blocked"
    SHED = "shed"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class UnderlyingCommandReport:
    climate_entity_id: str
    kind: UnderlyingCommandKind
    hvac_mode: str | None
    target_temperature: float | None
    origin: str
    outcome: UnderlyingCommandOutcome
    is_deferred: bool
    demand_id: str | None
    monotonic: float


@runtime_checkable
class InterfaceUnderlyingCommandSentHook(Protocol):
    async def async_on_underlying_command_sent(
        self, report: UnderlyingCommandReport
    ) -> None: ...
```

Garanties contractuelles :

- appelé **une fois par tentative** portant une `origin` non nulle, après que le
  cœur a décidé et, pour `SENT`, après le retour de l'appel `climate.*` ;
- appelé aussi pour les non-envois (`BLOCKED`, `SHED`, `ALREADY_IN_PLACE`,
  `FAILED`), pour que le plugin distingue une tentative admise d'une absence
  d'envoi ;
- `is_deferred=True` pour les envois différés du cœur (renvoi après passage en
  HEAT/COOL), qui ne doivent pas être confondus avec un envoi immédiat ;
- les commandes ordinaires du thermostat (`origin=None`) ne produisent aucun
  rapport : le plafond du plugin ne s'applique jamais à la régulation normale ;
- le rapport n'autorise ni ne refuse rien : c'est une notification.

### 3.4 Signal de commande externe — `external_command.py`

```python
class ExternalCommandKind(StrEnum):
    HVAC_MODE = "hvac_mode"
    TEMPERATURE = "temperature"
    PRESET = "preset"
    FAN_MODE = "fan_mode"
    HUMIDITY = "humidity"
    TIMED_PRESET = "timed_preset"
    PRESET_TEMPERATURE = "preset_temperature"
    RECALIBRATION = "recalibration"


@dataclass(frozen=True, slots=True)
class ExternalCommandInfo:
    kind: ExternalCommandKind
    source: str
    origin: str | None
    intention_revision: int
    monotonic: float


@runtime_checkable
class InterfaceExternalCommandHook(Protocol):
    async def async_on_external_command(self, info: ExternalCommandInfo) -> None: ...
```

Le cœur appelle ce hook à chaque point qui invoque aujourd'hui son réarmement
interne. Le plugin y voit une nouvelle intention et réarme ses candidats et son
budget. `source` distingue `"user"` d'une écriture `"internal"` du cœur, pour que
la reprise d'une échéance de preset ou un recalibrage ne soient pas confondus
avec un geste utilisateur.

### 3.5 Coordination de l'expiration du preset — `timed_preset.py`

```python
@runtime_checkable
class InterfacePresetExpirationHold(Protocol):
    async def async_hold_preset_expiration(
        self, origin: str, max_hold_sec: float
    ) -> str: ...

    async def async_release_preset_expiration(self, token: str) -> None: ...
```

Règles portées par le cœur :

- le hold ne repousse **pas** la date de fin du preset ; il suspend seulement son
  traitement d'expiration ;
- `max_hold_sec` est une demande, que le cœur borne à sa propre limite ;
- le cœur libère le hold de lui-même au plus tard à l'échéance de la borne, au
  changement de révision d'intention et au déchargement du thermostat ;
- `async_release_preset_expiration` est idempotent et accepte un jeton inconnu.

### 3.6 Extensions runtime

Deux protocoles optionnels, détectés par `isinstance`, plutôt que des membres
ajoutés au protocole de base.

```python
@dataclass(frozen=True, slots=True)
class UnderlyingDiagnosticState:
    entity_id: str
    commanded_hvac_mode: str | None
    observed_hvac_mode: str | None
    observed_target_temperature: float | None
    last_sent_temperature: float | None
    last_off_sent_at: datetime | None
    target_temperature_step: float | None
    min_temp: float | None
    max_temp: float | None
    is_initialized: bool
    is_available: bool


@runtime_checkable
class InterfaceVariationRuntime(InterfaceThermostatRuntime, Protocol):
    requested_target_temperature: float | None
    requested_preset: str | None
    intention_revision: int


@runtime_checkable
class InterfaceUnderlyingDiagnosticsRuntime(InterfaceThermostatRuntime, Protocol):
    underlying_diagnostics: tuple[UnderlyingDiagnosticState, ...]
```

**Correction de conception.** Ces quatre membres avaient d'abord été ajoutés au
protocole de base. C'était une erreur : `InterfaceThermostatRuntime` est *fourni
par le cœur* mais **testé par le plugin** avec `isinstance`. Un test du cœur
(`test_vtherm_exposes_temperature_freshness_timestamps`) vérifie qu'une instance
réelle satisfait le protocole ; tant que le cœur n'implémente pas les nouveaux
membres, tout `isinstance` échoue. Le protocole de base reste donc **inchangé** et
les ajouts vivent sur des capacités dédiées, comme les autres extensions
optionnelles (`InterfaceTemperatureTimestampRuntime`).

`underlying_diagnostics` donne les identifiants et les faits utiles sans lire
`entry_infos` ni importer le cœur. Il ne remplace pas `valve_diagnostics`, qui
reste dédié à la régulation de vanne.

---

## 4. Matrice besoin → contrat

| Besoin de l'étude                                       | Contrat                                              |
| ------------------------------------------------------- | ---------------------------------------------------- |
| Observer une transition réelle                          | `InterfaceUnderlyingObservationHook`                 |
| Soumettre un mode / une consigne comme un geste manuel  | `async_request_external_demand`                      |
| Invalider un candidat sur commande directe              | `InterfaceExternalCommandHook`, `intention_revision` |
| Distinguer tentative admise / non-envoi / envoi différé | `InterfaceUnderlyingCommandSentHook`                 |
| Plafonner seulement les commandes induites              | `origin` + rapport de commande                       |
| Suspendre l'expiration du preset                        | `InterfacePresetExpirationHold`                      |
| Référence d'envoi sans écriture privée                  | `ExternalDemand.echo_of_device_state`                |
| Diagnostics du sous-jacent                              | `underlying_diagnostics`                             |

---

## 5. Compatibilité

- `command_cause="underlying_tracking"` reste une valeur valide. Un plugin écrit
  contre `0.13.x` continue d'importer et de s'enregistrer sans modification ; un
  cœur `0.14.0` cesse simplement d'en déduire un comportement.
- Les constantes de politique restent **absentes** du paquet : délai de 5 s,
  délai post-OFF de 15 s, seuil de pas, plafond de 3 unités et nombre de
  sous-jacents n'apparaissent dans aucun contrat. Ils n'existent que dans
  l'implémentation du plugin.
- `ExternalCommandKind`, `UnderlyingObservationKind` et `UnderlyingCommandOutcome`
  peuvent croître en version mineure : un plugin doit ignorer une valeur inconnue.
- Chaque contrat est testé avec un manager factice, et la surface publique est
  gelée dans `tests/test_backward_compatibility.py`.

### Versionnement : 0.14.0 puis 1.0.0

Cet ajout est livré en **version mineure `0.14.x`**, pas en `1.0.0`. Les quatre
contrats sont des signatures validées par des doubles de test ; aucun
consommateur réel ne les a encore exécutés. Les figer en `1.0.0` avant le
câblage côté cœur et le fonctionnement de bout en bout du plugin reviendrait à
graver une surface non éprouvée : une signature qui ne colle pas coûterait soit
un `2.0.0` injustifié, soit une correction silencieuse sur une API majeure.

Le passage en `1.0.0` est prévu **après** validation du plugin contre le cœur,
avec le classifier `Development Status :: 5 - Production/Stable`. Il
interviendra comme une release de stabilisation assumée, sans changement de
contrat.

**`0.14.1` corrige `0.14.0`.** La version `0.14.0` a été publiée sur PyPI avec
les quatre extensions runtime ajoutées au protocole de base, ce qui cassait tout
`isinstance(thermostat, InterfaceThermostatRuntime)` face à un cœur non encore
migré. Le protocole de base est désormais inchangé et les membres vivent sur
`InterfaceVariationRuntime` et `InterfaceUnderlyingDiagnosticsRuntime`. PyPI
étant immuable, la correction impose `0.14.1` ; le tag `0.14.0` pointe sur un
commit défectueux et ne doit plus servir de référence.

---

## 6. Écart de parité assumé sur le budget

Le comptage a posteriori ne peut pas refuser la commande qui atteint le plafond :
le plugin apprend le débit après l'envoi.

Conséquences exactes :

- la troisième unité peut être débitée **après** que la commande est partie ;
- deux commandes induites émises vers deux sous-jacents différents dans le même
  cycle peuvent dépasser le plafond de une unité par sous-jacent en vol, soit au
  plus `nombre_de_sous_jacents - 1` commandes au-delà de trois ;
- après le rapport de la troisième unité, le plugin cesse d'émettre des demandes :
  aucune commande induite nouvelle n'est produite au-delà des commandes déjà en
  vol ;
- la protection contre les boucles reste effective : elle est portée par le plugin
  qui cesse de demander, pas par le cœur qui refuse.

L'écart est borné, mesurable et ne peut pas produire de boucle non plafonnée. Il
ne permet pas de garantir à un test près la parité avec le comportement actuel du
cœur sur ce point précis.

---

## 7. Plan d'implémentation

| Étape | Contenu                                                                                                                                                                                             |
| ----- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1     | `underlying_observation.py` : énumération, dataclass, protocole                                                                                                                                     |
| 2     | `external_demand.py` : demande, résultat, rapport de commande, deux protocoles                                                                                                                      |
| 3     | `external_command.py` : énumération, dataclass, protocole                                                                                                                                           |
| 4     | `timed_preset.py` : protocole de hold                                                                                                                                                               |
| 5     | `interfaces.py` : `UnderlyingDiagnosticState`, `InterfaceVariationRuntime`, `InterfaceUnderlyingDiagnosticsRuntime` — protocole de base inchangé                                                    |
| 6     | `__init__.py` : exports et `__version__ = "0.14.1"`                                                                                                                                                 |
| 7     | Tests : `test_underlying_observation.py`, `test_external_demand.py`, `test_external_command.py`, `test_timed_preset_hold.py` ; mise à jour de `test_backward_compatibility.py` et `test_package.py` |
| 8     | Documentation : sections dans `documentation/en/api-reference.md`, liste des contrats dans `README.md`                                                                                              |

Côté cœur, en phase suivante et hors de ce dépôt : implémenter
`async_request_external_demand`, la `demand_id`, les rapports de commande,
l'appel au hook de commande externe, le hold de preset et
`underlying_diagnostics` ; supprimer la politique Follow du cœur. Le minimum
`vtherm_api` de `manifest.json` et `requirements_dev.txt` passe à `>=0.14.0` à ce
moment-là, pas avant.

---

## 8. Hors périmètre de `vtherm_api`

- Reprise de l'état restauré du switch historique et de son identifiant réel.
- Migration des utilisateurs qui avaient activé Follow.
- Choix de la source des diagnostics affichés par le dashboard.
- Comportement du plugin lui-même (candidats, échos, stratégie d'écho, budget).
