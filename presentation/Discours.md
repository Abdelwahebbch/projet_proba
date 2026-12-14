# Discours 1 : présentation PowerPoint (Abdelwaheb)

Durée : **environ 4 minutes**, 11 diapositives. Boubakker enchaîne ensuite avec l'application (`Discours_interfaces.md`).
Le même texte figure dans les notes de chaque diapositive du PowerPoint.

---

## Diapositive 1 — Titre

Bonjour, et merci d'être avec nous.

Avec mon collègue Boubakker, nous vous présentons notre projet de probabilités : prédire l'état de santé d'un patient avec une chaîne de Markov. Je commence par le modèle, puis Boubakker vous montrera l'application web.

## Diapositive 2 — Anticiper l'évolution d'un patient

Notre question est simple : dans sept jours, dans quel état sera ce patient ?

Nous ne pouvons pas le savoir avec certitude, car il peut guérir, rester stable ou s'aggraver. Nous calculons donc la probabilité de chaque état possible.

## Diapositive 3 — Cinq états, un pas d'un jour

Nous avons choisi cinq états : Sain, Légère, Modérée, Sévère et Critique. Un pas correspond à un jour.

Nous utilisons la propriété de Markov : l'état de demain dépend seulement de l'état d'aujourd'hui, et non du passé.

## Diapositive 4 — La matrice de transition P

Voici la matrice de transition. Les lignes donnent l'état d'aujourd'hui, et les colonnes l'état de demain.

Par exemple, un patient en état modéré a 45 % de chances de le rester demain. La somme de chaque ligne est égale à 1. Ces valeurs sont fictives.

## Diapositive 5 — Prédire : π(n) = π(0) · Pⁿ

Pour prédire, nous utilisons une seule formule : pi de n égale pi de zéro, multiplié par P puissance n. Nous partons de l'état actuel, et nous appliquons la matrice une fois par jour.

Sur le graphique, les courbes finissent par se stabiliser : c'est la loi stationnaire.

## Diapositive 6 — Exemple : un patient en état modéré

Prenons un patient en état modéré. Dans sept jours, l'état le plus probable est Sain, avec 42 %. Mais il a aussi environ 27 % de risque de passer par l'état critique pendant cette période.

En moyenne, il revient à l'état Sain après 8,8 jours. Après un mois environ, l'état de départ ne compte presque plus.

## Diapositive 7 — Estimer P à partir des données

Nous pouvons aussi estimer la matrice à partir des données. Nous comptons les passages de l'état i vers l'état j, puis nous divisons par le nombre total de départs de i. C'est le maximum de vraisemblance.

Avec 1 371 transitions simulées, nous retrouvons presque la matrice de départ.

## Diapositive 8 — Une architecture en couches

Nous avons développé l'application en Python. L'interface, les calculs et la base de données sont séparés, ce qui rend le code plus simple à tester.

## Diapositive 9 — Des données fiables et cohérentes

Pour la base de données, nous utilisons des transactions : soit tout est enregistré, soit rien ne l'est. Les données restent donc toujours cohérentes.

## Diapositive 10 — Validation et limites du modèle

Nous avons vérifié nos calculs avec 33 tests automatisés et des simulations de Monte-Carlo.

Notre modèle a aussi des limites : il n'a pas de mémoire, et il utilise la même matrice pour tous les patients. Enfin, nos données sont synthétiques, donc sans valeur médicale.

## Diapositive 11 — Conclusion

Pour conclure, une simple matrice de cinq lignes et cinq colonnes nous permet de faire des prédictions faciles à expliquer.

Je laisse maintenant la parole à Boubakker, qui va vous montrer l'application.

---

## Si le professeur pose des questions

**Pourquoi une chaîne de Markov ?**
Parce que chaque résultat s'explique par un calcul de matrices, et que c'est une application directe du cours.

**Pourquoi la loi stationnaire est-elle unique ?**
Parce que notre chaîne est irréductible (tous les états communiquent) et apériodique, avec un nombre fini d'états.

**Comment calculons-nous le risque de passer par l'état critique ?**
Nous rendons l'état Critique absorbant : une fois atteint, on y reste. La probabilité d'y être au jour n est alors celle de l'avoir atteint au moins une fois.

**Comment calculons-nous le temps moyen de retour à l'état Sain ?**
Nous résolvons le système (I − Q) m = 1, où Q est la matrice P sans la ligne et la colonne « Sain ».
