{ lib, stdenv, python3, yt-dlp, ffmpeg, makeWrapper }:

let
  python = python3.withPackages (ps: [ ps.pyside6 ]);
in
stdenv.mkDerivation {
  pname = "grab";
  version = "1.1.0";

  src = ./.;

  nativeBuildInputs = [ makeWrapper ];
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    mkdir -p $out/bin $out/share/grab $out/share/applications $out/share/icons/hicolor
    install -m 755 app.py $out/share/grab/app.py
    install -m 644 packaging/grab.desktop $out/share/applications/grab.desktop
    cp -r packaging/hicolor/. $out/share/icons/hicolor/
    makeWrapper "${python.interpreter}" $out/bin/grab \
      --add-flags "$out/share/grab/app.py" \
      --prefix PATH : "${yt-dlp}/bin:${ffmpeg}/bin"
    runHook postInstall
  '';

  meta = with lib; {
    description = "Download videos with a small desktop front-end for yt-dlp";
    homepage = "https://vanguardarts.vip/";
    license = licenses.mit;
    mainProgram = "grab";
    platforms = platforms.linux;
  };
}
