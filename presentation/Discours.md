# Discours de présentation — Prédiction de l'état de santé d'un patient par chaîne de Markov

Durée estimée : **10 min 40 s** (11 diapositives), hors démonstration et questions.
Le même texte figure dans les **notes du présentateur** de chaque diapositive (mode Présentateur de PowerPoint).

| N° | Diapositive | Durée |
|:-:|---|:-:|
| 1 | Titre | 0:45 |
| 2 | Anticiper l'évolution d'un patient | 0:50 |
| 3 | Cinq états, un pas d'un jour | 1:00 |
| 4 | La matrice de transition P | 1:00 |
| 5 | Prédire : π(n) = π(0) · Pⁿ | 1:15 |
| 6 | Exemple : un patient en état modéré | 1:00 |
| 7 | Estimer P à partir des données | 1:00 |
| 8 | Une architecture en couches | 1:00 |
| 9 | Des données fiables et cohérentes | 1:00 |
| 10 | Validation et limites du modèle | 1:00 |
| 11 | Conclusion | 0:50 |

---

## Diapositive 1 — Titre *(0:45)*

Bonjour à toutes et à tous, Mesdames et Messieurs les membres du jury.

Je vais vous présenter mon projet de probabilités, intitulé « Prédiction de l'état de santé d'un patient ».

L'idée est simple : utiliser une chaîne de Markov, un outil central du cours, pour répondre à une question concrète : comment l'état de santé d'un patient risque-t-il d'évoluer dans les jours à venir ?

Au-delà du modèle mathématique, j'ai développé une application complète en Python, avec une interface graphique, une base de données et des visualisations.

Je précise d'emblée que toutes les données sont synthétiques : il s'agit d'une démonstration académique, pas d'un outil médical validé.

## Diapositive 2 — Anticiper l'évolution d'un patient *(0:50)*

Partons de la question qu'un médecin pourrait se poser : dans sept jours, dans quel état sera ce patient ?

On ne peut pas y répondre avec certitude : un patient en état modéré peut guérir, rester stable ou s'aggraver. L'évolution est aléatoire.

Notre objectif n'est donc pas de deviner un état unique, mais de calculer la probabilité de chaque état futur.

Et la contrainte du projet est claire : la chaîne de Markov doit être le cœur du modèle, sans réseau de neurones ni forêt aléatoire, et chaque résultat doit pouvoir être justifié mathématiquement.

## Diapositive 3 — Cinq états, un pas d'un jour *(1:00)*

Première étape : la modélisation.

On définit un espace de cinq états, ordonnés par gravité : Sain, Légère, Modérée, Sévère et Critique, numérotés de 0 à 4.

Le temps est discret : un pas correspond à une journée. On note X indice n l'état du patient au jour n.

L'hypothèse fondamentale est la propriété de Markov : sachant l'état d'aujourd'hui, l'état de demain ne dépend pas du passé. Autrement dit, la probabilité de passer de l'état i à l'état j ne dépend que de i et de j : c'est le coefficient p i j.

On suppose aussi que la chaîne est homogène : ces probabilités ne changent pas au cours du temps.

## Diapositive 4 — La matrice de transition P *(1:00)*

Les coefficients p i j forment la matrice de transition P. La ligne i donne la loi de l'état du lendemain, sachant l'état i aujourd'hui.

Par exemple, la case Modérée vers Modérée vaut 0,45 : un patient en état modéré a 45 % de chances de le rester le lendemain.

C'est une matrice stochastique : tous les coefficients sont positifs et chaque ligne somme à 1. L'application le vérifie à la fois dans le code et dans la base de données.

Cette matrice de référence a été construite à dire d'experts, avec des valeurs fictives : une forte diagonale, car l'état change peu d'un jour à l'autre, et des transitions vers les états voisins plus probables que les sauts de plusieurs niveaux.

## Diapositive 5 — Prédire : π(n) = π(0) · Pⁿ *(1:15)*

Comment prédire ? On note pi de n le vecteur des probabilités des cinq états au jour n.

Par la formule des probabilités totales, pi de n plus 1 est égal à pi de n multiplié par P. Par récurrence, pi de n est égal à pi de 0 multiplié par P puissance n : ce sont les équations de Chapman–Kolmogorov.

