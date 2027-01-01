#!/usr/bin/perl
# Aviso de disco no Telegram, curto e em português. O Scrutiny roda este arquivo
# (SCRUTINY_NOTIFY_URLS=script://...) e passa os dados em variáveis SCRUTINY_*.
# Só usa perl e curl, que já vêm na imagem. Token e chat ID vêm de AVISO_TELEGRAM (env_file).
# Ver o texto sem enviar: AVISO_SO_MOSTRAR=1
use strict;
use warnings;

# Modelo -> nome no servidor (as letras sda, sdb... mudam a cada boot).
my %DISCOS = (
    'ST3500418AS'  => 'disco1 (Seagate 500 GB)',
    'ST500DM002'   => 'disco2 (Seagate 500 GB)',
    'WD20EARS'     => 'disco4 (WD 2 TB)',
    'ST2000LX001'  => 'disco5 (Seagate 2 TB)',
    'SA400S37'     => 'SSD do sistema (Kingston)',
);

# Código SMART -> [texto, tipo]. "desgaste" = o disco está estragando; "cabo" = ligação.
my %PROBLEMAS = (
    5   => ['setores estragados',                       'desgaste'],
    10  => ['falhas ao começar a girar',                'desgaste'],
    184 => ['erros internos do disco',                  'desgaste'],
    187 => ['erros de leitura sem conserto',            'desgaste'],
    188 => ['comandos sem resposta',                    'cabo'],
    196 => ['trocas de setor estragado',                'desgaste'],
    197 => ['setores suspeitos',                        'desgaste'],
    198 => ['setores que não dá para ler',              'desgaste'],
    199 => ['erros de comunicação pelo cabo',           'cabo'],
);

my $API    = $ENV{AVISO_API} || 'http://localhost:8080/api';
my $tipo   = $ENV{SCRUTINY_FAILURE_TYPE}  || '';
my $serie  = $ENV{SCRUTINY_DEVICE_SERIAL} || '';
my $device = $ENV{SCRUTINY_DEVICE_NAME}   || '';

# Se a consulta falhar, o aviso sai do mesmo jeito, só que sem os números.
my ($disco, $atual, $antes) = eval { consultar() };
my $nome = nome_do_disco($disco);

# Só avisa quando os números mudam. O repeat_notifications do Scrutiny tem que ficar LIGADO:
# desligado, ele compara um valor que é sempre 0 em quase todos os itens e nunca mais avisa.
# AVISO_SO_GRAVAR=1 guarda os números atuais sem enviar.
my $estado = ($ENV{AVISO_ESTADO} || '/opt/scrutiny/config/avisar-estado') . '-' . ($serie =~ s/[^\w-]/_/gr);
my $numeros = $atual ? numeros() : '';
unless ($ENV{AVISO_SO_MOSTRAR}) {
    if ($ENV{AVISO_SO_GRAVAR}) { guardar() if $numeros; exit 0 }
    exit 0 if $numeros && $numeros eq guardado();
}
enviar(montar());
guardar() if $numeros && !$ENV{AVISO_SO_MOSTRAR};    # só depois de enviar: se falhar, tenta na próxima

# Itens reprovados que interessam. O 195 fica fora: nos Seagate ele muda todo dia e não indica defeito.
sub reprovados {
    my $attrs = $atual ? $atual->{attrs} : {};
    return grep { $_ != 195 && (($attrs->{$_}{status} || 0) & 5) } sort { $a <=> $b } grep { /^\d+$/ } keys %$attrs;
}

sub numeros {
    return join ' ', $tipo, map { $PROBLEMAS{$_} ? "$_=" . valor($_, $atual->{attrs}{$_}) : $_ } reprovados();
}

sub guardado {
    open my $f, '<', $estado or return '';
    my $l = <$f>;
    close $f;
    chomp $l if defined $l;
    return defined $l ? $l : '';
}

sub guardar {
    open my $f, '>', $estado or die "não consegui gravar $estado: $!\n";
    print $f "$numeros\n";
    close $f or die "não consegui gravar $estado: $!\n";
}

sub montar {
    return "✅ <b>Aviso de teste dos discos</b>\nSe você leu isto, está funcionando."
        if $tipo eq 'EmailTest';
    return "🟡 <b>Não consegui ler o $nome</b>\n"
        . "<b>O que fazer:</b> veja se o disco aparece no servidor. Se não, confira os cabos dele."
        if $tipo eq 'CollectorError';
    return "🟡 <b>Sem notícias do $nome</b>\nA checagem de saúde dele não rodou no horário.\n"
        . "<b>O que fazer:</b> reinicie o Scrutiny no Komodo."
        if $tipo eq 'MissedUpload';

    my (@linhas, %tipos);
    my $attrs = $atual ? $atual->{attrs} : {};
    for my $id (reprovados()) {    # status 1 = reprovado pelo disco, 4 = pelo Scrutiny
        my ($texto, $classe) = @{ $PROBLEMAS{$id} || ["problema no item SMART $id", 'outro'] };
        $tipos{$classe} = 1;
        my $agora = valor($id, $attrs->{$id});
        my $velho = $antes && $antes->{attrs}{$id} ? valor($id, $antes->{attrs}{$id}) : undef;
        my $linha = $PROBLEMAS{$id} ? "$agora $texto" : "$texto: $agora";
        $linha .= " (antes: $velho)" if defined $velho && $velho != $agora;
        push @linhas, "• $linha";
    }
    @linhas = ('• não consegui ler os detalhes, veja no Scrutiny') unless @linhas;

    my $grave = $tipo eq 'SmartFailure';
    my $titulo = $grave ? "🔴 <b>O $nome está falhando</b>" : "🟡 <b>Atenção com o $nome</b>";
    my $fazer
        = $grave ? 'copie hoje o que importa e troque o disco.'
        : $tipos{desgaste} ? 'copie o que importa para outro disco. Ele pode parar.'
        : $tipos{cabo} && !$tipos{outro} ? 'desligue o servidor e reencaixe os cabos do disco.'
        : 'abra o Scrutiny para ver os detalhes.';
    return join "\n", $titulo, @linhas, "<b>O que fazer:</b> $fazer",
        'https://scrutiny.jamaltec.com';
}

