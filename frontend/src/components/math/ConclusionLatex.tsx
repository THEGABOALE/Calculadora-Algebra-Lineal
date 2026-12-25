import React from 'react';
import katex from 'katex';

/**
 * Conclusión de un método numérico, que baja de línea cuando no cabe.
 *
 * KaTeX no parte lo que está dentro de \text{}: la frase quedaba en un solo
 * renglón y se cortaba. Acá cada palabra va en su propio \text{} con un
 * \allowbreak al lado, y se dibuja fuera del modo "display", que sí admite
 * cortes. Si algún tramo aun así no cabe, se desliza dentro de su caja.
 */
function conCortes(latex: string): string {
  return latex.replace(/\\text\{([^{}]*)\}/g, (_, texto: string) =>
    texto
      .split(/(?<= )/)
      .map((palabra) => `\\allowbreak\\text{${palabra}}`)
      .join('') + '\\allowbreak ',
  );
}

export function ConclusionLatex({ latex }: { latex?: string }) {
  const html = React.useMemo(
    () => katex.renderToString(conCortes(latex || ''), { throwOnError: false }),
    [latex],
  );

  return (
    <div
      className="my-4 overflow-x-auto overflow-y-hidden text-center leading-loose"
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}

export default ConclusionLatex;
