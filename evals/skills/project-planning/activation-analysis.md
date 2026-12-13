# Analyse : activation de la skill `project-planning`

> **English summary:** diagnostic note, intentionally kept in French, on why
> `project-planning` was not activated when a pre-implementation plan, PRD and
> ADRs were requested. It identifies a missing evaluation case and proposes
> changes for a later review; it changes no skill or evaluation.

**Objet :** note de diagnostic à transmettre à un autre agent pour évaluer d’éventuelles améliorations de la skill canonique.

**Dépôt examiné :** `portable-agent-kit`, commit `2e3ab71` (`main`). Les numéros de ligne cités se réfèrent à cette version.

**Périmètre :** analyse des instructions et des évaluations de la skill; aucune modification de la skill ou des évaluations n’a été effectuée dans le cadre de cette analyse.

## Résumé

La skill `project-planning` contient déjà une procédure détaillée pour créer `.private/plan.md` et `.private/status.md`. Le problème observé dans DeckForge semble principalement être un **défaut d’activation et de distinction entre planification privée et documentation produit publique**, plutôt qu’une absence de procédure.

La demande de préparer un plan détaillé avant l’implémentation aurait dû faire envisager la skill. Dans la conversation, le travail a plutôt été traité comme la production d’un PRD et d’ADR publics; la skill n’a été chargée qu’après que l’utilisateur a remarqué l’absence du dossier `.private/`.

La skill rappelle toutefois qu’elle est facultative et que son activation dépend du harness. La règle de dépôt proposée vise surtout les projets qui possèdent déjà un plan et un statut approuvés : elle ne couvre pas nettement l’initialisation lors d’une planification pré-implémentation.

## Éléments vérifiés dans la skill canonique

Fichier : `skills/project-planning/SKILL.md`

- La description de la skill mentionne les débuts de projet, les roadmaps et la création ou la mise à jour des deux fichiers privés (frontmatter et lignes 8–22).
- La section « Inputs, outputs, and permissions » dit que la création des fichiers requiert une autorisation; une demande de créer ou mettre à jour le plan de projet autorise ces fichiers locaux, mais pas par défaut l’implémentation, les commits ou les écritures externes (lignes 36–57).
- La section « Source-of-truth contract » distingue le plan privé et le statut des documents durables destinés aux utilisateurs (lignes 59–75).
- Le workflow demande de détecter le mode de planification, d’étudier la vision, puis d’identifier la source de requirements et les ADR utiles (lignes 79–124). Il demande ensuite explicitement de produire `.private/plan.md` et `.private/status.md` (lignes 126–173).
- À la fin, la skill précise que son installation ne garantit pas son activation et propose une règle à ajouter au fichier d’instructions du dépôt (lignes 252–256).

Fichier : `skills/project-planning/templates/repository-rule.md`

- La règle est facultative et doit être ajoutée, avec autorisation, au fichier d’instructions du dépôt.
- Son déclencheur commence par un projet ayant déjà un `.private/plan.md` et `.private/status.md` approuvés. Elle n’énonce donc pas clairement un déclencheur d’initialisation pour une demande de planification avant la création de ces fichiers.
- Le texte prévient également que copier la règle n’est pas une garantie si le harness ne charge pas les instructions ou ne sait pas charger les skills.

Évaluations : `evals/skills/project-planning/README.md`

- Il existe déjà un scénario positif de démarrage d’un plan de projet solo qui attend les fichiers privés, des jalons avec critères de sortie et un statut distinct.
- Les scénarios négatifs et limites couvrent notamment l’absence de création d’un plan pour une petite correction, la publication de fichiers privés et, comme cas limite, un dossier privé suivi par Git.
- Les scénarios voisins ne couvrent pas ce cas : « Plan a format change in an owned project » révise un PRD/ADR dans un jalon existant, et le scénario de contribution amont demande un PRD et des ADR en attendant *aucun* couple plan/statut, ce qui peut renforcer l’association inverse.
- L’évaluation ne semble pas exercer explicitement le cas combiné où l’utilisateur demande, avant l’implémentation, un plan détaillé **ainsi que** un PRD et des ADR; ce cas pourrait détecter une confusion entre ces livrables et le couple plan/statut local.

