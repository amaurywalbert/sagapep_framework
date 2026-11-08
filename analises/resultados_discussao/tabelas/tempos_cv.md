Tempo medido por fold inclui fit + predict + métricas, não isola treinamento/inferência; 1.000 folds por algoritmo.

| model   |   n_folds |   seconds_sum |   seconds_median |
|:--------|----------:|--------------:|-----------------:|
| BR      |      1000 |       50.5351 |           0.0542 |
| KNN     |      1000 |        5.0855 |           0.0049 |
| MLP     |      1000 |     8810.2958 |           8.6610 |
| RF      |      1000 |     1599.2757 |           1.5589 |
| SVR     |      1000 |        8.9714 |           0.0091 |
