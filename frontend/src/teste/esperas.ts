import { configure } from "@testing-library/dom";

// `findBy` e `waitFor` desistem em 1 s por padrão: pouco com a CPU disputada. Menor que o
// `testTimeout`, para a falha ainda dizer o que não apareceu.
configure({ asyncUtilTimeout: 10_000 });
