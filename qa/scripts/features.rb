# frozen_string_literal: true

require 'json'
require 'yaml'
require 'date'

# This is a local case lookup, not the gem CI release certification.
gem_root, results = ARGV
File.umask(0o077)
reports = { 'host_request' => 'gem-host', 'host_spec' => 'gem-host', 'host_browser' => 'gem-browser', 'standalone_spec' => 'gem', 'postgres_subset' => 'gem-pg' }
evidence = {}
reports.each do |suite, name|
  path = File.join(results, "#{name}.json")
  next unless File.size?(path)

  JSON.parse(File.read(path)).fetch('examples').each do |example|
    file = example['file_path'].sub(%r{^.*?/spec/}, 'spec/')
    evidence[[suite, file, example['full_description']]] = example['status']
  end
end

vitest = File.join(results, 'gem-vitest.json')
if File.size?(vitest)
  JSON.parse(File.read(vitest)).fetch('testResults').each do |file|
    file.fetch('assertionResults').each do |item|
      evidence[['web_component', 'spec/javascript/host/newsmast_local_only-test.jsx', item['fullName']]] = item['status']
    end
  end
end

tap = File.join(results, 'gem-node.tap')
if File.size?(tap)
  File.foreach(tap) do |line|
    match = /^(ok|not ok) \d+ - (.+)$/.match(line)
    next unless match
    next if match[2].match?(/# (?:SKIP|TODO)/)

    evidence[['web_script', nil, match[2]]] = match[1] == 'ok' ? 'passed' : 'failed'
  end
end

rows = []
Dir[File.join(gem_root, 'config/features/*.yml')].each do |path|
  feature = YAML.safe_load_file(path, permitted_classes: [Date])
  feature.fetch('scenarios').each do |scenario|
    Array(scenario['cases']).each do |item|
      result = evidence.fetch(item.values_at('suite', 'file', 'name'), 'unmapped')
      rows << [feature['id'], feature['criticality'], scenario['id'], item['id'], item['suite'], result, scenario['expected'], item['file'], item['name']]
    end
  end
end
File.open(File.join(results, 'cases.tsv'), 'w') do |out|
  out.puts %w(feature priority scenario case suite result expectation file test).join("\t")
  rows.each { |row| out.puts row.map { |v| v.to_s.gsub(/\s+/, ' ') }.join("\t") }
end
puts rows.transpose.fetch(5, []).tally
