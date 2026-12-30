`timescale 1 ps/1 ps

// Memory model, one instance per CPU (each CPU has its own data bus and inputReady).
// While readM=1 the memory drives data = mem[address]; inputReady rises at a falling clk edge after
// a number of wait cycles (taken from tb.waits, indexed by the transaction number) and stays high
// until readM falls. Program memory is filled by the testbench (tb.mem).
module tb_cpu_mem_port_x41 (
    input         clk,
    input         reset_n,
    input         readM,
    input  [15:0] address,
    inout  [15:0] data,
    output        inputReady
);
    reg rdy = 1'b0;
    int cnt = 0;
    int ntr = 0;
    always @(negedge clk or negedge reset_n) begin
        if (!reset_n) begin
            rdy <= 1'b0; cnt <= 0;
        end else if (readM !== 1'b1) begin
            rdy <= 1'b0; cnt <= 0;
        end else if (!rdy) begin
            if (cnt >= tb.waits[ntr % 256]) begin rdy <= 1'b1; ntr <= ntr + 1; end
            else cnt <= cnt + 1;
        end
    end
    assign inputReady = rdy & (readM === 1'b1);
    assign data = (readM === 1'b1) ? tb.mem[address] : 16'hzzzz;
endmodule

module tb();

    reg clk = 1'b0;
    initial forever #5 clk = ~clk;   // posedges at 5,15,25,... negedges at 10,20,...

    logic reset_n;
    logic readM_ref;
    logic readM_dut;
    logic [15:0] address_ref;
    logic [15:0] address_dut;
    logic [15:0] num_inst_ref;
    logic [15:0] num_inst_dut;
    logic [15:0] output_port_ref;
    logic [15:0] output_port_dut;

    // ---- statistics ----
    int errors = 0, errortime = 0, samples = 0, shown = 0;
    int errors_readM = 0, errortime_readM = 0;
    int errors_address = 0, errortime_address = 0;
    int errors_num_inst = 0, errortime_num_inst = 0;
    int errors_output_port = 0, errortime_output_port = 0;
    int aux_errors = 0, aux_errortime = 0;
    bit check_en = 1'b0;   // stimulus enables comparison once the run has started

    function automatic int jit();
        int k;
        k = $urandom_range(0, 5);
        jit = (k < 3) ? k + 1 : k + 3;   // 1,2,3,6,7,8
    endfunction

    localparam int LIMIT = 'h0F00;
    logic [15:0] mem [0:65535];
    int          waits [0:255];
    logic [15:0] g_reg [0:3];
    bit          g_poison [0:3];
    int          trace [0:8191];
    int          trace_n = 0, final_pc = 0;

    wire [15:0] data_ref, data_dut;
    wire        inputReady_ref, inputReady_dut;

    tb_cpu_mem_port_x41 mem_ref (.clk(clk), .reset_n(reset_n), .readM(readM_ref), .address(address_ref),
                                 .data(data_ref), .inputReady(inputReady_ref));
    tb_cpu_mem_port_x41 mem_dut (.clk(clk), .reset_n(reset_n), .readM(readM_dut), .address(address_dut),
                                 .data(data_dut), .inputReady(inputReady_dut));

    // output_port: 16'bz bits must be z in the design too ('x bits of the reference: don't care)
    function automatic bit port_ok(input logic [15:0] r, input logic [15:0] d);
        port_ok = 1'b1;
        for (int i = 0; i < 16; i++) begin
            if (r[i] === 1'bz) begin
                if (d[i] !== 1'bz) port_ok = 1'b0;
            end else if (r[i] !== 1'bx) begin
                if (d[i] !== r[i]) port_ok = 1'b0;
            end
        end
    endfunction

    // ---------------- random program generator ----------------
    // Programs only use control flow that moves forward (every instruction is executed at most once
    // before the final self-loop), so the generator knows all register values at every instruction.
    // It avoids the instruction forms whose result the specification leaves ambiguous:
    //  - immediates/targets whose low 6 bits equal FUNC_WWD (Control.RegWrite would be 0),
    //  - ORI with imm[7]=1 (sign vs zero extension), BGZ/BLZ with a negative rs,
    //  - JAL targets with target[9:8] != 2'b11 (Control.RegDst selects rt = target[9:8]),
    //  - reading the rd register of a JPR before it is written again (Control.RegWrite=1 for JPR),
    //  - LWD/SWD/RWD/HLT/ENI/DSI (memory/halt timing and ports not specified).
    function automatic bit okimm(input logic [7:0] v);
        okimm = (v[5:0] != 6'd28);
    endfunction

    function automatic int nreadable();
        nreadable = 0;
        for (int i = 0; i < 4; i++) if (!g_poison[i]) nreadable++;
    endfunction

    function automatic int pick_readable();
        int r;
        do r = $urandom_range(0, 3); while (g_poison[r]);
        pick_readable = r;
    endfunction

    function automatic logic [7:0] rnd_imm();
        logic [7:0] v;
        do begin
            case ($urandom_range(0, 3))
                0: v = $urandom_range(0, 7);
                1: v = -$urandom_range(1, 8);
                default: v = $urandom;
            endcase
        end while (!okimm(v));
        rnd_imm = v;
    endfunction

    task automatic put(inout int pc, input logic [15:0] ins);
        mem[pc] = ins;
        trace[trace_n] = pc;
        trace_n++;
    endtask

    task automatic set_reg(input int r, input logic [15:0] v);
        g_reg[r] = v;
        g_poison[r] = 1'b0;
    endtask

    task automatic gen_program();
        int pc, cat, rs, rt, rd, f, k, tgt;
        logic [15:0] a, b, v;
        logic [7:0] im;
        bit taken;
        for (int i = 0; i < 65536; i++) mem[i] = 16'h0000;
        for (int i = 0; i < 256; i++) begin
            k = $urandom_range(0, 9);
            waits[i] = (k < 4) ? 0 : (k < 7) ? 1 : (k < 9) ? 2 : 3;
        end
        for (int i = 0; i < 4; i++) begin g_reg[i] = 16'h0; g_poison[i] = 1'b0; end
        pc = 0; trace_n = 0;
        while (pc < LIMIT - 8) begin
            cat = $urandom_range(0, 99);
            if (nreadable() == 0) cat = 50;                         // force an LHI
            rs = pick_readable_or0(); rt = pick_readable_or0(); rd = $urandom_range(0, 3);
            a = g_reg[rs]; b = g_reg[rt];
            if (cat < 30) begin                                     // R-type ALU
                f = $urandom_range(0, 7);
                case (f)
                    0: v = a + b;  1: v = a - b;  2: v = a & b;  3: v = a | b;
                    4: v = ~a;     5: v = ~a + 16'd1;  6: v = a << 1;  default: v = $signed(a) >>> 1;
                endcase
                put(pc, {4'd15, rs[1:0], rt[1:0], rd[1:0], f[5:0]});
                set_reg(rd, v); pc = pc + 1;
            end else if (cat < 42) begin                            // ADI
                im = rnd_imm();
                put(pc, {4'd4, rs[1:0], rt[1:0], im});
                set_reg(rt, a + {{8{im[7]}}, im}); pc = pc + 1;
            end else if (cat < 48) begin                            // ORI (imm[7]=0)
                do im = $urandom_range(0, 127); while (!okimm(im));
                put(pc, {4'd5, rs[1:0], rt[1:0], im});
                set_reg(rt, a | {8'h00, im}); pc = pc + 1;
            end else if (cat < 56) begin                            // LHI
                im = rnd_imm();
                put(pc, {4'd6, rs[1:0], rt[1:0], im});
                set_reg(rt, {im, 8'h00}); pc = pc + 1;
            end else if (cat < 64) begin                            // WWD
                put(pc, {4'd15, rs[1:0], rt[1:0], rd[1:0], 6'd28}); pc = pc + 1;
            end else if (cat < 76) begin                            // BNE / BEQ
                if ($urandom_range(0, 3) == 0) begin rt = rs; b = a; end
                k = $urandom_range(0, 1);                           // 0: BNE, 1: BEQ
                taken = (k == 0) ? (a != b) : (a == b);
                if (taken) im = $urandom_range(1, 24); else im = $urandom;
                put(pc, {4'(k), rs[1:0], rt[1:0], im});
                pc = taken ? pc + im : pc + 1;
            end else if (cat < 82) begin                            // BGZ / BLZ with rs >= 0
                rs = -1;
                for (int i = 0; i < 4; i++) if (!g_poison[i] && !g_reg[i][15] && (rs < 0 || $urandom_range(0, 1))) rs = i;
                if (rs < 0) begin
                    put(pc, {4'd6, 2'd0, 2'd0, 8'h01}); set_reg(0, 16'h0100); pc = pc + 1;   // LHI r0, 1
                end else begin
                    a = g_reg[rs];
                    k = $urandom_range(2, 3);                       // 2: BGZ, 3: BLZ (never taken here)
                    taken = (k == 2) && (a != 16'h0);
                    if (taken) im = $urandom_range(1, 24); else im = $urandom;
                    put(pc, {4'(k), rs[1:0], rt[1:0], im});
                    pc = taken ? pc + im : pc + 1;
                end
            end else if (cat < 87) begin                            // JMP
                tgt = pc + $urandom_range(1, 24);
                put(pc, {4'd9, tgt[11:0]});
                pc = tgt;
            end else if (cat < 91) begin                            // JAL (target[9:8] = 2'b11)
                if (pc[9:8] == 2'b11 && pc[7:0] < 8'hE0) begin
                    do tgt = pc + $urandom_range(1, 24); while (tgt[5:0] == 6'd28);
                    put(pc, {4'd10, tgt[11:0]});
                    set_reg(3, pc + 1);
                    pc = tgt;
                end else begin
                    tgt = pc + $urandom_range(1, 12);
                    put(pc, {4'd9, tgt[11:0]});
                    pc = tgt;
                end
            end else begin                                          // JPR / JRL
                rs = -1;
                for (int i = 0; i < 4; i++)
                    if (!g_poison[i] && g_reg[i] > pc && g_reg[i] < LIMIT - 8 && g_reg[i] - pc < 48) rs = i;
                if (rs < 0) begin
                    // set a register to a forward address: LHI rX, hi ; ADI rX, rX, lo  (v = hi*256 + sext(lo))
                    rs = $urandom_range(0, 3);
                    do v = pc + 3 + $urandom_range(0, 30); while (v[5:0] == 6'd28);
                    if (v >= LIMIT - 8) rs = -1;
                    else begin
                        a = (v + 16'd128) >> 8;                     // hi
                        b = v - (a << 8);                           // lo in [-128, 127]
                        put(pc, {4'd6, 2'd0, rs[1:0], a[7:0]});    set_reg(rs, {a[7:0], 8'h00}); pc = pc + 1;
                        put(pc, {4'd4, rs[1:0], rs[1:0], b[7:0]}); set_reg(rs, v);               pc = pc + 1;
                    end
                end
                if (rs < 0) begin                                   // no room: plain JMP + 1
                    tgt = pc + 1;
                    put(pc, {4'd9, tgt[11:0]});
                    pc = tgt;
                end else begin
                    tgt = g_reg[rs];
                    rt = $urandom_range(0, 3);
                    if ($urandom_range(0, 1)) begin                 // JPR: rd field becomes unreadable
                        put(pc, {4'd15, rs[1:0], rt[1:0], rd[1:0], 6'd25});
                        g_poison[rd] = 1'b1;
                    end else begin                                  // JRL: rd = PC + 1
                        put(pc, {4'd15, rs[1:0], rt[1:0], rd[1:0], 6'd26});
                        set_reg(rd, pc + 1);
                    end
                    pc = tgt;
                end
            end
        end
        mem[pc] = {4'd9, pc[11:0]};                                 // final self loop (JMP .)
        trace[trace_n] = pc;
        final_pc = pc;
    endtask

    function automatic int pick_readable_or0();
        pick_readable_or0 = (nreadable() == 0) ? 0 : pick_readable();
    endfunction

    // consistency of the generator with the reference model: PC of every executed instruction
    always @(posedge clk) begin
        if (reset_n === 1'b1 && good1.state == 3'd1) begin
            if (good1.PC !== ((good1.nI < trace_n) ? trace[good1.nI] : final_pc)) begin
                $display("INTERNAL: generator/reference divergence at instruction %0d", good1.nI);
                aux_fail("internal testbench error");
            end
        end
    end

    RefModule good1 (
        .readM(readM_ref),
        .address(address_ref),
        .data(data_ref),
        .inputReady(inputReady_ref),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_ref),
        .output_port(output_port_ref) );

    TopModule top_module1 (
        .readM(readM_dut),
        .address(address_dut),
        .data(data_dut),
        .inputReady(inputReady_dut),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_dut),
        .output_port(output_port_dut) );

    task automatic do_check();
        bit bad;
        if (check_en) begin
            bad = 1'b0;
            samples++;
            if ((1'b1) && !((readM_ref ^ readM_dut ^ readM_ref) === readM_ref)) begin
                if (errors_readM == 0) errortime_readM = $time;
                errors_readM++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output readM: expected %h, got %h", $time, readM_ref, readM_dut);
            end

            if ((reset_n === 1'b1) && !((address_ref ^ address_dut ^ address_ref) === address_ref)) begin
                if (errors_address == 0) errortime_address = $time;
                errors_address++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output address: expected %h, got %h", $time, address_ref, address_dut);
            end

            if ((1'b1) && !((num_inst_ref ^ num_inst_dut ^ num_inst_ref) === num_inst_ref)) begin
                if (errors_num_inst == 0) errortime_num_inst = $time;
                errors_num_inst++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output num_inst: expected %h, got %h", $time, num_inst_ref, num_inst_dut);
            end

            if ((1'b1) && !port_ok(output_port_ref, output_port_dut)) begin
                if (errors_output_port == 0) errortime_output_port = $time;
                errors_output_port++;
                bad = 1'b1;
                if (shown < 12) $display("Mismatch at time %0t: output output_port: expected %h, got %h", $time, output_port_ref, output_port_dut);
            end

            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
                shown++;
            end
        end
    endtask

    // protocol / transaction level failures detected by the stimulus process
    task automatic aux_fail(input string msg);
        if (aux_errors == 0) aux_errortime = $time;
        aux_errors++;
        errors++;
        samples++;
        if (shown < 12) $display("Mismatch at time %0t: %s", $time, msg);
        shown++;
    endtask

    initial begin
        #4;
        forever begin
            do_check();
            #5;
        end
    end

    // ---- stimulus ----
    initial begin
        reset_n = 0;
        check_en = 1'b1;
        for (int prog = 0; prog < 4; prog++) begin
            int nrst;
            gen_program();
            repeat (3) @(negedge clk);
            #(jit()) reset_n = 1;
            // one or two asynchronous resets in the middle of the run
            nrst = (prog == 3) ? 0 : $urandom_range(1, 2);
            for (int r = 0; r < nrst; r++) begin
                repeat ($urandom_range(50, 2500)) @(negedge clk);
                #(jit()) reset_n = 0;
                repeat ($urandom_range(1, 3)) @(negedge clk);
                #(jit()) reset_n = 1;
            end
            // run to the final self-loop (plus a few iterations of it)
            for (int c = 0; c < 40000 && num_inst_ref < trace_n + 12; c++) @(negedge clk);
            repeat (5) @(negedge clk);
            #(jit()) reset_n = 0;
            repeat (2) @(negedge clk);
        end
        $finish;
    end

    final begin
        if (errors_readM) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", errors_readM, errortime_readM);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (errors_address) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", errors_address, errortime_address);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (errors_num_inst) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", errors_num_inst, errortime_num_inst);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (errors_output_port) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", errors_output_port, errortime_output_port);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        if (aux_errors) $display("Hint: %0d protocol/transaction check failures. First at time %0d.", aux_errors, aux_errortime);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #8000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
