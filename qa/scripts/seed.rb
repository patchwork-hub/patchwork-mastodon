# frozen_string_literal: true

abort unless Rails.env.development? && %w(nm477 nmpeer nme2e).include?(ApplicationRecord.connection_db_config.database)
Rails.logger.level = Logger::WARN
roles = { 'owner' => 'Owner', 'admin' => 'Admin', 'moderator' => 'Moderator', 'alice' => nil, 'bob' => nil, 'charlie' => nil, 'channel_test' => nil, 'restricted_user' => nil }
roles.slice!('owner', 'bob') if ENV['QA_SITE'] == '1'
Chewy.strategy(:bypass) do
  roles.each do |name, role|
    if (existing = Account.find_local(name))
      if name == 'admin' && existing.user.email != 'admin@example.test'
        existing.user.skip_reconfirmation!
        existing.user.update!(role: UserRole.find_by!(name: 'Admin'), email: 'admin@example.test', password: File.read(File.join(ENV.fetch('QA_PASSWORDS'), 'admin')))
      end
      next
    end
    account = Account.new(username: name, locked: name == 'charlie', discoverable: true, indexable: true)
    user = User.new(account: account, email: "#{name}@example.test", agreement: true, confirmed_at: Time.current, bypass_registration_checks: true, password: File.read(File.join(ENV.fetch('QA_PASSWORDS'), name)), role_id: role && UserRole.find_by!(name: role).id)
    user.save!
    user.approve! unless user.approved?
    account.silence! if name == 'restricted_user'
  end
end
abort unless Account.find_local('owner').user.role.name == 'Owner'
puts 'QA accounts ready'
if (channel = Account.find_local('channel_test'))
  community = NewsmastMastodon::Community.find_or_create_by!(slug: 'qa-channel') { |c| c.name = 'QA Channel' }
  role = UserRole.find_or_create_by!(name: 'UserAdmin')
  channel.user.update!(role: role)
  membership = NewsmastMastodon::CommunityAdmin.find_or_initialize_by(account_id: channel.id, patchwork_community_id: community.id)
  membership.update!(role: role.name, account_status: :active, is_boost_bot: true, username: channel.username)
  puts 'Channel membership ready'
end
NewsmastMastodon::ServerSetting.where(name: 'Local only posts').first_or_initialize.update!(value: true)
# These are local QA fixture strings, never application UI.
# rubocop:disable I18n/RailsI18n/DecorateString
Rule.kept.find_or_create_by!(text: 'Use synthetic test data only. Keep interactions inside the local QA environment.')
if ENV['QA_SITE'] == '0'
  Chewy.strategy(:mastodon) do
    alice = Account.find_local('alice')
    owner = Account.find_local('owner')
    FollowService.new.call(owner, alice) unless owner.following?(alice)
    welcome = 'Welcome to the Loopsider integration instance. Search for #LoopsiderQA to find this test post.'
    PostStatusService.new.call(alice, text: welcome, visibility: :public, local_only: true) unless alice.statuses.exists?(text: welcome)
  end
end
# rubocop:enable I18n/RailsI18n/DecorateString
