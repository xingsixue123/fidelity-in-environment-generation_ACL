`timescale 1ns/1ps
`define TB_RUN0 1100
`define TB_RUN1 1500
`define TB_RUN2 1700
`define TB_RUN3 2000
// Testbench for not_self_contain__Prob006_cpu_top.
//
// Both CPUs (RefModule and TopModule) run on the same clock, each with its OWN behavioural memory/handshake model
// (tb_cpu_env) so that the memory responses depend only on that CPU's own requests.  Every cycle the observable
// outputs (readM, address, output_port, num_inst) are recorded just before the clock edge and compared after the
// run, instruction by instruction ("epochs" delimited by num_inst):
//   * register / branch / jump / WWD instructions (no memory access): cycle-exact comparison of readM, address and
//     output_port over the whole instruction (fetch wait cycles, the single execute cycle, next fetch start);
//   * LWD / SWD: the prompt does not fix how many cycles the memory phase takes, so only the first fetch address, the
//     data flow (through the loaded values observed with WWD later) and the store transactions (address,data)
//     are compared, plus the completion of the instruction (the next instruction must start);
//   * HLT: fetch + execute cycle identical, afterwards readM must stay 0 and output_port must be z;
//   * while reset_n is low: readM = 0 and num_inst = 0.
module tb_cpu_env #(parameter NC = 32000, parameter EPN = 2048, parameter NSEG = 8) (
    input clk, input reset_n,
    input readM, input [15:0] address, inout [15:0] data,
    output reg inputReady,
    input [15:0] num_inst, input [15:0] output_port,
    input [1:0] pat, input [3:0] seg
);
    // ------------------------------------------------------------------ program image
    reg [15:0] prog [0:1023];
    reg [15:0] hi   [0:63];       // image at 0x1000 .. 0x103F
    reg [15:0] wmem [0:65535];
    reg        wflag[0:65535];
    integer pc, hpc;
    integer i;

    function [15:0] hashf(input [15:0] a);
        reg [31:0] x;
        begin x = {16'h0, a} * 32'h9E3779B1; hashf = x[31:16] ^ x[15:0] ^ 16'h5A5A; end
    endfunction
    function [15:0] fR(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] f);
        fR = {4'hF, rs, rt, rd, f};
    endfunction
    function [15:0] fI(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        fI = {op, rs, rt, imm};
    endfunction
    function [15:0] fJ(input [3:0] op, input [11:0] t);
        fJ = {op, t};
    endfunction

    task emit(input [15:0] w);
        begin
            // quirk guard: the provided Control gives RegWrite=0 whenever IR[5:0]==28 (even for I/J types)
            if (w[15:12] != 4'd15 && w[15:12] != 4'd9 && w[5:0] == 6'd28 &&
                (w[15:12]==4'd4 || w[15:12]==4'd5 || w[15:12]==4'd6 || w[15:12]==4'd7 || w[15:12]==4'd10))
                $display("BUILD WARNING: instruction %h at %0d has IR[5:0]==28", w, pc);
            prog[pc] = w; pc = pc + 1;
        end
    endtask
    task emith(input [15:0] w);
        begin hi[hpc] = w; hpc = hpc + 1; end
    endtask
    task wwd(input [1:0] r);  emit(fR(r, 2'd0, 2'd0, 6'd28)); endtask
    task rr(input [5:0] f, input [1:0] rs, input [1:0] rt, input [1:0] rd); emit(fR(rs, rt, rd, f)); endtask
    task li_at(input integer at, input [1:0] r, input [15:0] v);
        reg [7:0] lo, h;
        begin
            lo = v[7:0]; h = v[15:8] + (lo[7] ? 8'd1 : 8'd0);
            prog[at]   = fI(4'd6, 2'd0, r, h);       // LHI r,h
            prog[at+1] = fI(4'd4, r, r, lo);         // ADI r,r,lo (sign-extended)
        end
    endtask
    task li(input [1:0] r, input [15:0] v);
        begin li_at(pc, r, v); pc = pc + 2; end
    endtask
    task br(input [3:0] op, input [1:0] rs, input [1:0] rt, input integer skip);
        emit(fI(op, rs, rt, skip + 1));
    endtask
    // branch followed by two poison WWDs (skipped when taken) and a join WWD
    task chk_br(input [3:0] op, input [1:0] rs, input [1:0] rt);
        begin br(op, rs, rt, 2); wwd(2'd1); wwd(2'd2); wwd(2'd3); end
    endtask

    integer lp, jx, jy, k;
    task build;
        begin
            for (i = 0; i < 1024; i = i + 1) prog[i] = hashf(i);
            for (i = 0; i < 64;   i = i + 1) hi[i]   = hashf(16'h1000 + i);
            pc = 0; hpc = 0;
            // ---------------- A: immediates and ALU-type R instructions
            emit(fI(4'd6,2'd0,2'd1,8'h12));   // LHI r1,0x12
            emit(fI(4'd5,2'd1,2'd1,8'h34));   // ORI r1,r1,0x34
            emit(fI(4'd4,2'd1,2'd2,8'hFB));   // ADI r2,r1,-5
            emit(fI(4'd5,2'd2,2'd3,8'h80));   // ORI r3,r2,0x80 (sign extended)
            wwd(3); wwd(1); wwd(2);
            rr(0,1,2,0); wwd(0);   // ADD
            rr(1,1,3,0); wwd(0);   // SUB
            rr(2,1,3,0); wwd(0);   // AND
            rr(3,1,2,0); wwd(0);   // ORR
            rr(4,3,0,0); wwd(0);   // NOT
            rr(5,1,0,0); wwd(0);   // TCP
            rr(6,3,0,0); wwd(0);   // SHL
            rr(7,3,0,0); wwd(0);   // SHR (negative)
            rr(7,1,0,0); wwd(0);   // SHR (positive)
            rr(0,1,1,3); wwd(3);   // rd differs from rs/rt
            rr(1,3,1,2); wwd(2);
            rr(3,2,3,1); wwd(1);
            rr(2,1,1,1); wwd(1);   // rd==rs==rt
            rr(0,0,0,0); wwd(0);
            li(1,16'h8000); li(2,16'h7FFF);
            wwd(1); wwd(2);
            rr(0,1,1,0); wwd(0);
            rr(0,2,2,0); wwd(0);
            rr(0,2,1,0); wwd(0);
            rr(1,1,2,0); wwd(0);
            rr(1,2,1,0); wwd(0);
            rr(5,1,0,0); wwd(0);   // TCP 0x8000
            li(0,16'h0000);
            rr(5,0,0,3); wwd(3);   // TCP 0
            rr(4,1,0,0); wwd(0);
            rr(6,1,0,0); wwd(0);
            rr(6,2,0,0); wwd(0);
            rr(7,1,0,0); wwd(0);
            rr(7,2,0,0); wwd(0);
            li(3,16'hFFFF);
            rr(7,3,0,0); wwd(0);
            rr(0,3,3,0); wwd(0);
            rr(1,0,3,0); wwd(0);
            rr(2,3,2,0); wwd(0);
            emit(fI(4'd5,2'd0,2'd1,8'h7F)); wwd(1);   // ORI positive imm
            emit(fI(4'd5,2'd0,2'd1,8'h80)); wwd(1);   // ORI negative imm (sign extended)
            emit(fI(4'd4,2'd2,2'd2,8'h7F)); wwd(2);   // ADI +127
            emit(fI(4'd4,2'd2,2'd2,8'h80)); wwd(2);   // ADI -128
            emit(fI(4'd4,2'd3,2'd3,8'h01)); wwd(3);
            emit(fI(4'd6,2'd3,2'd0,8'h01)); wwd(0);   // LHI r0,0x01 (rs ignored)
            emit(fI(4'd6,2'd0,2'd0,8'hFF)); wwd(0);   // LHI r0,0xFF
            emit(fI(4'd6,2'd2,2'd3,8'h80)); wwd(3);
            // ---------------- B: branches
            li(0,16'h0000);
            emit(fI(4'd4,2'd0,2'd1,8'h05)); emit(fI(4'd4,2'd0,2'd2,8'h05)); emit(fI(4'd4,2'd0,2'd3,8'hFD));
            chk_br(4'd1,2'd1,2'd2);   // BEQ taken
            chk_br(4'd1,2'd1,2'd3);   // BEQ not taken
            chk_br(4'd0,2'd1,2'd3);   // BNE taken
            chk_br(4'd0,2'd1,2'd2);   // BNE not taken
            chk_br(4'd2,2'd1,2'd0);   // BGZ r1=5 taken
            chk_br(4'd2,2'd0,2'd0);   // BGZ r0=0 not taken
            chk_br(4'd3,2'd1,2'd0);   // BLZ r1=5 not taken
            chk_br(4'd3,2'd0,2'd0);   // BLZ r0=0 not taken
            chk_br(4'd1,2'd0,2'd0);   // BEQ r0,r0 taken
            chk_br(4'd0,2'd0,2'd0);   // BNE r0,r0 not taken
            chk_br(4'd1,2'd3,2'd3);   // BEQ r3,r3 taken
            chk_br(4'd0,2'd2,2'd2);   // BNE r2,r2 not taken
            chk_br(4'd0,2'd2,2'd3);   // BNE taken
            chk_br(4'd1,2'd2,2'd3);   // BEQ not taken
            li(2,16'h8005);
            chk_br(4'd1,2'd1,2'd2);   // BEQ 5 vs 0x8005 not taken
            chk_br(4'd0,2'd1,2'd2);   // BNE taken
            li(2,16'h0004);
            chk_br(4'd1,2'd1,2'd2);   // 5 vs 4: not taken
            chk_br(4'd0,2'd1,2'd2);   // taken
            li(1,16'h7FFF);
            chk_br(4'd2,2'd1,2'd0);   // BGZ 0x7FFF taken
            chk_br(4'd3,2'd1,2'd0);   // BLZ 0x7FFF not taken
            li(1,16'h0001);
            chk_br(4'd2,2'd1,2'd0);   // BGZ 1 taken
            li(1,16'h0005); li(2,16'h0005);
            // branch to the next instruction (imm = 1)
            emit(fI(4'd1,2'd1,2'd2,8'h01)); wwd(1);
            // backward loop: r0 = 3; do { r0--; WWD r0 } while (r0 > 0)
            li(0,16'h0003);
            lp = pc;
            emit(fI(4'd4,2'd0,2'd0,8'hFF)); wwd(0);
            emit(fI(4'd2,2'd0,2'd0,(lp - pc)));
            wwd(1);
            // far forward branch (+127), 126 never-executed filler words
            li(0,16'h0000);
            emit(fI(4'd1,2'd0,2'd0,8'h7F));
            for (k = 0; k < 126; k = k + 1) wwd(2'd0);
            wwd(2);
            // backward branch of -37: loop body of 36 ADIs executed twice
            li(1,16'h0002); li(2,16'h0000);
            lp = pc;
            for (k = 0; k < 36; k = k + 1) emit(fI(4'd4,2'd2,2'd2,8'h01));
            emit(fI(4'd4,2'd1,2'd1,8'hFF));
            emit(fI(4'd2,2'd1,2'd0,(lp - pc)));
            wwd(2); wwd(1);
            // ---------------- C: jumps
            li(1,16'h0011); li(2,16'h0022); li(3,16'h0033);
            jx = pc; emit(0); wwd(1); wwd(2);                 // JMP forward over two poison WWDs
            prog[jx] = fJ(4'd9, pc[11:0]); wwd(3);
            jx = pc; emit(0); wwd(1); wwd(2);                 // JAL forward, link in r3
            prog[jx] = fJ(4'd10, pc[11:0]); wwd(3);
            li(1,16'h0011); li(2,16'h0022);
            jx = pc; pc = pc + 2; rr(25,2,0,0); wwd(1); wwd(3);   // JPR r2 (rd field points at a dead register r0)
            li_at(jx, 2'd2, pc); li(0,16'h0000); wwd(1);
            jx = pc; pc = pc + 2; rr(26,2,3,3); wwd(1); wwd(2);   // JRL r2, link -> r3
            li_at(jx, 2'd2, pc); wwd(3);
            jx = pc; pc = pc + 2; rr(26,2,3,2); wwd(1); wwd(3);   // JRL with rd == rs: link -> r2
            li_at(jx, 2'd2, pc); wwd(2);
            // trip to the 0x1000 region (PC[15:12] = 1 for JMP/JAL/branches there) and back with JPR
            jx = pc; pc = pc + 2; li(2,16'h1000); rr(25,2,0,0); wwd(1); wwd(2);
            li_at(jx, 2'd1, pc); li(0,16'h0000); li(3,16'h0003); wwd(3);
            // ---------------- D: memory instructions
            li(1,16'h0800); li(0,16'h1111); li(2,16'h2222); li(3,16'h3333);
            emit(fI(4'd8,2'd1,2'd0,8'h00));                   // SWD r0 -> [r1+0]
            emit(fI(4'd8,2'd1,2'd2,8'h04));                   // SWD r2 -> [r1+4]
            emit(fI(4'd8,2'd1,2'd3,8'hFC));                   // SWD r3 -> [r1-4]
            emit(fI(4'd7,2'd1,2'd2,8'h00)); wwd(2);           // LWD r2 <- [r1+0]
            emit(fI(4'd7,2'd1,2'd0,8'h04)); wwd(0);
            emit(fI(4'd7,2'd1,2'd3,8'hFC)); wwd(3);
            emit(fI(4'd7,2'd1,2'd0,8'h7F)); wwd(0);           // unwritten
            emit(fI(4'd7,2'd1,2'd2,8'h80)); wwd(2);           // unwritten, -128
            emit(fI(4'd7,2'd1,2'd0,8'h00)); rr(0,0,0,2); wwd(2);   // load, then use right away
            emit(fI(4'd8,2'd1,2'd0,8'h01));                   // store loaded value
            emit(fI(4'd7,2'd1,2'd3,8'h01)); wwd(3);
            emit(fI(4'd8,2'd1,2'd1,8'h08));                   // SWD r1 -> [r1+8]  (rs == rt)
            emit(fI(4'd7,2'd1,2'd2,8'h08)); wwd(2);
            emit(fI(4'd7,2'd1,2'd1,8'h02)); wwd(1);           // LWD r1 <- [r1+2] (rt == rs)
            li(1,16'h0800);
            li(0,16'hAAAA); emit(fI(4'd8,2'd1,2'd0,8'h10));   // overwrite the same address twice
            li(0,16'h5555); emit(fI(4'd8,2'd1,2'd0,8'h10));
            emit(fI(4'd7,2'd1,2'd3,8'h10)); wwd(3);
            li(2,16'h0123); li(3,16'h0456);
            emit(fI(4'd8,2'd1,2'd2,8'h20)); emit(fI(4'd8,2'd1,2'd3,8'h21));   // adjacent stores
            emit(fI(4'd7,2'd1,2'd0,8'h21)); emit(fI(4'd7,2'd1,2'd2,8'h20)); wwd(0); wwd(2);
            li(2,16'h8000);
            emit(fI(4'd8,2'd2,2'd3,8'h00));                   // store at 0x8000
            emit(fI(4'd7,2'd2,2'd0,8'h00)); wwd(0);
            emit(fI(4'd7,2'd2,2'd0,8'hFF)); wwd(0);           // 0x7FFF
            li(2,16'hFFFF);
            emit(fI(4'd7,2'd2,2'd0,8'h01)); wwd(0);           // address wraps to 0 (reads the program word at 0)
            li(1,16'h08F0);
            li(0,16'h0BAD); emit(fI(4'd8,2'd1,2'd0,8'h20));   // carry across the low byte
            emit(fI(4'd7,2'd1,2'd3,8'h20)); wwd(3);
            li(1,16'h0900); emit(fI(4'd7,2'd1,2'd2,8'h10)); wwd(2);
            // ---------------- end
            emit(fR(2'd0,2'd0,2'd0,6'd29));                   // HLT
            if (pc > 900) $display("BUILD WARNING: program too long %0d", pc);
            // ---------------- high region code (0x1000..)
            emith(fR(2'd2,2'd0,2'd0,6'd28));                  // 1000: WWD r2
            emith(fJ(4'd10, 12'h005));                        // 1001: JAL 0x1005, link r3 = 0x1002
            emith(fR(2'd0,2'd0,2'd0,6'd28));                  // 1002: poison
            emith(fR(2'd1,2'd0,2'd0,6'd28));                  // 1003: poison
            emith(fR(2'd2,2'd0,2'd0,6'd28));                  // 1004: poison
            emith(fR(2'd3,2'd0,2'd0,6'd28));                  // 1005: WWD r3
            emith(fJ(4'd9, 12'h008));                         // 1006: JMP 0x1008
            emith(fR(2'd0,2'd0,2'd0,6'd28));                  // 1007: poison
            emith(fI(4'd1,2'd2,2'd2,8'h03));                  // 1008: BEQ r2,r2,+3 -> 0x100B
            emith(fR(2'd0,2'd0,2'd0,6'd28));                  // 1009: poison
            emith(fR(2'd1,2'd0,2'd0,6'd28));                  // 100A: poison
            emith(fI(4'd4,2'd2,2'd0,8'h01));                  // 100B: ADI r0,r2,1
            emith(fR(2'd0,2'd0,2'd0,6'd28));                  // 100C: WWD r0 (0x1001)
            emith(fR(2'd1,2'd0,2'd0,6'd25));                  // 100D: JPR r1 (rd = r0, dead)
        end
    endtask

    // ------------------------------------------------------------------ memory / handshake model
    function [15:0] mread(input [15:0] a);
        begin
            if (wflag[a])                       mread = wmem[a];
            else if (a < 16'd1024)              mread = prog[a];
            else if (a >= 16'h1000 && a < 16'h1040) mread = hi[a - 16'h1000];
            else                                mread = hashf(a);
        end
    endfunction

    function integer lat(input integer n);
        begin
            case (pat)
                2'd0: lat = 0;
                2'd1: lat = 1;
                2'd2: lat = (n * 7 + 3) % 4;
                default: lat = (n * 5 + n / 3) % 5;
            endcase
        end
    endfunction

    reg        oe;
    reg [15:0] drv;
    assign data = oe ? drv : 16'bz;

    reg        active, is_wr, wr_in, wr_now;
    integer    wait_cnt, rtxn, wtxn, wr_ep;
    reg [15:0] wr_addr, wr_data;
    reg [31:0] shash [0:NSEG*EPN-1];
    integer    nst   [0:NSEG*EPN-1];
    integer    first [0:NSEG*EPN-1];
    integer    cnt   [0:NSEG*EPN-1];

    function integer cur_epoch(input dummy);
        begin
            if (^num_inst === 1'bx || num_inst >= EPN || seg >= NSEG) cur_epoch = -1;
            else cur_epoch = seg * EPN + num_inst;
        end
    endfunction

    task clear_mem;
        integer q;
        begin for (q = 0; q < 65536; q = q + 1) wflag[q] = 1'b0; end
    endtask

    initial begin
        for (i = 0; i < NSEG*EPN; i = i + 1) begin shash[i] = 0; nst[i] = 0; first[i] = 0; cnt[i] = 0; end
        inputReady = 1'b0; oe = 1'b0; drv = 16'h0; active = 0; is_wr = 0; wr_in = 0; wr_now = 0;
        wait_cnt = 0; rtxn = 0; wtxn = 0; wr_ep = -1; wr_addr = 0; wr_data = 0;
        clear_mem;
        build;
    end

    // asynchronous restart of the memory model whenever reset_n falls
    always @(negedge reset_n) begin
        inputReady = 1'b0; oe = 1'b0; active = 0; wr_in = 0; wr_now = 0; rtxn = 0; wtxn = 0; wait_cnt = 0;
        clear_mem;
    end

    // protocol / memory response, evaluated in the middle of each clock cycle (away from the active edge)
    always @(negedge clk) begin
        if (reset_n !== 1'b0) begin
            if (inputReady === 1'b1) begin          // the CPU saw inputReady at the edge that just happened
                inputReady = 1'b0; oe = 1'b0; active = 0; if (!is_wr) rtxn = rtxn + 1;
            end
            #1;
            if (reset_n !== 1'b0) begin
                wr_now = (readM === 1'b0) && (data !== 16'hzzzz);
                if (wr_now) begin
                    if (!wr_in) begin wr_in = 1; wr_ep = cur_epoch(0); end
                    wr_addr = address; wr_data = data;
                end else if (wr_in) begin           // store request ended: commit the last (address,data) seen
                    wflag[wr_addr] = 1'b1; wmem[wr_addr] = wr_data;
                    if (wr_ep >= 0) begin shash[wr_ep] = shash[wr_ep] * 31 + {wr_addr, wr_data}; nst[wr_ep] = nst[wr_ep] + 1; end
                    wr_in = 0; wtxn = wtxn + 1;
                end
                if (active && ((is_wr && !wr_now) || (!is_wr && readM !== 1'b1))) begin
                    active = 0; oe = 1'b0; inputReady = 1'b0;      // request vanished
                end
                if (!active) begin
                    if (readM === 1'b1) begin active = 1; is_wr = 0; wait_cnt = lat(rtxn); end
                    else if (wr_now)    begin active = 1; is_wr = 1; wait_cnt = lat(wtxn); end
                end
                if (active) begin
                    if (wait_cnt == 0) begin
                        inputReady = 1'b1;
                        if (!is_wr) begin oe = 1'b1; drv = mread(address); end
                    end else begin
                        wait_cnt = wait_cnt - 1;
                        if (!is_wr) begin oe = 1'b1; drv = ~mread(address) ^ {rtxn[7:0], 8'h3C}; end   // garbage until inputReady
                    end
                end
            end
        end
    end

    // ------------------------------------------------------------------ per-cycle trace (sampled just before the rising edge)
    integer cyc, badn;
    reg [32:0] trace   [0:NC-1];
    reg [15:0] tr_ninst[0:NC-1];
    reg        tr_rst  [0:NC-1];
    reg [3:0]  tr_seg  [0:NC-1];
    integer    idx_s;
    initial begin cyc = 0; badn = 0; end
    always @(negedge clk) begin
        #4;
        if (cyc < NC) begin
            trace[cyc]    = {readM, address, output_port};
            tr_ninst[cyc] = num_inst;
            tr_rst[cyc]   = (reset_n === 1'b0);
            tr_seg[cyc]   = seg;
            if (reset_n !== 1'b0) begin
                idx_s = cur_epoch(0);
                if (idx_s < 0) badn = badn + 1;
                else begin
                    if (cnt[idx_s] == 0) first[idx_s] = cyc;
                    cnt[idx_s] = cnt[idx_s] + 1;
                end
            end
            cyc = cyc + 1;
        end
    end
endmodule

module tb;
    localparam EPN = 2048, NSEG = 8;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        reset_n;
    reg [1:0]  pat;
    reg [3:0]  seg;

    tri  [15:0] data_r, data_d;
    wire [15:0] addr_r, addr_d, ni_r, ni_d, op_r, op_d;
    wire        readM_r, readM_d, ready_r, ready_d;

    RefModule ref_cpu (.readM(readM_r), .address(addr_r), .data(data_r), .inputReady(ready_r),
                       .reset_n(reset_n), .clk(clk), .num_inst(ni_r), .output_port(op_r));
    TopModule top_module1 (.readM(readM_d), .address(addr_d), .data(data_d), .inputReady(ready_d),
                       .reset_n(reset_n), .clk(clk), .num_inst(ni_d), .output_port(op_d));

    tb_cpu_env env_r (.clk(clk), .reset_n(reset_n), .readM(readM_r), .address(addr_r), .data(data_r),
                      .inputReady(ready_r), .num_inst(ni_r), .output_port(op_r), .pat(pat), .seg(seg));
    tb_cpu_env env_d (.clk(clk), .reset_n(reset_n), .readM(readM_d), .address(addr_d), .data(data_d),
                      .inputReady(ready_d), .num_inst(ni_d), .output_port(op_d), .pat(pat), .seg(seg));

    integer errors = 0, samples = 0;
    task err(input [8*40-1:0] what, input integer a, input integer b);
        begin
            errors = errors + 1;
            if (errors <= 12) $display("MISMATCH %0s (%0d, %0d) t=%0t", what, a, b, $time);
        end
    endtask

    function integer kind_of(input [15:0] ins);
        begin
            if (ins[15:12] == 4'd7 || ins[15:12] == 4'd8) kind_of = 1;
            else if (ins[15:12] == 4'd15 && ins[5:0] == 6'd29) kind_of = 2;
            else kind_of = 0;
        end
    endfunction

    function [15:0] instr_at(input [15:0] a);
        begin
            if (a < 16'd1024) instr_at = env_r.prog[a];
            else if (a >= 16'h1000 && a < 16'h1040) instr_at = env_r.hi[a - 16'h1000];
            else instr_at = 16'hxxxx;
        end
    endfunction

    integer seg_end [0:NSEG-1];
    reg     prev_mem;

    task check_all;
        integer c, s, e, idx, j, j0, nc, fr, cr, fd, cd, kd, nsegs, lastc;
        reg [15:0] a0r, a0d, ins;
        reg hlt_seen, excuse, comp_r, comp_d;
        begin
            nc = env_r.cyc;
            if (env_d.cyc != nc) err("cycle count", env_d.cyc, nc);
            nsegs = seg + 1;
            for (s = 0; s < NSEG; s = s + 1) seg_end[s] = -1;
            for (c = 0; c < nc; c = c + 1) if (!env_r.tr_rst[c]) seg_end[env_r.tr_seg[c]] = c;
            // reset phases: readM = 0, num_inst = 0
            for (c = 0; c < nc; c = c + 1) if (env_r.tr_rst[c]) begin
                samples = samples + 1;
                if (!(env_d.trace[c][32] === 1'b0 && env_d.tr_ninst[c] === 16'd0)) err("reset state", c, 0);
            end
            samples = samples + 1;
            if (env_d.badn != 0) err("num_inst unknown/out of range", env_d.badn, 0);
            if (env_r.badn != 0) err("REF num_inst out of range", env_r.badn, 0);
            for (s = 0; s < nsegs; s = s + 1) begin
                hlt_seen = 0; prev_mem = 0;
                for (e = 0; e < EPN - 1; e = e + 1) begin
                    idx = s * EPN + e;
                    cr = env_r.cnt[idx]; cd = env_d.cnt[idx];
                    fr = env_r.first[idx]; fd = env_d.first[idx];
                    if (!hlt_seen && (cr != 0 || cd != 0)) begin
                        if (cr == 0 || cd == 0) begin
                            // one side has not started this instruction: only acceptable if it is a slower memory
                            // instruction's completion right at the end of a segment
                            excuse = 0;
                            if (prev_mem) begin
                                if (cr != 0 && (seg_end[s] - fr) < 24) excuse = 1;
                                if (cd != 0 && (seg_end[s] - fd) < 24) excuse = 1;
                            end
                            samples = samples + 1;
                            if (!excuse) err("missing instruction", s * 10000 + e, cr * 100000 + cd);
                            prev_mem = 0;
                        end else begin
                            a0r = env_r.trace[fr][31:16]; a0d = env_d.trace[fd][31:16];
                            ins = instr_at(a0r);
                            kd = kind_of(ins);
                            prev_mem = (kd == 1);
                            samples = samples + 1;
                            if (a0r !== a0d) err("fetch address", s * 10000 + e, 0);
                            if (kd == 0) begin
                                samples = samples + 1;
                                if (cr != cd) err("instruction length", s * 10000 + e, cr * 1000 + cd);
                                for (j = 0; j < cr && j < cd; j = j + 1) begin
                                    samples = samples + 1;
                                    if (env_r.trace[fr + j] !== env_d.trace[fd + j]) begin
                                        err("cycle trace", s * 10000 + e, j);
                                    end
                                end
                            end else if (kd == 1) begin
                                comp_r = (env_r.cnt[idx + 1] > 0); comp_d = (env_d.cnt[idx + 1] > 0);
                                if (comp_r && comp_d) begin
                                    samples = samples + 1;
                                    if (env_r.shash[idx] !== env_d.shash[idx] || env_r.nst[idx] != env_d.nst[idx])
                                        err("store transactions", s * 10000 + e, env_d.nst[idx]);
                                end
                            end else begin
                                // HLT: fetch + execute cycle identical, then idle forever
                                hlt_seen = 1;
                                j0 = 0;
                                while (j0 < cr && env_r.trace[fr + j0][32] !== 1'b0) j0 = j0 + 1;
                                for (j = 0; j <= j0 && j < cd; j = j + 1) begin
                                    samples = samples + 1;
                                    if (env_r.trace[fr + j] !== env_d.trace[fd + j]) err("HLT fetch/exec", s * 10000 + e, j);
                                end
                                if (cd <= j0) err("HLT fetch/exec length", s * 10000 + e, cd);
                                for (c = fd + j0 + 1; c <= seg_end[s] && c < nc; c = c + 1) begin
                                    samples = samples + 1;
                                    if (env_d.trace[c][32] !== 1'b0 || env_d.trace[c][15:0] !== 16'bz) err("after HLT", c, 0);
                                end
                            end
                        end
                    end
                end
            end
        end
    endtask

    task run(input integer n); repeat (n) @(negedge clk); endtask
    task do_reset(input integer len, input [1:0] np, input pulse);
        begin
            @(negedge clk); #2;
            seg = seg + 1; pat = np; reset_n = 1'b0;
            if (pulse) begin #1.5; reset_n = 1'b1; end
            else begin repeat (len) @(negedge clk); #2; reset_n = 1'b1; end
        end
    endtask

    initial begin
        reset_n = 1'b1; pat = 2'd0; seg = 4'd0;
        #1 reset_n = 1'b0;
        repeat (3) @(negedge clk);
        #2 reset_n = 1'b1;
        run(`TB_RUN0);
        do_reset(2, 2'd1, 0);  run(`TB_RUN1);
        do_reset(1, 2'd2, 0);  run(33);
        do_reset(0, 2'd3, 1);  run(58);
        do_reset(2, 2'd1, 0);  run(171);
        do_reset(1, 2'd0, 0);  run(333);
        do_reset(0, 2'd2, 1);  run(`TB_RUN2);
        do_reset(3, 2'd3, 0);  run(`TB_RUN3);
        @(negedge clk); #6;
        check_all;
        $finish;
    end

    final begin
        $display("Hint: errors=%0d", errors);
        $display("Simulation finished at %0d ns", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
