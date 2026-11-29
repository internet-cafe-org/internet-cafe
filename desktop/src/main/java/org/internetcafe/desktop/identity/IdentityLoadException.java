package org.internetcafe.desktop.identity;

import java.io.IOException;
import java.nio.file.Path;

/** Fallo al cargar la identidad del equipo, con el paso y la ruta donde ocurrió. */
public final class IdentityLoadException extends IOException {
  private static final long serialVersionUID = 1L;

  private final String step;
  private final String path;

  public IdentityLoadException(String step, Path path, Exception cause) {
    super(
        "step="
            + step
            + ", path="
            + (path == null ? "n/a" : path)
            + ", cause="
            + cause.getClass().getName()
            + ": "
            + cause.getMessage(),
        cause);
    this.step = step;
    this.path = path == null ? "n/a" : path.toString();
  }

  public String step() {
    return step;
  }

  public String path() {
    return path;
  }
}
