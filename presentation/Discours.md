# Discours 1 : présentation PowerPoint (Abdelwaheb)

Durée : **environ 4 minutes**, 11 diapositives, avec `Presentation_Markov_Sante_Simple.pptx`.
Boubakker enchaîne ensuite avec l'application (`Discours_interfaces.md`).
Le même texte figure dans les notes de chaque diapositive de cette version du PowerPoint.

---

## Diapositive 1 — Titre

Bonjour, et merci d'être avec nous.

Avec mon collègue Boubakker, nous vous présentons notre projet de probabilités : prédire l'état de santé d'un patient avec une chaîne de Markov. Je commence par le modèle, puis Boubakker vous montrera l'application web.

## Diapositive 2 — Dans 7 jours, comment ira ce patient ?

Voici un patient en état modéré aujourd'hui. Dans sept jours, il peut aller mieux, rester stable ou s'aggraver.

Nous ne pouvons pas le savoir avec certitude. Mais nous pouvons calculer la probabilité de chaque possibilité.

## Diapositive 3 — Cinq états, un pas par jour

Nous avons choisi cinq états, du moins grave au plus grave : Sain, Légère, Modérée, Sévère et Critique. Chaque jour, le patient est dans un seul de ces états.

L'idée de Markov est simple : pour prévoir demain, il suffit de connaître aujourd'hui. Ce qui s'est passé avant ne compte pas.

## Diapositive 4 — La matrice de transition

Toutes les chances de passage sont dans ce tableau : c'est la matrice de transition. À gauche, l'état d'aujourd'hui. En haut, l'état de demain.

Regardons la ligne « Modérée » : le patient a 45 % de chances de rester modéré, 35 % d'aller mieux et 20 % de s'aggraver. Le total fait toujours 100 %. Ces valeurs sont fictives.

## Diapositive 5 — Prédire, jour après jour

Pour prédire, nous partons de l'état d'aujourd'hui, et nous appliquons la matrice une fois par jour.

Aujourd'hui, le patient est modéré à 100 %. Demain, les probabilités se répartissent entre les cinq états. Et au jour 7, Sain devient l'état le plus probable.

C'est ce que dit la formule : pi de n égale pi de zéro, multiplié par P puissance n.

## Diapositive 6 — Le résultat dans 7 jours

Pour bien comprendre le résultat, imaginons 100 patients modérés comme celui-ci. Dans sept jours, environ 42 seraient sains, et 10 seraient en état critique.

Deux autres résultats sont utiles. Le risque de passer au moins une fois par l'état critique pendant ces sept jours est d'environ 27 %. Et il faut en moyenne 8,8 jours pour revenir à l'état Sain.

## Diapositive 7 — Le long terme

Que se passe-t-il plus tard ? Les courbes bougent beaucoup au début, puis elles deviennent plates. C'est la loi stationnaire.

Après un mois environ, l'état de départ ne compte presque plus. Notre prédiction est donc surtout utile à court terme.

## Diapositive 8 — Apprendre la matrice avec les données

Nous pouvons aussi calculer la matrice à partir des données. Il suffit de compter.

Par exemple, nos patients simulés ont passé 207 jours en état modéré. Le lendemain, ils y étaient encore 101 fois. 101 divisé par 207, cela donne 49 %, proche des 45 % de départ. Cette méthode s'appelle le maximum de vraisemblance.

## Diapositive 9 — L'application

Nous avons mis ce modèle dans une application web en Python. Elle a trois parties : les pages que l'on utilise, les calculs de Markov, et la base de données.

Quand nous enregistrons quelque chose, soit tout est enregistré, soit rien ne l'est. Les données restent donc cohérentes.

## Diapositive 10 — Vérifications et limites

Nous avons vérifié nos calculs avec 33 tests automatiques, et avec des milliers de trajectoires simulées au hasard.

Notre modèle a aussi des limites : il ne tient pas compte du passé, il utilise la même matrice pour tous les patients, et nos données sont fictives. Il n'a donc pas de valeur médicale.

## Diapositive 11 — À retenir

Pour conclure, retenons trois choses : chaque jour, un patient peut changer d'état ou y rester, une matrice donne les chances de passage, et en la répétant, nous pouvons prédire son évolution.

Je laisse maintenant la parole à Boubakker, qui va vous montrer l'application.

---

## Si le professeur pose des questions

**Pourquoi une chaîne de Markov ?**
Parce que chaque résultat s'explique par un calcul de matrices, et que c'est une application directe du cours.

**Pourquoi la loi stationnaire est-elle unique ?**
Parce que notre chaîne est irréductible (tous les états communiquent) et apériodique, avec un nombre fini d'états.

**Pourquoi 27 % de risque critique, alors qu'il y a 10 patients critiques sur 100 au jour 7 ?**
Les 10 patients sont en état critique exactement au jour 7. Les 27 % comptent tous ceux qui y sont passés au moins une fois pendant les sept jours, même s'ils en sont sortis.

**Comment calculons-nous ce risque de 27 % ?**
Nous rendons l'état Critique absorbant : une fois atteint, on y reste. La probabilité d'y être au jour n est alors celle de l'avoir atteint au moins une fois.

**Comment calculons-nous le temps moyen de retour à l'état Sain ?**
Nous résolvons le système (I − Q) m = 1, où Q est la matrice P sans la ligne et la colonne « Sain ».
