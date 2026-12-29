# frozen_string_literal: true

abort unless Rails.env.development? && ApplicationRecord.connection_db_config.database == 'nmpeer'

actor = Account.find_local('bob')
remote = Account.find_by!(username: 'alice', domain: '127.0.0.1:3100')
fetch = lambda do |url|
  abort 'Unexpected collection origin' unless url.to_s.start_with?('https://127.0.0.1:3100/')

  Request.new(:get, url, follow: false).on_behalf_of(actor).add_headers('Accept' => 'application/activity+json').perform do |response|
    abort "Collection HTTP #{response.code}" unless response.code == 200
    JSON.parse(response.body.to_s)
  end
end
collection = fetch.call(remote.collections_url)
page = fetch.call(collection.fetch('first'))
abort 'Incorrect collection page' unless page.fetch('partOf') == remote.collections_url && page.fetch('id') == collection.fetch('first')

ActivityPub::FetchFeaturedCollectionsCollectionService.new.call(remote)
puts 'PASS signed featured collection and first page on port 3100'
