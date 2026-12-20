#!/usr/bin/env ruby
# update-formulas.rb — Auto-discover formulas and update versions/SHA256 from GitHub releases
require 'octokit'
require 'open-uri'
require 'digest'

client = Octokit::Client.new(access_token: ENV['GITHUB_TOKEN'])
updated = []
errors = []
formula_dir = ENV.fetch('FORMULA_DIR', 'Formula')

Dir.glob("#{formula_dir}/*.rb").sort.each do |formula_file|
  formula = File.basename(formula_file, '.rb')
  formula_content = File.read(formula_file)

  repo = formula_content[/homepage "https:\/\/github\.com\/([^"]+)"/, 1]
  unless repo
    puts "Skipping #{formula}: no GitHub homepage"
    next
  end

  # Homebrew infers the version from tagged release URLs for binary formulas.
  old_tag = formula_content[%r{/releases/download/([^/]+)/}, 1]
  current_version = formula_content[/version "([^"]+)"/, 1]
  current_version ||= old_tag if old_tag&.match?(/\Av?\d+\.\d+\.\d+\z/)
  unless current_version
    puts "Skipping #{formula}: no version or versioned release URL"
    next
  end

  begin
    release = client.latest_release(repo)
    # Homebrew versions omit the tag's conventional leading v. Keep the
    # original tag separately for release URLs, which still include it.
    new_tag = release.tag_name
    new_version = new_tag.sub(/\Av/, '')
    same_version = new_version == current_version.sub(/\Av/, '')

    if same_version
      puts "#{formula} is up to date (#{new_version})"
      next
    end

    puts "Updating #{formula}: #{current_version} -> #{new_version}"

    new_content = formula_content.gsub(/version "[^"]+"/, %(version "#{new_version}"))

    # Replace release tag in download URLs
    if old_tag
      new_content = new_content.gsub(
        %r{/releases/download/#{Regexp.escape(old_tag)}/},
        "/releases/download/#{new_tag}/"
      )

      old_ver = old_tag.sub(/^v/, '')
      new_ver = new_version.sub(/^v/, '')
      new_content = new_content.gsub("_#{old_ver}_", "_#{new_ver}_")
    end

    failed_urls = []
    new_content.scan(/url "(https:[^"]+)"/).flatten.uniq.each do |url|
      begin
        puts "  Downloading #{url}..."
        data = URI.open(url, 'Authorization' => "token #{ENV['GITHUB_TOKEN']}").read
        sha256 = Digest::SHA256.hexdigest(data)
        new_content = new_content.gsub(
          /(#{Regexp.escape(url)}"\s+sha256 ")[^"]+/
        ) { "#{Regexp.last_match(1)}#{sha256}" }
        puts "  SHA256: #{sha256}"
      rescue StandardError => e
        puts "  Error: Could not download #{url}: #{e.message}"
        failed_urls << url
      end
    end

    core_platforms = %w[darwin-amd64 darwin-arm64 linux-amd64 Darwin_x86_64 Darwin_arm64 Linux_x86_64]
    core_failures = failed_urls.select { |u| core_platforms.any? { |p| u.include?(p) } }
    if core_failures.any?
      puts "WARNING: Failed to download core platforms for #{formula}"
      puts "Skipping #{formula} - release assets may not be published yet"
      next
    end

    File.write(formula_file, new_content)
    updated << { formula: formula, version: new_version, repo: repo }
  rescue StandardError => e
    puts "Error processing #{repo}: #{e.message}"
    errors << "#{formula} (#{repo}): #{e.message}"
  end
end

if updated.any?
  branch_name = "update-formulas-#{Time.now.strftime('%Y%m%d-%H%M%S')}"
  system('git', 'checkout', '-b', branch_name, exception: true)
  system('git', 'add', "#{formula_dir}/", exception: true)

  commit_message = updated.map { |u| "#{u[:formula]}: #{u[:version]}" }.join("\n")
  system('git', 'commit', '-m', "Update formulas\n\n#{commit_message}", exception: true)
  system('git', 'push', 'origin', branch_name, exception: true)

  pr_body = updated.map do |u|
    "- **#{u[:formula]}**: #{u[:version]} ([#{u[:repo]}](https://github.com/#{u[:repo]}/releases))"
  end.join("\n")

  tap_repo = ENV.fetch('TAP_REPO', 'dl-alexandre/homebrew-tap')
  tap_branch = ENV.fetch('TAP_BRANCH', 'master')
  client.create_pull_request(
    tap_repo,
    tap_branch,
    branch_name,
    'Update formulas',
    "This PR updates the following formulas:\n\n#{pr_body}"
  )

  File.open(ENV['GITHUB_OUTPUT'], 'a') do |f|
    f.puts 'pr_created=true'
    f.puts "branch_name=#{branch_name}"
  end
  puts "Created PR for #{updated.length} formula(s)"
else
  File.open(ENV['GITHUB_OUTPUT'], 'a') { |f| f.puts 'pr_created=false' }
  puts 'All formulas are up to date' if errors.empty?
end

# A lookup failure (bad token, lost repo access, API outage) must not be reported as
# "up to date": fail the job after any successful updates have been proposed.
unless errors.empty?
  warn "::error title=Formula update lookups failed::#{errors.length} formula(s) could not be checked"
  errors.each { |e| warn "  #{e}" }
  exit 1
end