Si le patient est observé en état modéré, pi de 0 vaut 1 sur cet état et 0 ailleurs. Pi de n est alors simplement la ligne « Modérée » de la matrice P puissance n.

Le graphique montre ce calcul : au départ, 100 % Modérée ; ensuite, la probabilité d'être sain augmente rapidement, puis toutes les courbes se stabilisent.

Après environ un mois, elles ne bougent plus : c'est la loi stationnaire pi étoile, solution de l'équation pi étoile égale pi étoile fois P. Elle existe et elle est unique, car notre chaîne est irréductible et apériodique.

## Diapositive 6 — Exemple : un patient en état modéré *(1:00)*

Voici ce que l'application affiche pour ce patient en état modéré.

Dans sept jours, l'état le plus probable est « Sain », avec 42 %.

Mais attention : il reste près de 27 % de risque de passer au moins une fois par l'état Critique d'ici là. Ce risque se calcule en rendant l'état Critique absorbant dans la matrice.

Le temps moyen avant le retour à l'état Sain est d'environ 8,8 jours. Il s'obtient en résolvant un système linéaire, par la méthode d'analyse au premier pas.

Enfin, au-delà de 29 jours environ, la prédiction ne dépend presque plus de l'état initial. Les prédictions sont donc surtout utiles à court terme.

## Diapositive 7 — Estimer P à partir des données *(1:00)*

Une question naturelle : d'où vient la matrice ?

En plus de la matrice d'experts, l'application peut l'estimer à partir des observations enregistrées. On compte n i j, le nombre de passages de l'état i à l'état j d'un jour au suivant.

En maximisant la vraisemblance sous la contrainte que chaque ligne somme à 1, avec les multiplicateurs de Lagrange, on obtient p chapeau i j égal à n i j sur n i : c'est simplement la fréquence observée.

Sur 30 patients simulés, soit 1 371 transitions, les probabilités estimées sont très proches de celles qui ont généré les données, comme le montre le graphique pour les probabilités de rester dans le même état.

Un lissage de Laplace est aussi proposé, pour éviter les probabilités nulles quand les données manquent.

## Diapositive 8 — Une architecture en couches *(1:00)*

Côté logiciel, l'application est organisée en couches indépendantes.

L'interface, réalisée avec Streamlit et Plotly, propose un tableau de bord, la gestion des patients et des observations, la prédiction et l'analyse des modèles.

Elle appelle une couche de services, qui valide les données et définit les transactions.

Les services s'appuient sur des repositories, qui contiennent uniquement les requêtes SQL, et sur un noyau mathématique écrit avec NumPy, totalement séparé de l'interface et de la base.

Ce découpage rend chaque partie testable et facile à expliquer.

