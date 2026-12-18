# typed: false
# frozen_string_literal: true

class Grokipedia < Formula
  desc "Unofficial command-line interface for the Grokipedia API"
  homepage "https://github.com/dl-alexandre/Grokipedia-CLI"
  version "0.1.4"
  license "MIT"

  on_macos do
    if Hardware::CPU.intel?
      url "https://github.com/dl-alexandre/Grokipedia-CLI/releases/download/v0.1.4/grokipedia-darwin-amd64.tar.gz"
      sha256 "70e25b766b082dca56604f767b356daed1fb1be4e2642d0ba4a96ef807a4dc99"

      define_method(:install) do
        bin.install "grokipedia"
      end
    end
    if Hardware::CPU.arm?
      url "https://github.com/dl-alexandre/Grokipedia-CLI/releases/download/v0.1.4/grokipedia-darwin-arm64.tar.gz"
      sha256 "8608287322e001c6ae4ad5c572fa2c224bdadbdd7ef93235e070192cb67eebfb"

      define_method(:install) do
        bin.install "grokipedia"
      end
    end
  end

  on_linux do
    if Hardware::CPU.intel? && Hardware::CPU.is_64_bit?
      url "https://github.com/dl-alexandre/Grokipedia-CLI/releases/download/v0.1.4/grokipedia-linux-amd64.tar.gz"
      sha256 "edb52df352a3d56f4ba8a51ad36ad0ce9da5620bbf080c9d54c06e5f7d54543a"

      define_method(:install) do
        bin.install "grokipedia"
      end
    end
    if Hardware::CPU.arm? && Hardware::CPU.is_64_bit?
      url "https://github.com/dl-alexandre/Grokipedia-CLI/releases/download/v0.1.4/grokipedia-linux-arm64.tar.gz"
      sha256 "25c1fc9db45672de8939a5cac59b10d69bd05642b1c904f22a0d138d5bbadd9b"

      define_method(:install) do
        bin.install "grokipedia"
      end
    end
  end

  test do
    system "#{bin}/grokipedia", "--help"
  end
end