# O 188 guarda três contadores num número só; o total fica nos 16 bits de baixo.
sub valor {
    my ($id, $a) = @_;
    my $v = $a->{raw_value} || 0;
    return $id == 188 ? $v & 0xFFFF : $v;
}

sub nome_do_disco {
    my ($d) = @_;
    return html($ENV{SCRUTINY_FRIENDLY_NAME}) if $ENV{SCRUTINY_FRIENDLY_NAME};
    my $modelo = $d ? $d->{model_name} || '' : '';
    for my $m (keys %DISCOS) { return $DISCOS{$m} if index($modelo, $m) >= 0 }
    return html('disco ' . ($modelo || $device || 'desconhecido'));
}

sub consultar {
    die "sem número de série\n" unless $serie;
    my $resumo = baixar("$API/summary")->{data}{summary};
    for my $chave (keys %$resumo) {
        my $d = $resumo->{$chave}{device};
        next unless ($d->{serial_number} || '') eq $serie;
        my $r = eval { baixar("$API/device/$chave/details?duration_key=month")->{data}{smart_results} };
        my @r = sort { $b->{date} cmp $a->{date} } @{ $r || [] };
        return ($d, $r[0], $r[1]);
    }
    die "disco não encontrado\n";
}

sub baixar {
    my ($url) = @_;
    open my $f, '-|', 'curl', '-fsS', '--max-time', '15', $url or die "curl: $!\n";
    local $/;
    my $txt = <$f>;
    close $f or die "falha ao ler $url\n";
    return ler_json(\$txt);
}

# Leitor mínimo de JSON (a imagem não traz JSON::PP nem jq).
sub ler_json {
    my ($t) = @_;
    $$t =~ /\G\s*/gc;
    if ($$t =~ /\G\{\s*/gc) {
        my %h;
        until ($$t =~ /\G\s*\}/gc) {
            my $k = ler_json($t);
            $$t =~ /\G\s*:/gc or die "JSON inválido\n";
            $h{$k} = ler_json($t);
            $$t =~ /\G\s*,/gc;
        }
        return \%h;
    }
    if ($$t =~ /\G\[\s*/gc) {
        my @l;
        until ($$t =~ /\G\s*\]/gc) { push @l, ler_json($t); $$t =~ /\G\s*,/gc }
        return \@l;
    }
    if ($$t =~ /\G"((?:[^"\\]++|\\.)*+)"/gcs) { my $s = $1; $s =~ s/\\(["\\\/])/$1/g; return $s }
    return $1    if $$t =~ /\G(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)/gc;
    return 1     if $$t =~ /\Gtrue/gc;
    return 0     if $$t =~ /\Gfalse/gc;
    return undef if $$t =~ /\Gnull/gc;
    die "JSON inválido\n";
}

sub html { my ($s) = @_; $s =~ s/&/&amp;/g; $s =~ s/</&lt;/g; $s =~ s/>/&gt;/g; return $s }

sub enviar {
    my ($texto) = @_;
    if ($ENV{AVISO_SO_MOSTRAR}) { print "$texto\n"; return }
    my ($token, $chats) = ($ENV{AVISO_TELEGRAM} || '') =~ m{^telegram://([^@]+)@[^?]*\?.*?\b(?:chats|channels)=([^&\s]+)}
        or die "AVISO_TELEGRAM ausente ou fora do formato\n";
    (my $corpo = $texto) =~ s/(["\\])/\\$1/g;
    $corpo =~ s/\n/\\n/g;
    my $erro = 0;
    for my $chat (split /,/, $chats) {
        # Pela entrada padrão, para o token não aparecer na lista de processos.
        open my $c, '|-', 'curl', '-fsS', '-o', '/dev/null', '--max-time', '15', '--retry', '2', '-K', '-'
            or die "curl: $!\n";
        print $c qq{url = "https://api.telegram.org/bot$token/sendMessage"\n},
            qq{data-urlencode = "chat_id=$chat"\n}, qq{data-urlencode = "text=$corpo"\n},
            qq{data = "parse_mode=HTML"\n}, qq{data = "disable_web_page_preview=true"\n};
        close $c or $erro = 1;
    }
    exit 1 if $erro;
}