(Si le temps le permet : courte démonstration de la page « Prédiction » de l'application.)

## Diapositive 9 — Des données fiables et cohérentes *(1:00)*

La fiabilité des données a été une priorité.

Chaque écriture se fait dans une transaction explicite : BEGIN IMMEDIATE, puis plusieurs requêtes, puis un contrôle d'intégrité, par exemple vérifier que chaque ligne de la matrice somme à 1, et enfin COMMIT.

À la moindre erreur, c'est un ROLLBACK : la base revient exactement à son état précédent. Ainsi, un patient et sa première observation sont créés ensemble ou pas du tout, et une prédiction n'est jamais enregistrée à moitié.

Le schéma est normalisé, avec des clés étrangères, des contraintes CHECK et UNIQUE, et des triggers pour l'historique. Toutes les requêtes sont paramétrées, ce qui empêche l'injection SQL.

## Diapositive 10 — Validation et limites du modèle *(1:00)*

Pour valider l'implémentation, 33 tests automatisés comparent les résultats à des formules connues : la loi stationnaire d'une chaîne à deux états, les équations de Chapman–Kolmogorov et le théorème de Kac.

Une simulation de Monte-Carlo de milliers de trajectoires retrouve les probabilités exactes, et l'estimateur retrouve la vraie matrice sur de grands échantillons.

Le modèle a aussi des limites, qu'il faut assumer. L'absence de mémoire est une simplification forte. On suppose que les probabilités ne changent pas dans le temps, et qu'une même matrice s'applique à tous les patients. Enfin, les données sont synthétiques, donc sans valeur clinique.

## Diapositive 11 — Conclusion *(0:50)*

Pour conclure, ce projet montre qu'une chaîne de Markov, avec une simple matrice 5 × 5, permet de produire des prédictions probabilistes interprétables : l'état le plus probable, le risque d'aggravation, le temps moyen de guérison et le comportement à long terme.

L'application intègre ce modèle dans un outil complet, fiable et vérifié.

Comme perspectives, on pourrait utiliser des chaînes d'ordre 2 pour ajouter de la mémoire, des matrices différentes selon l'âge ou la pathologie, un état absorbant « Décès », ou encore des chaînes de Markov cachées.

Je vous remercie de votre attention. Je reste à votre disposition pour répondre à vos questions.

---

## Questions possibles du jury — éléments de réponse

**Pourquoi une chaîne de Markov plutôt qu'un modèle d'apprentissage automatique ?**
C'était l'objectif du projet : montrer une application concrète du cours. Le modèle est aussi
entièrement interprétable : chaque probabilité prédite s'explique par un produit de matrices, et
chaque coefficient de P a un sens (probabilité de passer de i à j en un jour).

**La propriété de Markov est-elle réaliste en médecine ?**
C'est une simplification. L'historique du patient (durée de la maladie, rechutes) compte en réalité.
On peut l'atténuer avec une chaîne d'ordre 2 (l'état dépend des deux derniers jours) ou en ajoutant
de l'information dans la définition des états.

**Pourquoi la loi stationnaire est-elle unique ?**
La chaîne est irréductible (tous les états communiquent) et apériodique (pᵢᵢ > 0). Pour une chaîne
finie, elle est donc régulière (P² > 0 ici) : π* existe, est unique, et π(0)·Pⁿ → π* pour toute loi
initiale (théorème ergodique / Perron–Frobenius).

**Comment calcule-t-on le risque de passer par l'état Critique ?**
On rend l'état Critique absorbant (sa ligne devient (0, 0, 0, 0, 1)). Dans cette chaîne modifiée,
une trajectoire reste bloquée dès sa première visite, donc la probabilité d'être en Critique au jour n
est exactement la probabilité de l'avoir atteint au moins une fois avant n.

**Comment obtient-on le temps moyen de retour à l'état Sain ?**
Par l'analyse au premier pas : mᵢ = 1 + Σⱼ≠Sain pᵢⱼ mⱼ, soit le système linéaire (I − Q) m = 1, où Q
est P privée de la ligne et de la colonne « Sain ». Pour un patient modéré, m ≈ 8,75 jours.

**Que se passe-t-il si un état n'a jamais été observé dans les données ?**
L'estimateur nᵢⱼ / nᵢ n'est pas défini (nᵢ = 0) : l'application utilise alors la ligne de la matrice
de référence et le signale. Le lissage de Laplace (α > 0) est une autre solution.

**Comment garantissez-vous la cohérence de la base de données ?**
Toutes les écritures liées sont regroupées dans une transaction (BEGIN IMMEDIATE … COMMIT) ; toute
erreur provoque un ROLLBACK. Les contraintes (clés étrangères, CHECK, UNIQUE, triggers) sont la
dernière ligne de défense, et des tests automatisés vérifient qu'une opération qui échoue ne laisse
aucune trace.

**Pourquoi BEGIN IMMEDIATE plutôt que BEGIN ?**
Le verrou d'écriture est pris dès le début de la transaction : deux écritures simultanées sont
exécutées l'une après l'autre au lieu d'échouer en cours de route. Cela garantit aussi que deux
patients ne reçoivent jamais le même numéro de dossier.

**Comment avez-vous vérifié que vos calculs sont justes ?**
Par 33 tests automatisés : comparaison avec des formules exactes (chaîne à deux états), vérification
de Chapman–Kolmogorov (P⁷ = P³·P⁴) et du théorème de Kac, simulation de Monte-Carlo, et consistance
de l'estimateur sur une très longue trajectoire simulée.
