# frozen_string_literal: true

abort unless Rails.env.development? && %w(nm477 nmpeer nme2e).include?(ApplicationRecord.connection_db_config.database)
Rails.logger.level = Logger::WARN
%w(alice bob charlie).each do |name|
  user = Account.find_local(name)&.user
  next unless user

  app = Doorkeeper::Application.find_by!(superapp: true)
  file = File.join(ENV.fetch('QA_PASSWORDS'), "#{name}.token")
  next if File.exist?(file) && Doorkeeper::AccessToken.by_token(File.read(file))&.accessible?

  token = Doorkeeper::AccessToken.create!(application: app, resource_owner_id: user.id, scopes: 'read write follow')
  File.write(file, token.plaintext_token, perm: 0o600)
end
