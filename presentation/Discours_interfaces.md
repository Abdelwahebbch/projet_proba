# Discours : le projet expliqué à travers ses interfaces

Durée estimée : **6 à 7 minutes**, application ouverte à l'écran.
Les passages en *italique entre crochets* sont des gestes à faire, pas du texte à lire.

**Avant de commencer :** lancer `streamlit run app.py`, puis garder le modèle « Référence » par défaut.
Patient utilisé : **PAT-00022, MANSOURI Salma**, état actuel « Modérée ».

| Étape | Page | Durée |
|:-:|---|:-:|
| 1 | Introduction | 0:40 |
| 2 | Tableau de bord | 0:50 |
| 3 | Patients et Observations | 1:00 |
| 4 | Prédiction | 2:00 |
| 5 | Modèles de Markov | 1:15 |
| 6 | Historique & audit, Théorie | 0:30 |
| 7 | Conclusion | 0:35 |

---

## 1. Introduction

*[Application ouverte sur le tableau de bord]*

Bonjour à toutes et à tous.

Imaginons un patient dont l'état est modéré aujourd'hui. Dans une semaine, sera-t-il guéri, stable, ou dans un état critique ? Personne ne peut le dire avec certitude, mais on peut calculer la probabilité de chaque possibilité. C'est ce que fait mon projet, Markov Santé, à l'aide d'une chaîne de Markov.

Le principe est le suivant : un patient se trouve chaque jour dans l'un de cinq états, Sain, Légère, Modérée, Sévère ou Critique. Et son état de demain ne dépend que de son état d'aujourd'hui.

Je vais vous présenter le projet en parcourant l'application. Toutes les données sont synthétiques : c'est une démonstration académique, pas un outil médical.

## 2. Tableau de bord

Voici le tableau de bord. En haut, on voit le contenu de la base : 30 patients et près de 1 500 observations.

À gauche, la répartition des patients selon leur état actuel. À droite, la loi stationnaire, c'est-à-dire la répartition vers laquelle le modèle tend à long terme : environ 49 % du temps dans l'état Sain, et 7 % dans l'état Critique.

*[Descendre vers la matrice]*

Plus bas se trouve le cœur du projet : la matrice de transition. Chaque ligne correspond à l'état d'aujourd'hui, chaque colonne à l'état de demain. Par exemple, un patient en état modéré a 45 % de chances de le rester le lendemain. Chaque ligne a pour somme 1.

À côté, l'application liste les patients à surveiller, avec leur probabilité d'être en état critique dans sept jours.

## 3. Patients et Observations

*[Page Patients]*

La page Patients permet de rechercher, créer, modifier ou supprimer un dossier. Quand on crée un patient avec sa première observation, les deux sont enregistrés ensemble, ou pas du tout : la base ne peut pas contenir un dossier à moitié créé.

*[Page Observations, choisir PAT-00022]*

La page Observations contient le suivi quotidien. Prenons cette patiente : la courbe montre son évolution, jour après jour, entre les cinq états.

Ces observations ont deux rôles. La dernière sert de point de départ à la prédiction. Et l'ensemble des passages d'un état à l'autre, comptés dans ce tableau, sert à estimer la matrice de transition.

## 4. Prédiction

*[Page Prédiction, même patiente, horizon 7, cliquer sur « Calculer la prédiction »]*

Nous arrivons à la page principale. Je garde la même patiente, dont le dernier état est « Modérée », je choisis un horizon de sept jours, et je lance le calcul.

Derrière ce bouton, il y a une seule formule : pi de n égale pi de zéro, multiplié par P puissance n. On part de l'état actuel, et on applique la matrice une fois par jour.

Le résultat : dans sept jours, l'état le plus probable est Sain, avec 42 %. Au total, elle a 61 % de chances d'aller mieux qu'aujourd'hui, et 22 % d'aller moins bien.

L'application donne aussi le risque de passer au moins une fois par l'état critique d'ici là : environ 27 %. Et le temps moyen avant le retour à l'état Sain : 8,8 jours.

*[Onglet Évolution]*

Sur ce graphique, on suit la probabilité de chaque état au fil des jours. Au départ, 100 % Modérée ; puis la probabilité d'être sain augmente.

*[Onglet Calcul détaillé]*

Le modèle n'est pas une boîte noire : l'onglet Calcul détaillé montre chaque étape, avec les vrais nombres.

*[Onglet Vérification Monte-Carlo]*

Enfin, pour vérifier, l'application simule 5 000 trajectoires aléatoires et compare les fréquences obtenues aux probabilités exactes. L'écart maximal est d'environ 1,5 point : la simulation confirme le calcul.

## 5. Modèles de Markov

*[Page Modèles de Markov, onglet Matrice & graphe]*

Mais d'où vient cette matrice ? C'est l'objet de la page Modèles. Le graphe représente les mêmes probabilités que la matrice : chaque état est un nœud, chaque flèche une transition possible.

*[Onglet Propriétés]*

L'onglet Propriétés montre que la chaîne est irréductible et apériodique. La conséquence est importante : la loi stationnaire existe, elle est unique, et toutes les prédictions finissent par s'en rapprocher. Pour notre patiente, au bout d'un mois environ, l'état de départ ne compte presque plus. Le modèle est donc surtout utile à court terme.

*[Onglet Estimer depuis les données]*

La matrice par défaut contient des valeurs fictives, fixées à la main. Mais l'application peut aussi l'estimer par maximum de vraisemblance. On compte les passages de i vers j, et on divise par le nombre total de départs de i. Sur 1 371 transitions, on retrouve la matrice qui a généré les données, avec un écart maximal de 0,044.

On peut enfin saisir sa propre matrice, par exemple pour simuler l'effet d'un traitement.

## 6. Historique & audit, Théorie

*[Page Historique & audit]*

La page Historique conserve les prédictions enregistrées, ainsi qu'un journal d'audit rempli automatiquement par la base de données.

*[Page Théorie]*

Et la page Théorie regroupe les démonstrations, avec un exemple interactif.

## 7. Conclusion

Pour conclure, une matrice de cinq lignes et cinq colonnes suffit à produire des prédictions que l'on peut expliquer, vérifier et visualiser.

Le modèle a des limites : il n'a pas de mémoire, ses probabilités ne changent pas dans le temps, et il applique la même matrice à tous les patients. On pourrait l'améliorer avec une matrice par tranche d'âge ou par maladie, ou en tenant compte des deux derniers jours au lieu d'un seul.

Je vous remercie de votre attention, et je reste à votre disposition pour répondre à vos questions.
