`timescale 1ns/1ps
`default_nettype wire
// Testbench for the multi-cycle 16-bit CPU (TopModule).
//
// Structure
//   tb_pair  : one "system" = reference CPU + DUT + memory model + comparator.
//              The memory model (instruction/data memory, inputReady wait states, tri-state data bus) is driven ONLY
//              from the reference CPU's outputs (readM / address / data); the very same bus value and inputReady are
//              fed to the DUT through a second bus net.  A broken DUT can therefore never hang the simulation and
//              its bus writes / outputs are simply compared with the reference's.
//   tb       : instantiates two systems.  They differ only in the reference's LWD timing (V=0: LWD has a write-back
//              cycle after the memory cycle, V=1: the register is written in the memory cycle itself).  The prompt
//              does not define which one is meant (both are accepted by the official environment), so the DUT must
//              match ONE of them exactly in every cycle (errors = min over the two systems).
// Not exercised on purpose (behaviour not defined by the prompt / graded designs disagree):
//   RWD, undefined opcodes 11..14, undefined R-functions, BGZ/BLZ with a negative rs (provided ALU compares the
//   unsigned value), register-writing I-type instructions whose imm[5:0]==28 (provided Control aliases it to WWD).
module tb_pair #(parameter V = 0) (
    input        clk,
    input        reset_n,
    input [2:0]  fmode,      // wait-state mode for instruction fetches
    input [2:0]  dmode,      // wait-state mode for data accesses
    input        idle_hi,    // inputReady level while no memory request is active
    input        chk_en
);
    wire        ref_readM, dut_readM;
    wire [15:0] ref_addr, dut_addr, ref_num, dut_num, ref_op, dut_op;
    wire [15:0] bus_ref, bus_dut;
    wire        dbg_fetch, dbg_halt, dbg_exec;
    wire [15:0] dbg_ir, dbg_rs;

    reg         ready;
    reg [15:0]  mem [0:65535];
    reg [31:0]  mem_gen;
    reg [15:0]  rdata;

    // ------------------------------------------------------------------ CPUs
    Ref_cpu #(.LWD_WB(V == 0 ? 1 : 0)) u_ref (
        .readM(ref_readM), .address(ref_addr), .data(bus_ref), .inputReady(ready),
        .reset_n(reset_n), .clk(clk), .num_inst(ref_num), .output_port(ref_op),
        .dbg_fetch(dbg_fetch), .dbg_halt(dbg_halt), .dbg_exec(dbg_exec), .dbg_ir(dbg_ir), .dbg_rs(dbg_rs));

    TopModule u_dut (
        .readM(dut_readM), .address(dut_addr), .data(bus_dut), .inputReady(ready),
        .reset_n(reset_n), .clk(clk), .num_inst(dut_num), .output_port(dut_op));

    // ------------------------------------------------------------------ memory model
    // read data bus: real data when inputReady, otherwise the bit-inverted word (a design that samples the bus
    // without waiting for inputReady gets wrong data).  Driven only while the REFERENCE has readM=1.
    always @(ref_addr or ready or mem_gen) rdata = ready ? mem[ref_addr] : ~mem[ref_addr];
    assign bus_ref = (ref_readM === 1'b1) ? rdata : 16'bz;
    assign bus_dut = (ref_readM === 1'b1) ? rdata : 16'bz;

    // a write is recognised by the CPU driving the data bus while readM=0
    wire ref_wr = (ref_readM === 1'b0) && (bus_ref !== 16'hzzzz);
    wire req    = (ref_readM === 1'b1) || ref_wr;

    function integer lat(input [2:0] m);
        reg [31:0] r;
        begin
            r = $urandom;
            case (m)
                3'd0: lat = 0;
                3'd1: lat = 1;
                3'd2: lat = 2;
                3'd3: lat = 3;
                3'd4: lat = 6;
                3'd5: lat = r % 4;
                3'd6: lat = r % 10;
                default: lat = ((r % 4) == 0) ? ((r / 4) % 12) : 0;
            endcase
        end
    endfunction

    reg     active;
    integer wcnt;
    initial begin ready = 1'b0; active = 1'b0; wcnt = 0; mem_gen = 0; end
    always @(posedge clk) begin
        #2.5;
        if (req) begin
            if (!active || ready) begin           // a new transaction starts in this cycle
                active = 1'b1;
                wcnt   = lat(dbg_fetch ? fmode : dmode);
            end
            if (wcnt == 0) ready = 1'b1;
            else begin ready = 1'b0; wcnt = wcnt - 1; end
        end else begin
            active = 1'b0;
            ready  = idle_hi;
        end
        #5.5;                                      // posedge+8: commit the write completing at the coming edge
        if (ref_wr && ready && ref_addr >= 16'h2000) begin
            mem[ref_addr] = bus_ref;
            mem_gen = mem_gen + 1;
        end
    end

    // ------------------------------------------------------------------ comparison
    integer errors = 0, samples = 0, twarn = 0;
    task automatic compare;
        if (chk_en) begin
            samples = samples + 1;
            if (ref_readM !== dut_readM || ref_addr !== dut_addr || bus_ref !== bus_dut ||
                ref_num !== dut_num || ref_op !== dut_op) begin
                errors = errors + 1;
                if (errors <= 4 && V == 0 || errors <= 2 && V == 1)
                    $display("MISMATCH[V%0d] t=%0t rst=%b | readM %b/%b addr %h/%h bus %h/%h num %h/%h outp %h/%h",
                             V, $time, reset_n, ref_readM, dut_readM, ref_addr, dut_addr, bus_ref, bus_dut,
                             ref_num, dut_num, ref_op, dut_op);
            end
        end
    endtask
    always @(posedge clk) begin #1 compare; #2 compare; end
    always @(negedge clk) begin #1 compare; #3 compare; end

    // ------------------------------------------------------------------ stimulus sanity (warnings only)
    always @(posedge clk) begin
        #3;
        if (chk_en && dbg_exec === 1'b1) begin
            case (dbg_ir[15:12])
                4'd11, 4'd12, 4'd13, 4'd14: begin twarn = twarn + 1; $display("TBWARN undefined opcode %h", dbg_ir); end
                4'd15: if (!(dbg_ir[5:0] <= 6'd7 || dbg_ir[5:0] == 6'd25 || dbg_ir[5:0] == 6'd26 ||
                             dbg_ir[5:0] >= 6'd28)) begin twarn = twarn + 1; $display("TBWARN undefined func %h", dbg_ir); end
                4'd4, 4'd5, 4'd6, 4'd7, 4'd10: if (dbg_ir[5:0] == 6'd28) begin twarn = twarn + 1; $display("TBWARN imm28 %h", dbg_ir); end
                4'd2, 4'd3: if (dbg_rs[15]) begin twarn = twarn + 1; $display("TBWARN negative BGZ/BLZ %h", dbg_ir); end
                default: ;
            endcase
        end
    end
endmodule


module tb;
    // ---- clock: period 10 ns, posedge at 5, 15, 25, ...
    reg clk = 0;
    always #5 clk = ~clk;

    reg        reset_n;
    reg [2:0]  fmode, dmode;
    reg        idle_hi;
    reg        chk_en;

    tb_pair #(.V(0)) pa (.clk(clk), .reset_n(reset_n), .fmode(fmode), .dmode(dmode), .idle_hi(idle_hi), .chk_en(chk_en));
    tb_pair #(.V(1)) pb (.clk(clk), .reset_n(reset_n), .fmode(fmode), .dmode(dmode), .idle_hi(idle_hi), .chk_en(chk_en));

    // ------------------------------------------------------------------ timing helpers (stimulus phase = posedge+2)
    task tick; begin @(posedge clk); #2; end endtask

    // ------------------------------------------------------------------ assembler
    localparam [5:0] F_ADD = 0, F_SUB = 1, F_AND = 2, F_ORR = 3, F_NOT = 4, F_TCP = 5, F_SHL = 6, F_SHR = 7,
                     F_JPR = 25, F_JRL = 26, F_WWD = 28, F_HLT = 29, F_ENI = 30, F_DSI = 31;
    localparam [3:0] O_BNE = 0, O_BEQ = 1, O_BGZ = 2, O_BLZ = 3, O_ADI = 4, O_ORI = 5, O_LHI = 6, O_LWD = 7,
                     O_SWD = 8, O_JMP = 9, O_JAL = 10, O_R = 15;

    reg [15:0] code [0:8191];
    integer    wp;
    integer    lastbr;

    function [15:0] R_(input [5:0] f, input [1:0] s, input [1:0] t, input [1:0] d);
        R_ = {O_R, s, t, d, f};
    endfunction
    function [15:0] I_(input [3:0] op, input [1:0] s, input [1:0] t, input [7:0] imm);
        I_ = {op, s, t, imm};
    endfunction

    task emit(input [15:0] w); begin code[wp] = w; wp = wp + 1; end endtask
    task rop(input [5:0] f, input [1:0] d, input [1:0] s, input [1:0] t); emit(R_(f, s, t, d)); endtask
    task wwd(input [1:0] s); emit(R_(F_WWD, s, 2'd0, 2'd0)); endtask
    task adi(input [1:0] t, input [1:0] s, input [7:0] imm); emit(I_(O_ADI, s, t, imm)); endtask
    task ori(input [1:0] t, input [1:0] s, input [7:0] imm); emit(I_(O_ORI, s, t, imm)); endtask
    task lhi(input [1:0] t, input [7:0] imm); emit(I_(O_LHI, 2'd0, t, imm)); endtask
    task lwd(input [1:0] t, input [1:0] s, input [7:0] imm); emit(I_(O_LWD, s, t, imm)); endtask
    task swd(input [1:0] t, input [1:0] s, input [7:0] imm); emit(I_(O_SWD, s, t, imm)); endtask
    task jmp(input [11:0] a); emit({O_JMP, a}); endtask
    task jal(input [11:0] a); emit({O_JAL, a}); endtask
    task br(input [3:0] op, input [1:0] s, input [1:0] t); begin lastbr = wp; emit(I_(op, s, t, 8'd0)); end endtask
    task patch(input integer at, input integer target);
        reg [7:0] o;
        begin
            o = target - at;
            if (target - at > 127 || target - at < -128) $display("TBBUG branch offset out of range");
            code[at][7:0] = o;
        end
    endtask

    function li_ok(input [15:0] v);
        reg [7:0] h;
        begin h = v[15:8] + v[7]; li_ok = (h[5:0] != 6'd28); end
    endfunction
    // load a 16-bit constant: LHI + ADI (sign-extended low byte), avoiding imm[5:0]==28
    task li16(input [1:0] r, input [15:0] v);
        reg [7:0] h, l;
        begin
            h = v[15:8] + v[7]; l = v[7:0];
            if (h[5:0] == 6'd28) begin $display("TBBUG li16 hi"); h = 8'h55; l = 8'h00; end
            lhi(r, h);
            if (l != 8'd0) begin
                if (l[5:0] == 6'd28) begin adi(r, r, l + 8'd1); adi(r, r, 8'hFF); end
                else adi(r, r, l);
            end
        end
    endtask
    task clear_code; integer i; begin for (i = 0; i < 8192; i = i + 1) code[i] = 16'hF01D; wp = 0; end endtask
    task load_code;
        integer i;
        begin
            for (i = 0; i < 8192; i = i + 1) begin pa.mem[i] = code[i]; pb.mem[i] = code[i]; end
            pa.mem_gen = pa.mem_gen + 1; pb.mem_gen = pb.mem_gen + 1;
        end
    endtask
    task init_data;
        integer i;
        reg [15:0] h;
        begin
            for (i = 0; i < 65536; i = i + 1) begin
                h = i;
                h = (h * 16'h9E37 + 16'h79B9) ^ {h[7:0], h[15:8]} ^ 16'h5A3C;
                pa.mem[i] = h; pb.mem[i] = h;
            end
        end
    endtask

    // ------------------------------------------------------------------ reset / run helpers
    // assert reset (asynchronously, now = posedge+2), keep it low across `hold` clock edges, release either at
    // posedge+2 (late=0) or at negedge+2 (late=1, no clock edge between release and the first fetch cycle start).
    task start_run(input integer hold, input integer late);
        integer i;
        begin
            reset_n = 0;
            for (i = 0; i < hold; i = i + 1) tick;
            if (late) begin #5; reset_n = 1; #5; end
            else reset_n = 1;
        end
    endtask

    // reset pulse variants; called and returning at posedge+2
    task rst_pulse(input integer kind);
        reg [31:0] kk;
        begin
            kk = kind;
            case (kk % 7)
                0: begin reset_n = 0; tick; reset_n = 1; end                       // one edge
                1: begin reset_n = 0; #5; reset_n = 1; #5; end                      // async pulse, no edge inside
                2: begin reset_n = 0; tick; tick; tick; reset_n = 1; end            // several edges
                3: begin reset_n = 0; #0.8; reset_n = 1; tick; end                  // short glitch right after the edge
                4: begin #5; reset_n = 0; tick; reset_n = 1; end                    // assert at negedge+2, release after edge
                5: begin #5; reset_n = 0; #1.5; reset_n = 1; #3.5; end              // short glitch near the next edge
                default: begin reset_n = 0; tick; #5; reset_n = 1; #5; end          // one edge, release mid-cycle
            endcase
        end
    endtask

    task set_cfg(input integer k);
        reg [31:0] kk;
        begin
            kk = k;
            case (kk % 10)
                0: begin fmode = 0; dmode = 0; idle_hi = 1; end
                1: begin fmode = 0; dmode = 0; idle_hi = 0; end
                2: begin fmode = 1; dmode = 1; idle_hi = 0; end
                3: begin fmode = 2; dmode = 3; idle_hi = 0; end
                4: begin fmode = 3; dmode = 1; idle_hi = 1; end
                5: begin fmode = 5; dmode = 6; idle_hi = 0; end
                6: begin fmode = 7; dmode = 4; idle_hi = 0; end
                7: begin fmode = 6; dmode = 6; idle_hi = 1; end
                8: begin fmode = 4; dmode = 0; idle_hi = 0; end
                default: begin fmode = 1; dmode = 7; idle_hi = 1; end
            endcase
        end
    endtask

    // run until the reference has been halted for 6 cycles (or maxcyc cycles); optional reset in the middle
    // (after `cut` cycles, pulse kind `kind`, then `post` more cycles / until halt); optional dynamic config changes
    integer hlim = 6;
    task run_to_halt(input integer maxcyc, input integer cut, input integer kind, input integer post, input integer dyn);
        integer cyc, hcnt, did;
        begin
            cyc = 0; hcnt = 0; did = 0;
            while (hcnt < hlim && cyc < maxcyc) begin
                tick; cyc = cyc + 1;
                if (pa.dbg_halt === 1'b1) hcnt = hcnt + 1;
                if (dyn != 0 && (cyc % dyn) == 0) begin fmode = $urandom; dmode = $urandom; idle_hi = $urandom; end
                if (cut != 0 && cyc == cut && !did) begin
                    did = 1; rst_pulse(kind); hcnt = 0;
                    if (post != 0) maxcyc = cyc + post;
                end
            end
        end
    endtask

    task run_cfgs(input integer first, input integer last, input integer maxcyc);
        integer k;
        begin
            for (k = first; k <= last; k = k + 1) begin
                set_cfg(k);
                reset_n = 0;
                start_run(1 + (k % 3), k % 2);
                run_to_halt(maxcyc, 0, 0, 0, 0);
            end
        end
    endtask

    // ------------------------------------------------------------------ directed programs
    // all R-type ALU functions, all register combinations, special values
    task prog_alu;
        integer f, k, s;
        reg [15:0] v0, v1, v2, v3;
        begin
            clear_code;
            for (f = 0; f < 8; f = f + 1) begin
                case (f % 4)
                    0: begin v0 = 16'h1234; v1 = 16'hF00F; v2 = 16'h8000; v3 = 16'h7FFF; end
                    1: begin v0 = 16'hFFFF; v1 = 16'h0001; v2 = 16'h0000; v3 = 16'hAAAA; end
                    2: begin v0 = 16'h00FF; v1 = 16'h8001; v2 = 16'h5555; v3 = 16'hFFFE; end
                    default: begin v0 = 16'h0000; v1 = 16'h0000; v2 = 16'h7FFF; v3 = 16'hC3A5; end
                endcase
                li16(0, v0); li16(1, v1); li16(2, v2); li16(3, v3);
                for (k = 0; k < 16; k = k + 1) begin
                    rop(f, (k + f) % 4, k % 4, (k / 4) % 4);
                    wwd((k + f) % 4);
                end
                // dump all registers
                wwd(0); wwd(1); wwd(2); wwd(3);
                // a few more dependent operations
                rop(f, 0, 1, 2); rop(f, 1, 0, 3); rop(f, 2, 2, 2); rop(f, 3, 3, 0);
                wwd(0); wwd(1); wwd(2); wwd(3);
            end
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    // immediates: sign extension, wrap, LHI/ORI/ADI with rs==rt etc.
    task prog_imm;
        integer k;
        reg [7:0] imms [0:7];
        begin
            clear_code;
            imms[0] = 8'h00; imms[1] = 8'h01; imms[2] = 8'h7F; imms[3] = 8'h80;
            imms[4] = 8'hFF; imms[5] = 8'hA5; imms[6] = 8'h40; imms[7] = 8'h2B;
            for (k = 0; k < 8; k = k + 1) begin
                lhi(k % 4, imms[k]); wwd(k % 4);
                adi((k + 1) % 4, k % 4, imms[(k + 3) % 8]); wwd((k + 1) % 4);
                ori((k + 2) % 4, (k + 1) % 4, imms[(k + 5) % 8]); wwd((k + 2) % 4);
                adi(k % 4, k % 4, imms[k]); wwd(k % 4);
                ori(k % 4, k % 4, imms[(k + 1) % 8]); wwd(k % 4);
                lhi((k + 3) % 4, imms[(k + 2) % 8]); wwd((k + 3) % 4);
            end
            // overflow / wrap
            lhi(0, 8'h7F); ori(0, 0, 8'h7F); adi(0, 0, 8'h7F); adi(0, 0, 8'h7F); wwd(0);
            lhi(1, 8'h80); adi(1, 1, 8'h80); wwd(1);
            adi(2, 2, 8'hFF); wwd(2);
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    // branch test: branch, marker WWD (fall-through), label, marker WWD
    task bt(input [3:0] op, input [1:0] s, input [1:0] t, input [15:0] a, input [15:0] b);
        begin
            li16(0, a); li16(1, b);
            br(op, s, t);
            wwd(2);
            patch(lastbr, wp);
            wwd(3);
            wwd(0); wwd(1);
        end
    endtask

    task prog_br;
        integer i, loopa;
        reg [15:0] vv [0:5];
        begin
            clear_code;
            adi(2, 2, 8'hAA); adi(3, 3, 8'hBB);
            vv[0] = 16'h0000; vv[1] = 16'h0001; vv[2] = 16'h0005; vv[3] = 16'hFFFF; vv[4] = 16'h8000; vv[5] = 16'h7FFF;
            // BEQ / BNE with equal / different values, all register pairs including rs==rt
            for (i = 0; i < 6; i = i + 1) begin
                bt(O_BEQ, 0, 1, vv[i], vv[i]);
                bt(O_BEQ, 0, 1, vv[i], vv[(i + 1) % 6]);
                bt(O_BNE, 0, 1, vv[i], vv[i]);
                bt(O_BNE, 0, 1, vv[i], vv[(i + 1) % 6]);
            end
            // operands differing in exactly one bit
            for (i = 0; i < 16; i = i + 1) begin
                bt(O_BEQ, 0, 1, 16'h5A5A, 16'h5A5A ^ (16'h0001 << i));
                bt(O_BNE, 0, 1, 16'h5A5A ^ (16'h0001 << i), 16'h5A5A);
            end
            bt(O_BEQ, 1, 0, 16'h0003, 16'h0003);
            bt(O_BEQ, 0, 0, 16'h0003, 16'h0004);
            bt(O_BNE, 1, 1, 16'h0003, 16'h0004);
            bt(O_BEQ, 1, 2, 16'h0003, 16'h0004);   // r1 vs r2(0xAA)
            bt(O_BNE, 2, 3, 16'h0003, 16'h0004);   // r2 vs r3 (0xAA vs 0xBB)
            // BGZ / BLZ with non-negative rs only
            bt(O_BGZ, 0, 1, 16'h0000, 16'h0000);
            bt(O_BGZ, 0, 1, 16'h0001, 16'h0000);
            bt(O_BGZ, 0, 1, 16'h7FFF, 16'h0003);
            bt(O_BGZ, 1, 0, 16'h0000, 16'h0002);
            bt(O_BGZ, 1, 0, 16'h0009, 16'h0000);
            bt(O_BLZ, 0, 1, 16'h0000, 16'h0000);
            bt(O_BLZ, 0, 1, 16'h0001, 16'h0000);
            bt(O_BLZ, 0, 1, 16'h7FFF, 16'h0000);
            bt(O_BLZ, 1, 0, 16'h0000, 16'h0005);
            // backward loops
            li16(0, 16'h0005);
            loopa = wp;
            adi(0, 0, 8'hFF); wwd(0);
            br(O_BGZ, 0, 1); patch(lastbr, loopa);
            li16(1, 16'h0003);
            loopa = wp;
            adi(1, 1, 8'hFF); wwd(1);
            br(O_BNE, 1, 0); patch(lastbr, loopa);        // r0 == 0 here
            li16(0, 16'h0004);
            loopa = wp;
            adi(0, 0, 8'hFF); wwd(0);
            li16(1, 16'h0000);
            br(O_BEQ, 0, 1); patch(lastbr, lastbr + 2);   // exit when r0==0 (skip the back branch)
            br(O_BNE, 0, 1); patch(lastbr, loopa);
            wwd(3);
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    task prog_longbr_f;   // branch of +127
        begin
            clear_code;
            adi(3, 3, 8'h55);
            br(O_BEQ, 0, 0);
            patch(lastbr, lastbr + 127);
            code[lastbr + 127] = R_(F_WWD, 3, 0, 0);
        end
    endtask

    task prog_longbr_b;   // branch of -128
        integer i;
        begin
            clear_code;
            adi(3, 3, 8'h55);
            jmp(12'd130);
            wwd(3);
            emit(R_(F_HLT, 0, 0, 0));
            for (i = 4; i < 130; i = i + 1) code[i] = R_(F_ENI, i % 4, (i / 4) % 4, 0);
            wp = 130;
            br(O_BEQ, 1, 1);
            patch(lastbr, 2);
        end
    endtask

    // jumps / calls / returns, PC[15:12] handling, branches across 0x0FFF
    task prog_jmp;
        begin
            clear_code;
            // ---- subroutines at fixed addresses
            wp = 16'h040;                       // sub1: print r3, return through r3 (junk rt/rd fields)
            wwd(3); adi(1, 1, 8'h11); emit(R_(F_JPR, 3, 1, 2));
            wp = 16'h050;                       // sub2: return through r2 (link of JRL)
            wwd(2); adi(1, 1, 8'h22); emit(R_(F_JPR, 2, 3, 1));
            wp = 16'h060;                       // sub3: link register == target register (r0)
            wwd(0); adi(0, 0, 8'h00); wwd(1); emit(R_(F_JPR, 0, 0, 3));
            wp = 16'h070;                       // sub4: calls sub1 by JAL after saving r3 in r2
            rop(F_ORR, 2, 3, 3); wwd(2); jal(12'h040); wwd(3); emit(R_(F_JPR, 2, 0, 0));
            wp = 16'h020;                       // final section
            wwd(1); wwd(2); wwd(3);
            emit(R_(F_HLT, 0, 0, 0));
            wp = 16'h0FFE;                      // code just below 0x1000: branch across the boundary
            adi(2, 2, 8'h5A); br(O_BEQ, 0, 0);  // at 0xFFF: target 0xFFF + 5 = 0x1004
            patch(lastbr, 16'h1004);
            wp = 16'h1000;
            wwd(2);                             // fall-through marker (skipped)
            wp = 16'h1004;
            wwd(2); jmp(12'h010);               // -> 0x1010 (PC[15:12] = 1 is kept)
            wp = 16'h1010;
            wwd(1); li16(3, 16'h0020); emit(R_(F_JPR, 3, 0, 0));
            // ---- main
            wp = 0;
            jal(12'h040);                       // 0: r3=1, call sub1 -> returns to 1
            wwd(3);                             // 1
            li16(1, 16'h0050);                  // 2,3
            emit(R_(F_JRL, 1, 0, 2));           // 4: r2 = 5, PC = 0x50 (sub2) -> returns to 5
            wwd(2);                             // 5
            li16(0, 16'h0060);                  // 6,7
            emit(R_(F_JRL, 0, 3, 0));           // 8: rd == rs : r0 = 9, PC = 0x60
            wwd(0);                             // 9
            li16(3, 16'h0070);                  // 10,11
            emit(R_(F_JRL, 3, 1, 3));           // 12: rd == rs == r3 : r3=13, PC=0x70
            wwd(3);                             // 13
            jmp(12'h00F);                       // 14 -> 15
            wwd(0);                             // 15
            jmp(12'hFFE);                      // 16 -> 0xFFE, boundary branch, 0x1004, 0x1010, JPR -> 0x20
        end
    endtask

    // memory: round trips, sign-extended offsets, address wrap, rt==rs, many wait-state modes
    task prog_mem;
        integer k;
        begin
            clear_code;
            li16(0, 16'h8000); li16(1, 16'hBEEF); li16(2, 16'h1357);
            swd(1, 0, 8'h00); lwd(3, 0, 8'h00); wwd(3);
            swd(2, 0, 8'h05); lwd(3, 0, 8'h05); wwd(3); lwd(3, 0, 8'h00); wwd(3);
            swd(1, 0, 8'hFF); lwd(2, 0, 8'hFF); wwd(2);          // address 0x7FFF
            swd(2, 0, 8'h80); lwd(1, 0, 8'h80); wwd(1);          // address 0x7F80 (-128)
            swd(2, 0, 8'h7F); lwd(3, 0, 8'h7F); wwd(3);          // address 0x807F (+127)
            // base register overwritten by its own load / stored as data
            li16(0, 16'h9000); li16(1, 16'h0A0A);
            swd(1, 0, 8'h10);
            swd(0, 0, 8'h11);                                    // rt==rs
            lwd(0, 0, 8'h11); wwd(0);                            // rt==rs load
            lwd(2, 0, 8'hF0); wwd(2);
            // init pattern of the RAM, code area reads, address wrap
            li16(1, 16'hC000); lwd(2, 1, 8'h01); wwd(2); lwd(3, 1, 8'h02); wwd(3);
            li16(1, 16'h0000); lwd(2, 1, 8'h03); wwd(2); lwd(3, 1, 8'h00); wwd(3);
            li16(1, 16'hFFF0); lwd(2, 1, 8'h20); wwd(2); lwd(3, 1, 8'h0F); wwd(3);
            li16(1, 16'hFFFF); lwd(2, 1, 8'h01); wwd(2); lwd(3, 1, 8'h00); wwd(3);
            // loop: store a counter into consecutive words and read the sum back
            li16(0, 16'h8100); li16(1, 16'h0000); li16(2, 16'h0006); li16(3, 16'h0000);
            // r0 pointer, r1 index value, r2 loop counter, r3 sum
            // body
            begin : lp
                integer top;
                top = wp;
                adi(1, 1, 8'h07);
                swd(1, 0, 8'h00);
                adi(0, 0, 8'h01);
                adi(2, 2, 8'hFF);
                br(O_BGZ, 2, 0);
                patch(lastbr, top);
            end
            li16(0, 16'h8100); li16(2, 16'h0006);
            begin : lp2
                integer top;
                top = wp;
                lwd(1, 0, 8'h00);
                rop(F_ADD, 3, 3, 1);
                adi(0, 0, 8'h01);
                adi(2, 2, 8'hFF);
                br(O_BGZ, 2, 0);
                patch(lastbr, top);
            end
            wwd(3); wwd(1);
            // loaded value compared / used as branch condition / as address
            li16(0, 16'h8100);
            lwd(1, 0, 8'h02);
            lwd(2, 0, 8'h02);
            br(O_BEQ, 1, 2); wwd(1); patch(lastbr, wp); wwd(2);
            swd(3, 1, 8'h00);                                    // use loaded data as pointer (anywhere in RAM/ROM)
            lwd(3, 1, 8'h00); wwd(3);
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    // ENI / DSI / JPR / JRL / HLT with junk register fields must not disturb the register file
    // load into register r the address (emitted-load-start + load-length + delta); li16 has a variable length, so
    // delta=1 is the instruction right after the single instruction that follows the load sequence
    task li_target(input [1:0] r, input integer delta);
        integer w0, len, ok;
        begin
            w0 = wp; ok = 0;
            for (len = 1; len <= 3 && !ok; len = len + 1) begin
                wp = w0;
                li16(r, w0 + len + delta);
                if (wp - w0 == len) ok = 1;
            end
        end
    endtask

    task prog_misc2;
        integer nxt;
        begin
            clear_code;
            li16(0, 16'h1111); li16(1, 16'h2222); li16(2, 16'h3333); li16(3, 16'h4444);
            emit(R_(F_ENI, 0, 1, 2)); emit(R_(F_DSI, 3, 2, 1)); emit(R_(F_ENI, 1, 1, 1)); emit(R_(F_DSI, 2, 3, 3));
            emit(R_(F_ENI, 0, 0, 0)); emit(R_(F_DSI, 1, 0, 3));
            wwd(0); wwd(1); wwd(2); wwd(3);
            wwd(3); wwd(3); wwd(2); wwd(2);
            // JPR to the next instruction with junk rt/rd, must not write anything
            li_target(2, 1);
            emit(R_(F_JPR, 2, 1, 3));
            wwd(0); wwd(1); wwd(2); wwd(3);
            li_target(1, 1);
            emit(R_(F_JPR, 1, 3, 0));
            wwd(0); wwd(1); wwd(2); wwd(3);
            // JRL link value
            li_target(3, 2);
            emit(R_(F_JRL, 3, 0, 1));
            wwd(0);                                             // skipped
            wwd(1);                                             // link value
            wwd(0); wwd(1); wwd(2); wwd(3);
            emit(R_(F_ENI, 3, 3, 3));
            emit(R_(F_HLT, 1, 2, 3));                           // HLT with junk fields
            wwd(0);                                             // never reached
        end
    endtask

    task prog_hlt0;   // HLT as the very first instruction
        begin clear_code; end
    endtask

    task prog_wwd0;   // WWD at address 0 followed by HLT, back-to-back WWD
        begin
            clear_code;
            wwd(0); wwd(1); wwd(0); wwd(0);
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    // long counting loop (num_inst must keep counting well beyond 8 / 12 bits)
    task prog_count;
        integer top;
        begin
            clear_code;
            li16(0, 16'd1200);
            top = wp;
            adi(0, 0, 8'hFF); adi(1, 1, 8'h01); rop(F_ADD, 2, 2, 1);
            br(O_BGZ, 0, 0); patch(lastbr, top);
            wwd(1); wwd(2);
            emit(R_(F_HLT, 0, 0, 0));
        end
    endtask

    // short mixed program used for the reset-in-the-middle sweep
    task prog_mix;
        integer top;
        begin
            clear_code;
            li16(0, 16'h8000); li16(1, 16'h0123); li16(2, 16'h0003);
            wwd(1);
            swd(1, 0, 8'h02);
            top = wp;
            adi(1, 1, 8'h11); rop(F_SHL, 3, 1, 0); wwd(3);
            lwd(3, 0, 8'h02); wwd(3);
            swd(1, 0, 8'h03);
            adi(2, 2, 8'hFF);
            br(O_BGZ, 2, 0); patch(lastbr, top);
            jal(12'h030);
            wwd(3);
            emit(R_(F_HLT, 0, 0, 0));
            wp = 16'h030;
            wwd(1); lwd(1, 0, 8'h03); wwd(1); emit(R_(F_JPR, 3, 0, 0));
        end
    endtask

    // ------------------------------------------------------------------ random programs
        task pick_const(output [15:0] v);
        integer r;
        begin
            r = $urandom % 10;
            case (r)
                0: v = 16'h0000; 1: v = 16'h0001; 2: v = 16'hFFFF; 3: v = 16'h8000; 4: v = 16'h7FFF;
                5: v = 16'h00FF; 6: v = 16'hFF00;
                default: v = $urandom;
            endcase
            if (!li_ok(v)) v = 16'h3C5A;
        end
    endtask
    function [7:0] safe_imm(input [31:0] r);       // random imm8 with imm[5:0] != 28
        reg [7:0] x;
        begin x = r; if (x[5:0] == 6'd28) x[0] = 1'b1; safe_imm = x; end
    endfunction
    function [7:0] small_imm(input [31:0] r);      // 0..127 with imm[5:0] != 28
        reg [7:0] x;
        begin x = r; x[7] = 1'b0; if (x[5:0] == 6'd28) x[0] = 1'b1; small_imm = x; end
    endfunction

        // pending patches of the random generator (targets are item start addresses, known only after generation)
    integer item_addr [0:127];
    integer pt_n, pt_kind [0:255], pt_at [0:255], pt_item [0:255], pt_reg [0:255];
    task add_patch(input integer kind, input integer at, input integer item, input integer r);
        begin pt_kind[pt_n] = kind; pt_at[pt_n] = at; pt_item[pt_n] = item; pt_reg[pt_n] = r; pt_n = pt_n + 1; end
    endtask
    // 3-word constant load placeholder (patched later): LHI r,h ; ADI r,r,a ; ADI r,r,b
    task li3_placeholder(input [1:0] r, input integer item);
        begin add_patch(2, wp, item, r); emit(16'h0000); emit(16'h0000); emit(16'h0000); end
    endtask
    task resolve_patches(input integer base);
        integer q, tgt, aa;
        reg [7:0] h, l, a, b;
        reg [1:0] r;
        begin
            for (q = 0; q < pt_n; q = q + 1) begin
                tgt = item_addr[pt_item[q]];
                case (pt_kind[q])
                    0: patch(pt_at[q], tgt);
                    1: begin
                        code[pt_at[q]][11:0] = tgt[11:0];
                        // JAL whose target[5:0]==28 would alias WWD in the provided Control -> use JMP instead
                        if (code[pt_at[q]][15:12] == O_JAL && tgt[5:0] == 6'd28) code[pt_at[q]][15:12] = O_JMP;
                    end
                    default: begin
                        r = pt_reg[q];
                        h = tgt[15:8] + tgt[7]; l = tgt[7:0];
                        a = 8'd0;
                        for (aa = 3; aa >= 0; aa = aa - 1) begin
                            a = aa; b = l - aa;
                            if (a[5:0] != 6'd28 && b[5:0] != 6'd28) aa = -1;
                        end
                        code[pt_at[q]]     = I_(O_LHI, 2'd0, r, h);
                        code[pt_at[q] + 1] = I_(O_ADI, r, r, a);
                        code[pt_at[q] + 2] = I_(O_ADI, r, r, b);
                        if (h[5:0] == 6'd28) $display("TBBUG li3 hi");
                    end
                endcase
            end
        end
    endtask

    task gen_item(input integer i, input integer ns, input integer base);
        integer ty, j, n, k, top;
        reg [1:0] ra, rb, rc, rp;
        reg [15:0] cv;
        reg [5:0] fn;
        begin
            ty = $urandom % 24;
            ra = $urandom; rb = $urandom; rc = $urandom; rp = $urandom;
            j = i + 1 + ($urandom % 4); if (j > ns - 1) j = ns - 1;
            case (ty)
                0, 1, 2, 3, 4, 5: begin
                    n = 1 + $urandom % 3;
                    for (k = 0; k < n; k = k + 1) begin
                        fn = $urandom % 8;
                        rop(fn, $urandom, $urandom, $urandom);
                        if ($urandom % 2) wwd($urandom);
                    end
                end
                6: begin adi(ra, rb, safe_imm($urandom)); wwd(ra); end
                7: begin ori(ra, rb, safe_imm($urandom)); wwd(ra); end
                8: begin lhi(ra, safe_imm($urandom)); wwd(ra); end
                9: begin pick_const(cv); li16(ra, cv); if ($urandom % 2) wwd(ra); end
                10: begin wwd(ra); wwd(rb); end
                11: begin emit(R_((($urandom % 2) ? F_ENI : F_DSI), $urandom, $urandom, $urandom)); wwd(ra); end
                12, 13, 14: begin
                    // pointer macro + a few loads / stores
                    lhi(rp, 8'h80 + ($urandom % 16)); adi(rp, rp, small_imm($urandom));
                    n = 1 + $urandom % 3;
                    for (k = 0; k < n; k = k + 1) begin
                        if ($urandom % 2) swd($urandom, rp, small_imm($urandom) | ($urandom % 2 ? 8'h80 : 8'h00));
                        else begin lwd(rb, rp, safe_imm($urandom)); if ($urandom % 2) wwd(rb); end
                        if (rb == rp && k < n - 1) k = n;     // do not use a clobbered pointer more than once
                    end
                end
                15: begin
                    if ($urandom % 2) swd($urandom, ra, $urandom);
                    else begin lwd(rb, ra, safe_imm($urandom)); wwd(rb); end
                end
                16, 17, 18: begin    // BEQ / BNE
                    rb = (($urandom % 3) == 0) ? ra : rb;
                    br((($urandom % 2) ? O_BEQ : O_BNE), ra, rb);
                    add_patch(0, lastbr, j, 0);
                end
                19, 20: begin    // BGZ / BLZ on a non-negative value
                    lhi(ra, 8'h00);
                    adi(ra, ra, (($urandom % 4) == 0) ? 8'h00 : small_imm($urandom));
                    br((($urandom % 2) ? O_BGZ : O_BLZ), ra, rb);
                    add_patch(0, lastbr, j, 0);
                end
                21: begin
                    add_patch(1, wp, j, 0);
                    if ($urandom % 2) jmp(12'h000); else jal(12'h000);
                end
                22: begin        // JPR / JRL through a register
                    li3_placeholder(ra, j);
                    if ($urandom % 2) emit(R_(F_JPR, ra, $urandom, $urandom));
                    else emit(R_(F_JRL, ra, $urandom, $urandom));
                end
                default: begin   // counted loop (counter never negative)
                    rp = $urandom;
                    lhi(rp, 8'h00); adi(rp, rp, 8'h01 + ($urandom % 3));
                    top = wp;
                    // two body instructions that do not write the counter
                    for (k = 0; k < 2; k = k + 1) begin
                        ra = $urandom; if (ra == rp) ra = ra + 1;
                        rop($urandom % 8, ra, $urandom, $urandom);
                    end
                    adi(rp, rp, 8'hFF);
                    br(O_BGZ, rp, $urandom); patch(lastbr, top);
                end
            endcase
        end
    endtask

    task gen_random(input integer ns, input integer base);
        integer i;
        reg [15:0] cv;
        begin
            clear_code; pt_n = 0;
            if (base != 0) begin                // launcher at 0: jump to the program region
                li16(0, base); emit(R_(F_JPR, 0, 0, 0));
            end
            wp = base;
            // initial register seeding
            pick_const(cv); li16(0, cv); pick_const(cv); li16(1, cv); pick_const(cv); li16(2, cv); pick_const(cv); li16(3, cv);
            for (i = 0; i < ns - 1; i = i + 1) begin
                item_addr[i] = wp;
                gen_item(i, ns, base);
            end
            item_addr[ns - 1] = wp;
            emit(R_(F_HLT, $urandom, $urandom, $urandom));
            resolve_patches(base);
        end
    endtask

    // ------------------------------------------------------------------ main sequence
    integer p, k, c, nsl, bs;
    initial begin
        reset_n = 0; fmode = 0; dmode = 0; idle_hi = 0; chk_en = 0;
        init_data;
        clear_code; load_code;
        repeat (4) tick;
        chk_en = 1;
        repeat (2) tick;

        // ---- directed programs under several memory-timing configurations
        prog_hlt0;     reset_n = 0; load_code; run_cfgs(0, 3, 40);
        prog_wwd0;     reset_n = 0; load_code; run_cfgs(0, 9, 300);
        prog_imm;      reset_n = 0; load_code; run_cfgs(0, 3, 3000);
        prog_alu;      reset_n = 0; load_code; run_cfgs(0, 4, 4000);
        prog_br;       reset_n = 0; load_code; run_cfgs(0, 4, 4000);
        prog_longbr_f; reset_n = 0; load_code; run_cfgs(0, 1, 400);
        prog_longbr_b; reset_n = 0; load_code; run_cfgs(2, 3, 800);
        prog_jmp;      reset_n = 0; load_code; run_cfgs(0, 5, 2000);
        prog_mem;      reset_n = 0; load_code; run_cfgs(0, 9, 4000);
        prog_misc2;    reset_n = 0; load_code; run_cfgs(0, 5, 2000);
        prog_count;    reset_n = 0; load_code; run_cfgs(0, 0, 20000);

        // ---- reset in the middle: sweep the cut point through the whole execution of a mixed program
        prog_mix; reset_n = 0; load_code;
        for (k = 0; k < 2; k = k + 1) begin
            for (c = 1; c <= 100; c = c + 1) begin
                set_cfg(k == 0 ? (c % 2) : 2 + (c % 8));
                start_run(1 + (c % 2), c % 3 == 0);
                run_to_halt(1000, c, c + k, 30, 0);
            end
        end
        // reset while halted, and during/after halt
        prog_hlt0; reset_n = 0; load_code;
        set_cfg(2); hlim = 30;
        for (c = 0; c < 7; c = c + 1) begin start_run(1, 0); run_to_halt(100, 12 + c, c, 12, 0); end
        hlim = 6;
        prog_misc2; reset_n = 0; load_code;
        for (c = 20; c < 120; c = c + 3) begin set_cfg(c); start_run(1, 0); run_to_halt(500, c, c, 25, 0); end

        // ---- random programs
        for (p = 0; p < 120; p = p + 1) begin
            nsl = 12 + ($urandom % 40);
            bs  = (($urandom % 3) == 0) ? 16'h1000 : 0;
            gen_random(nsl, bs);
            reset_n = 0; load_code;
            set_cfg($urandom);
            start_run(1 + ($urandom % 3), $urandom % 2);
            case (p % 4)
                0: run_to_halt(4000, 0, 0, 0, 0);
                1: run_to_halt(4000, 0, 0, 0, 13);
                2: run_to_halt(4000, 1 + ($urandom % 400), $urandom, 200, 0);
                default: run_to_halt(4000, 1 + ($urandom % 150), $urandom, 400, 29);
            endcase
        end
        repeat (4) tick;
        @(posedge clk); #9;
        $finish;
    end

    // ------------------------------------------------------------------ result
    integer fe;
    final begin
        fe = (pa.errors < pb.errors) ? pa.errors : pb.errors;
        $display("info: errors V0(LWD with WB cycle)=%0d V1(LWD without WB cycle)=%0d tbwarn=%0d", pa.errors, pb.errors, pa.twarn + pb.twarn);
        $display("Mismatches: %0d in %0d samples", fe, pa.samples);
    end

    // watchdog (the stimulus never waits on the DUT, so this must never fire)
    initial begin #300_000_000; $display("TIMEOUT"); $finish; end
endmodule
