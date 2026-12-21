class Agweather < Formula
  desc "Compare agricultural weather and estimate irrigation needs"
  homepage "https://github.com/dl-alexandre/agweather-cli"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.2.0/agweather-darwin-arm64.tar.gz"
      sha256 "f6576b3f0e4bb2cd7cc04e6ebca5c361e47ae9e1d6456edc8cf2debbdca90780"
    end

    on_intel do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.2.0/agweather-darwin-amd64.tar.gz"
      sha256 "c143fdec48bdc2d02bde58daa1140973b1e199b03a5274c1ffa979d566fc56a4"
    end
  end

  on_linux do
    on_arm do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.2.0/agweather-linux-arm64.tar.gz"
      sha256 "da33f12a220268cd20284ce054d02c34b3e8117f9422492d50f62b28d0555b23"
    end

    on_intel do
      url "https://github.com/dl-alexandre/agweather-cli/releases/download/v0.2.0/agweather-linux-amd64.tar.gz"
      sha256 "3d56f2762f35ae6e8c00efa1d9683766c5414439fcf08f787720d8831218f414"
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
