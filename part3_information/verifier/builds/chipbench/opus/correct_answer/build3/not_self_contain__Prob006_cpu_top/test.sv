`timescale 1 ps/1 ps

// Testbench for the 16-bit multi-cycle CPU.
//
// Each CPU (RefModule and TopModule) has its own memory model (tb_cpu_mem) holding the same program/data.
// A memory request is answered after 0..3 cycles (same pseudo-random sequence in both models): the model
// drives the data bus at falling edge + 1 ps, raises inputReady at falling edge + 2 ps and releases both just
// after the next rising edge. A request is readM=1 (read of mem[address]) or, for SWD, readM=0 with the CPU
// driving the data bus (write of the bus value to mem[address]).
//
// Phase A (cycle accurate, programs without LWD/SWD): a directed program covering every testable instruction,
// then random programs (forward branches/jumps only, BGZ/BLZ only on non-negative registers, calls/returns).
// readM, address, num_inst, output_port and the data bus are compared once per cycle, 1 ps before the falling
// edge (inputReady is low at that point, so designs may react to inputReady combinationally or at the edge).
// During reset only readM=0, num_inst=0, output_port=z and data=z are checked; after HLT only readM=0 and
// output_port=z / data=z (address and num_inst are 'x in the reference there).
//
// Phase B (transaction level, random programs with LWD/SWD): the cycle timing of memory instructions is not
// specified, so each CPU's sequence of memory transactions (reads: address+data, writes: address+data) and of
// WWD outputs (value + num_inst during the WWD execute cycle) is recorded and the sequences are compared.
//
// Not used (not specified / not testable through this interface): RWD, ENI, DSI, undefined opcodes/functions,
// BGZ/BLZ with a negative register (the provided ALU compares unsigned), I-type immediates and JAL targets whose
// bits [5:0] equal 28 (the provided Control derives RegWrite from instruction[5:0]).

module tb_cpu_mem (
    input             clk,
    input             reset_n,
    input             readM,
    input      [15:0] address,
    inout      [15:0] data,
    output reg        inputReady,
    input      [15:0] num_inst,
    input      [15:0] output_port
);
    reg [15:0] mem [0:65535];
    reg [15:0] dout;
    reg        drive;
    assign data = drive ? dout : 16'bz;

    reg [15:0]   lfsr;
    bit          trace_on;
    int          n_tr;
    logic [33:0] tr [0:4095];
    bit          op_was_z;

    task automatic log_ev(input logic [1:0] k, input logic [15:0] a, input logic [15:0] b);
        if (trace_on) begin
            if (n_tr < 4096) tr[n_tr] = {k, a, b};
            n_tr++;
        end
    endtask

    function automatic int next_delay();
        lfsr = {lfsr[14:0], lfsr[15] ^ lfsr[13] ^ lfsr[12] ^ lfsr[10]};
        case (lfsr[2:0])
            3'd0, 3'd1, 3'd2, 3'd3: next_delay = 0;
            3'd4, 3'd5: next_delay = 1;
            3'd6: next_delay = 2;
            default: next_delay = 3;
        endcase
    endfunction

    initial begin
        inputReady = 0; drive = 0; dout = 0; lfsr = 16'hACE1; n_tr = 0; trace_on = 0; op_was_z = 1;
    end

    initial begin : responder
        int cnt;
        bit pending, rq, wq;
        pending = 0; cnt = 0;
        forever begin
            @(negedge clk); #1;
            if (output_port !== 16'bz) begin
                if (op_was_z) log_ev(2'd2, output_port, num_inst);
                op_was_z = 0;
            end else op_was_z = 1;
            rq = (reset_n === 1'b1) && (readM === 1'b1);
            wq = (reset_n === 1'b1) && (readM === 1'b0) && (data !== 16'bz);
            if (!(rq || wq)) pending = 0;
            else begin
                if (!pending) begin pending = 1; cnt = next_delay(); end
                if (cnt > 0) cnt--;
                else begin
                    if (rq) begin
                        dout = mem[address]; drive = 1;
                        log_ev(2'd0, address, mem[address]);
                    end else begin
                        mem[address] = data;
                        log_ev(2'd1, address, data);
                    end
                    #1 inputReady = 1;
                    @(posedge clk); #1 inputReady = 0;
                    #1 drive = 0;
                    pending = 0;
                end
            end
        end
    end
endmodule

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic reset_n;
    wire        readM_ref, readM_dut, inputReady_ref, inputReady_dut;
    wire [15:0] address_ref, address_dut, data_ref, data_dut;
    wire [15:0] num_inst_ref, num_inst_dut, output_port_ref, output_port_dut;

    RefModule good1 (.readM(readM_ref), .address(address_ref), .data(data_ref), .inputReady(inputReady_ref),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_ref), .output_port(output_port_ref));
    TopModule top_module1 (.readM(readM_dut), .address(address_dut), .data(data_dut), .inputReady(inputReady_dut),
        .reset_n(reset_n), .clk(clk), .num_inst(num_inst_dut), .output_port(output_port_dut));

    tb_cpu_mem m_ref (.clk(clk), .reset_n(reset_n), .readM(readM_ref), .address(address_ref), .data(data_ref),
        .inputReady(inputReady_ref), .num_inst(num_inst_ref), .output_port(output_port_ref));
    tb_cpu_mem m_dut (.clk(clk), .reset_n(reset_n), .readM(readM_dut), .address(address_dut), .data(data_dut),
        .inputReady(inputReady_dut), .num_inst(num_inst_dut), .output_port(output_port_dut));

    int errors = 0, samples = 0;
    int errc[6]; int errt[6];
    bit chk_en = 0;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (readM_ref       !== 'x && readM_ref       !== readM_dut)       note(0, bad);
            if (address_ref     !== 'x && address_ref     !== address_dut)     note(1, bad);
            if (num_inst_ref    !== 'x && num_inst_ref    !== num_inst_dut)    note(2, bad);
            if (output_port_ref !== 'x && output_port_ref !== output_port_dut) note(3, bad);
            if (data_ref        !== 'x && data_ref        !== data_dut)        note(4, bad);
            if (bad) errors++;
        end
    endtask

    // once per cycle, 1 ps before the falling edge
    initial begin #9; forever begin check(); #10; end end

    // ------------------------------------------------------------------ program construction
    int pc;
    function automatic [15:0] enc_r(input [5:0] f, input [1:0] s, input [1:0] t, input [1:0] d);
        enc_r = {4'hF, s, t, d, f};
    endfunction
    function automatic [15:0] enc_i(input [3:0] o, input [1:0] s, input [1:0] t, input [7:0] imm);
        enc_i = {o, s, t, imm};
    endfunction
    function automatic [15:0] enc_j(input [3:0] o, input [11:0] tg);
        enc_j = {o, tg};
    endfunction
    function automatic [7:0] okimm(input [7:0] v);     // avoid instruction[5:0] == 28
        okimm = (v[5:0] == 6'd28) ? (v ^ 8'h01) : v;
    endfunction
    task automatic put(input int a, input [15:0] w);
        m_ref.mem[a] = w; m_dut.mem[a] = w;
    endtask
    task automatic emit(input [15:0] w);
        put(pc, w); pc++;
    endtask
    task automatic clear_mem();
        for (int a = 0; a < 65536; a++) put(a, 16'h0000);
        for (int a = 16'h0300; a < 16'h0500; a++) put(a, $urandom);    // data region
    endtask
    function automatic [1:0] r2();
        r2 = $urandom_range(0, 3);
    endfunction
    task automatic filler();
        if ($urandom_range(0, 1)) emit(enc_r($urandom_range(0, 7), r2(), r2(), r2()));
        else emit(enc_i(4'd4, r2(), r2(), okimm($urandom)));
    endtask
    // load register r with value v (two instructions); v[5:0] must not be 28
    task automatic load_const(input [1:0] r, input [15:0] v);
        emit(enc_i(4'd6, 2'd0, r, v[7] ? v[15:8] + 8'd1 : v[15:8]));   // LHI
        emit(enc_i(4'd4, r, r, v[7:0]));                                // ADI (sign-extended low byte)
    endtask

    task automatic directed_program();
        int jal_at, jrl_sub_ld, jpr_ld, sub1, sub2, tgt, bk, bk2;
        pc = 0;
        for (int i = 0; i < 4; i++) emit(enc_r(28, i[1:0], 0, 0));   // registers are 0 after reset
        emit(enc_i(6, 0, 0, 8'h12));           // LHI r0 = 0x1200
        emit(enc_i(5, 0, 0, 8'h34));           // ORI r0 |= 0x0034
        emit(enc_r(28, 0, 0, 0));              // WWD r0
        emit(enc_i(4, 0, 1, 8'hFB));           // ADI r1 = r0 - 5
        emit(enc_r(28, 1, 0, 0));
        emit(enc_i(5, 1, 2, 8'h81));           // ORI r2 = r1 | 0xFF81 (sign-extended)
        emit(enc_r(28, 2, 0, 0));
        emit(enc_i(6, 0, 3, 8'h80));           // LHI r3 = 0x8000
        emit(enc_r(28, 3, 0, 0));
        for (int f = 0; f < 8; f++) begin      // every R-type ALU function, rd = r3
            emit(enc_r(f, 0, 1, 3)); emit(enc_r(28, 3, 0, 0));
            emit(enc_r(f, 2, 0, 3)); emit(enc_r(28, 3, 0, 0));
            emit(enc_r(f, 1, 2, 3)); emit(enc_r(28, 3, 0, 0));
        end
        emit(enc_r(7, 3, 0, 3)); emit(enc_r(28, 3, 0, 0));       // SHR of a negative value
        // conditional branches (offset relative to the branch's own PC)
        emit(enc_i(0, 0, 1, 8'd2)); emit(enc_i(4, 3, 3, 8'd1)); emit(enc_r(28, 3, 0, 0));  // BNE taken
        emit(enc_i(1, 0, 1, 8'd2)); emit(enc_i(4, 3, 3, 8'd1)); emit(enc_r(28, 3, 0, 0));  // BEQ not taken
        emit(enc_i(4, 0, 1, 8'd0));                                                          // r1 = r0
        emit(enc_i(1, 0, 1, 8'd3)); emit(enc_i(4, 3, 3, 8'd1)); emit(enc_i(4, 3, 3, 8'd1)); emit(enc_r(28, 3, 0, 0)); // BEQ taken
        emit(enc_i(0, 0, 1, 8'd2)); emit(enc_i(4, 3, 3, 8'd2)); emit(enc_r(28, 3, 0, 0));  // BNE not taken
        emit(enc_i(1, 0, 1, 8'd1)); emit(enc_r(28, 3, 0, 0));                               // BEQ taken, offset 1
        emit(enc_i(6, 0, 2, 8'd0));                                                          // r2 = 0
        emit(enc_i(2, 2, 0, 8'd2)); emit(enc_i(4, 3, 3, 8'd3));                             // BGZ 0: not taken
        emit(enc_i(3, 2, 0, 8'd2)); emit(enc_i(4, 3, 3, 8'd4));                             // BLZ 0: not taken
        emit(enc_r(28, 3, 0, 0));
        emit(enc_i(4, 2, 2, 8'd5));                                                          // r2 = 5
        emit(enc_i(2, 2, 0, 8'd2)); emit(enc_i(4, 3, 3, 8'd5));                             // BGZ 5: taken
        emit(enc_i(3, 2, 0, 8'd2)); emit(enc_i(4, 3, 3, 8'd6));                             // BLZ 5: not taken
        emit(enc_r(28, 3, 0, 0));
        // backward loops
        emit(enc_i(6, 0, 1, 8'd0));                                                          // r1 = 0
        bk = pc;
        emit(enc_i(4, 2, 2, 8'hFF)); emit(enc_r(28, 2, 0, 0));                              // r2--, WWD
        emit(enc_i(0, 2, 1, 8'(bk - pc)));                                                   // BNE r2,r1 -> loop
        emit(enc_i(4, 2, 2, 8'd3));                                                          // r2 = 3
        bk = pc;
        emit(enc_r(28, 2, 0, 0)); emit(enc_i(4, 2, 2, 8'hFF));
        emit(enc_i(2, 2, 0, 8'(bk - pc)));                                                   // BGZ r2 -> loop
        // JMP forward
        emit(enc_j(9, 12'(pc + 3))); filler(); filler(); emit(enc_r(28, 3, 0, 0));
        // JAL to SUB1 and return through JPR r3
        jal_at = pc; emit(16'h0000);
        emit(enc_r(28, 3, 0, 0));
        // JRL (rd = r2) to SUB2 through r0, return through JPR r2
        jrl_sub_ld = pc; emit(16'h0000); emit(16'h0000);
        emit(enc_r(26, 0, 0, 2));
        emit(enc_r(28, 2, 0, 0)); emit(enc_r(28, 1, 0, 0));
        // JPR forward
        tgt = pc + 5;
        load_const(2'd0, 16'(tgt));
        emit(enc_r(25, 0, 0, 0)); filler(); filler();
        emit(enc_r(28, 0, 0, 0));
        // go to the 0x1000 region: JMP there keeps PC[15:12] = 1
        load_const(2'd1, 16'h1000);
        emit(enc_r(25, 1, 0, 0));
        bk = pc;                                // return point from 0x1000 region
        emit(enc_r(28, 1, 0, 0));
        // JMP located at 0x2FFF: the target uses PC[15:12] of the JMP itself -> 0x2050
        load_const(2'd2, 16'h2FFF);
        emit(enc_r(25, 2, 0, 0));
        bk2 = pc;                               // return point from 0x2050
        emit(enc_r(28, 2, 0, 0));
        emit(enc_r(29, 0, 0, 0));               // HLT
        filler(); filler();
        // subroutines
        sub1 = pc;
        emit(enc_r(28, 3, 0, 0)); emit(enc_i(4, 1, 1, 8'd7)); emit(enc_r(25, 3, 0, 0));
        sub2 = pc;
        emit(enc_r(28, 2, 0, 0)); emit(enc_r(6, 1, 0, 1)); emit(enc_r(25, 2, 0, 0));
        put(jal_at, enc_j(10, 12'(sub1)));
        pc = jrl_sub_ld; load_const(2'd0, 16'(sub2));
        // 0x1000 region
        pc = 16'h1000;
        emit(enc_j(9, 12'h010));                // -> 0x1010
        filler(); filler();
        pc = 16'h1010;
        emit(enc_r(28, 1, 0, 0));
        emit(enc_i(1, 0, 0, 8'hF0));            // BEQ r0,r0 taken backwards: 0x1011 - 16 = 0x1001
        pc = 16'h1001;
        emit(enc_i(6, 0, 1, 8'(bk >> 8)));
        emit(enc_i(5, 1, 1, 8'(bk)));           // bk < 128, so ORI with a positive immediate
        emit(enc_r(25, 1, 0, 0));               // back to the low region
        pc = 16'h2FFF;
        emit(enc_j(9, 12'h050));                // -> 0x2050 (not 0x3050)
        pc = 16'h2050;
        emit(enc_r(28, 2, 0, 0));
        emit(enc_i(6, 0, 2, 8'(bk2 >> 8)));
        emit(enc_i(5, 2, 2, 8'(bk2)));          // bk2 < 128
        emit(enc_r(25, 2, 0, 0));
        pc = 16'h3050;                          // wrong target: visible output
        emit(enc_r(28, 3, 0, 0)); emit(enc_r(29, 0, 0, 0));
    endtask

    task automatic random_program(input int n, input bit with_mem);
        int k, off, t, r, a;
        pc = 0;
        for (int i = 0; i < 4; i++) begin
            emit(enc_i(6, 0, i[1:0], $urandom)); emit(enc_i(4, i[1:0], i[1:0], okimm($urandom)));
        end
        repeat (n) begin
            k = $urandom_range(0, 99);
            if (k < 25) emit(enc_r($urandom_range(0, 7), r2(), r2(), r2()));
            else if (k < 37) emit(enc_i(4 + $urandom_range(0, 2), r2(), r2(), okimm($urandom)));
            else if (k < 49) emit(enc_r(28, r2(), r2(), r2()));
            else if (k < 58) begin                                   // BNE / BEQ forward
                off = $urandom_range(1, 4);
                if ($urandom_range(0, 2) == 0) begin r = r2(); emit(enc_i($urandom_range(0, 1), r, r, 8'(off))); end
                else emit(enc_i($urandom_range(0, 1), r2(), r2(), 8'(off)));
                repeat (off - 1) filler();
            end
            else if (k < 65) begin                                   // BGZ / BLZ on a non-negative register
                r = r2();
                emit(enc_i(6, 0, r, 8'd0));
                emit(enc_i(4, r, r, okimm($urandom_range(0, 1) ? 8'd0 : 8'($urandom_range(1, 127)))));
                off = $urandom_range(1, 4);
                emit(enc_i(2 + $urandom_range(0, 1), r, r2(), 8'(off)));
                repeat (off - 1) filler();
            end
            else if (k < 70) begin                                   // JMP forward
                off = $urandom_range(1, 4);
                emit(enc_j(9, 12'(pc + off))); repeat (off - 1) filler();
            end
            else if (k < 75) begin                                   // JAL forward (target[5:0] != 28)
                off = $urandom_range(1, 4);
                if (((pc + off) & 63) == 28) off++;
                emit(enc_j(10, 12'(pc + off))); repeat (off - 1) filler();
            end
            else if (k < 83) begin                                   // JPR / JRL forward through a register
                r = r2();
                off = $urandom_range(1, 4);
                t = pc + 3 + off - 1;
                if ((t & 63) == 28) begin t++; off++; end
                load_const(r[1:0], 16'(t));
                if ($urandom_range(0, 1)) emit(enc_r(25, r[1:0], r2(), r2()));
                else emit(enc_r(26, r[1:0], r2(), r2()));
                repeat (off - 1) filler();
            end
            else if (with_mem) begin                                 // LWD / SWD around 0x0400
                r = r2();
                emit(enc_i(6, 0, r[1:0], 8'h04));
                a = okimm($urandom);
                if ($urandom_range(0, 1)) begin
                    emit(enc_i(8, r[1:0], r2(), 8'(a)));               // SWD
                    if ($urandom_range(0, 1)) begin                   // read it back
                        r = r2(); emit(enc_i(6, 0, r[1:0], 8'h04));
                        t = r2(); emit(enc_i(7, r[1:0], t[1:0], 8'(a))); emit(enc_r(28, t[1:0], 0, 0));
                    end
                end else begin
                    t = r2(); emit(enc_i(7, r[1:0], t[1:0], 8'(a)));   // LWD
                    if ($urandom_range(0, 1)) emit(enc_r(28, t[1:0], 0, 0));
                end
            end
            else emit(enc_r(28, r2(), r2(), r2()));
        end
        for (int i = 0; i < 4; i++) emit(enc_r(28, i[1:0], 0, 0));
        emit(enc_r(29, 0, 0, 0));    // HLT
    endtask

    // ------------------------------------------------------------------ run control
    task automatic enter_reset();
        @(posedge clk); #1 reset_n = 0;   // sampled (mid-cycle) before the next rising edge: must act at once
        repeat (3) @(negedge clk);
    endtask
    task automatic leave_reset();
        #3 reset_n = 1;       // between edges and sampling points
    endtask
    // run until the reference has halted, then some more cycles
    task automatic run_program(input int extra, input int maxcyc);
        int c;
        c = 0;
        while (num_inst_ref !== 16'hxxxx && c < maxcyc) begin @(negedge clk); c++; end
        repeat (extra + c / 3) @(negedge clk);
    endtask

    int tr_err = 0, tr_samples = 0;
    task automatic compare_traces();
        int n;
        n = (m_ref.n_tr > m_dut.n_tr) ? m_ref.n_tr : m_dut.n_tr;
        if (n > 4096) n = 4096;
        for (int i = 0; i < n; i++) begin
            samples++; tr_samples++;
            if (i >= m_ref.n_tr || i >= m_dut.n_tr || m_ref.tr[i] !== m_dut.tr[i]) begin
                errors++;
                if (tr_err == 0) begin
                    errt[5] = $time;
                    $display("Hint: first transaction mismatch at index %0d: ref %h, dut %h (kind 0=read 1=write 2=WWD)",
                             i, (i < m_ref.n_tr) ? m_ref.tr[i] : 34'h0, (i < m_dut.n_tr) ? m_dut.tr[i] : 34'h0);
                end
                tr_err++; errc[5]++;
            end
        end
    endtask

    initial begin : stimulus
        reset_n = 0;
        clear_mem();
        directed_program();
        #2 chk_en = 1;
        repeat (3) @(negedge clk);
        leave_reset();
        run_program(10, 3000);

        // Phase A: random programs without memory instructions (cycle accurate)
        for (int p = 0; p < 8; p++) begin
            enter_reset();
            clear_mem();
            random_program(200, 0);
            leave_reset();
            run_program(10, 4000);
        end
        // reset in the middle of a program
        enter_reset(); clear_mem(); random_program(150, 0); leave_reset();
        repeat (200) @(negedge clk);
        enter_reset(); leave_reset();
        run_program(10, 4000);

        // Phase B: programs with LWD / SWD (transaction level)
        for (int p = 0; p < 5; p++) begin
            enter_reset();
            chk_en = 0;
            clear_mem();
            random_program(200, 1);
            m_ref.n_tr = 0; m_dut.n_tr = 0; m_ref.trace_on = 1; m_dut.trace_on = 1;
            leave_reset();
            run_program(60, 6000);
            m_ref.trace_on = 0; m_dut.trace_on = 0;
            compare_traces();
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "readM", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "readM");
        if (errc[1]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "address", errc[1], errt[1]);
        else $display("Hint: Output '%s' has no mismatches.", "address");
        if (errc[2]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "num_inst", errc[2], errt[2]);
        else $display("Hint: Output '%s' has no mismatches.", "num_inst");
        if (errc[3]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "output_port", errc[3], errt[3]);
        else $display("Hint: Output '%s' has no mismatches.", "output_port");
        if (errc[4]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", errc[4], errt[4]);
        else $display("Hint: Output '%s' has no mismatches.", "data");
        if (errc[5]) $display("Hint: Memory/WWD transaction trace has %0d mismatches (first at time %0d).", errc[5], errt[5]);
        else $display("Hint: Memory/WWD transaction trace (%0d transactions) has no mismatches.", tr_samples);
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #5000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