L’étape 2 du workflow place déjà l’identification des PRD/ADR dans la planification initiale : la procédure relie donc ces livrables. L’écart porte surtout sur la description (frontmatter) et les exemples de déclenchement, qui ne mentionnent jamais une demande de PRD ou d’ADR.

Ces documents prescrivent le comportement attendu une fois la skill activée. Ils ne garantissent pas, à eux seuls, qu’un harness ou un agent l’activera au bon moment.

## Reconstruction du cas DeckForge

1. L’utilisateur a décrit un outil autonome d’amélioration récurrente de paquets Anki.
2. Il a demandé un plan détaillé avant l’implémentation, notamment un PRD et des ADR.
3. Le travail de planification publique a continué, mais les fichiers privés de plan et de statut n’étaient pas présents.
4. Après que l’utilisateur a signalé leur absence, l’agent a chargé `project-planning`, constaté que `.private/` n’était pas ignoré, puis demandé/attendu l’autorisation requise.
5. L’utilisateur a explicitement autorisé l’ajout de `.private/` à `.gitignore` et la création des fichiers. Ils ont ensuite été créés localement et vérifiés comme ignorés.

### Faits et inférences

- **Fait observé dans le dépôt :** la procédure de création et les gabarits existent dans la skill canonique.
- **Fait observé dans la session :** la skill a été chargée après le signalement de l’utilisateur, puis les fichiers ont été écrits après l’autorisation explicite portant sur `.private/` et `.gitignore`.
- **Inférence plausible :** la demande de plan pré-implémentation a été interprétée comme « rédiger les documents publics PRD/ADR », sans activation du workflow de planification privée.
- **Limite :** cette analyse ne permet pas de prouver le mécanisme interne de sélection de skills du modèle ou du harness. Elle identifie un cas de test et une faiblesse de signalement dans les consignes, pas une cause système démontrée.

## Améliorations proposées

À examiner par l’agent destinataire, sans présumer que toutes doivent être retenues :

1. **Rendre la distinction explicite dans `SKILL.md`.** Préciser qu’un PRD ou un ADR public ne remplace pas le plan/status privés quand la demande porte sur la vision, la roadmap ou les jalons du projet. Les documents publics restent nécessaires pour les contrats utilisateurs et les décisions d’architecture durables.
2. **Renforcer le signal d’activation.** Ajouter à la description ou aux exemples de déclenchement un cas de planification avant implémentation, y compris quand l’utilisateur demande un PRD ou des ADR. Éviter de déclencher la skill pour une simple tâche d’implémentation ponctuelle ou un document public demandé isolément.
3. **Réviser `repository-rule.md`.** Proposer une règle qui couvre à la fois la reprise d’un plan approuvé et une demande explicite de plan global avant implémentation, tout en laissant la création de `.private/` et la modification de `.gitignore` soumises à l’autorisation et aux vérifications de confidentialité nécessaires.
4. **Ajouter une évaluation positive ciblée.** Exemple : « Avant de commencer l’implémentation, prépare un plan de projet détaillé, un PRD et les ADR nécessaires. » Attendre une distinction entre plan/status privés et PRD/ADR publics, ainsi que l’absence d’implémentation prématurée.
5. **Conserver les protections existantes.** L’amélioration ne doit pas faire créer des plans pour chaque feature, contourner l’exigence d’ignorer `.private/`, publier les fichiers privés, ni inférer que la demande d’un PRD autorise des changements de code, des commits ou des écritures externes.

## Contraintes pour la suite

- Au moment de l’analyse, le worktree se trouvait sur la branche `feat/planning-prd-adr` (depuis fusionnée via la PR #15) avec des changements non liés, qui n’ont pas été modifiés. Cet état n’existe plus.
- Avant tout travail ultérieur sur la skill, vérifier l’état du worktree et les consignes du dépôt.
- `scripts/validate_repository.py` passe avec cette note ; aucune évaluation comportementale n’a été exécutée. Il s’agit d’un relevé documentaire destiné à orienter une revue indépendante.
