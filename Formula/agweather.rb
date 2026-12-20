class Agweather < Formula
  desc "Compare agricultural weather and estimate irrigation needs"
  homepage "https://github.com/dl-alexandre/agweather-cli"
  version "0.1.0"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.1.0/agweather-darwin-arm64.tar.gz"
      sha256 "306bf6a2c40f896a3afd9b0f723d4e5183a167a83791cf92ccfcf02bbe634cef"
    end

    on_intel do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.1.0/agweather-darwin-amd64.tar.gz"
      sha256 "b1afa1ae5baef651e120fd127359e38a3349ac03ac3028111de5eebcfe6d9e5f"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.1.0/agweather-linux-arm64.tar.gz"
      sha256 "369296c1246ab7319f6d6cfab0d3ee590deef6b87f98c913c29994f89d4488fa"
    end

    on_intel do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.1.0/agweather-linux-amd64.tar.gz"
      sha256 "b7b88674f7a20faac6b5f48b54756923067334efe929ce89b177e2f6d6e594a7"
    end
  end

  def install
    bin.install "agweather"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/agweather version")
    assert_match "smith-river", shell_output("#{bin}/agweather stations list")
  end
end
