`timescale 1ns/1ps
// =====================================================================================================================
// Testbench for the multi-cycle 16-bit CPU (TopModule) against RefModule.
//
// Every CPU (two reference variants + the DUT) gets its own private tri-state `data` net and its own behavioural
// memory / handshake model (tb_bus), fed with identical contents. A memory model only reacts to the CPU it is attached to:
//   * readM=1                 : instruction fetch / load; data = MEM[address] once inputReady is high (garbage before)
//   * readM=0 and data driven : store; MEM[address] <= data at the edge where inputReady is high (program words are ROM)
//   * inputReady              : asserted LAT(n) cycles after a transaction began (n-th transaction, LAT from a table that
//                               changes per phase: 0 = ready in the very first cycle ... up to 6 wait cycles); 0 when idle
// Compared every sample: readM, address, data (the bus net, ===), num_inst, output_port (incl. z outside WWD cycles).
// The prompt does not say whether a load has a separate write-back cycle (graded examples differ), so two reference variants
// (LWB=0 fused, LWB=1 extra WB cycle) are simulated and the DUT must match one of them over the whole run.
// After a HLT has executed address and num_inst are not compared (readM/data/output_port must stay idle).
// Not stimulated (unspecified): RWD, undefined R functions/opcodes, BGZ/BLZ on negative registers (the provided ALU compares
// unsigned), instruction fetch outside the loaded program.
// Stimulus timing: reset_n changes only at integer ns offsets {1,2,3,5,6,7,8} after a posedge; samples at +4 and +9 and
// 1ns after every reset change; bus models act at +2.5 and +9.5.
// =====================================================================================================================

module tb_bus (
    input             clk,
    input             reset_n,
    input             readM,
    input      [15:0] address,
    inout      [15:0] data,
    output reg        inputReady
);
    reg [15:0] mem  [0:65535];
    reg        wr   [0:65535];     // word has explicit content (otherwise a hash of the address is returned)
    reg        prot [0:65535];     // read-only (program) word
    reg [15:0] alog [0:8191];
    integer    nlog;
    reg        ovf;
    reg [15:0] rd_q;
    integer    cnt, tidx, ii;
    reg        ir_prev, act, rdy;

    function [15:0] defval(input [15:0] a);
        reg [15:0] x;
        begin
            x = (a ^ tb.seed) * 16'h6D2B + 16'h39F7;
            defval = x ^ (x >> 5) ^ {a[3:0], a[15:4]};
        end
    endfunction

    initial begin
        nlog = 0; ovf = 0; cnt = 0; tidx = 0; ir_prev = 0; inputReady = 0; rd_q = 0;
        for (ii = 0; ii < 65536; ii = ii + 1) begin mem[ii] = 16'h0; wr[ii] = 1'b0; prot[ii] = 1'b0; end
    end

    task wipe;
        integer k;
        begin
            if (ovf) begin
                for (k = 0; k < 65536; k = k + 1) begin wr[k] = 1'b0; prot[k] = 1'b0; end
            end else begin
                for (k = 0; k < nlog; k = k + 1) begin wr[alog[k]] = 1'b0; prot[alog[k]] = 1'b0; end
            end
            nlog = 0; ovf = 0;
        end
    endtask

    task poke(input [15:0] a, input [15:0] v, input p);
        begin
            mem[a] = v; prot[a] = p;
            if (!wr[a]) begin
                wr[a] = 1'b1;
                if (nlog < 8192) begin alog[nlog] = a; nlog = nlog + 1; end else ovf = 1'b1;
            end
        end
    endtask

    // a reset clears the handshake state (inputReady low); on release the first fetch (address 0) sees fresh memory content
    always @(negedge reset_n) begin
        inputReady = 1'b0; cnt = 0; ir_prev = 1'b0;
    end
    always @(posedge reset_n) begin
        rd_q = wr[16'h0] ? mem[16'h0] : defval(16'h0);
    end

    // data bus driver: only when the CPU requests a read
    assign data = (readM === 1'b1) ? (inputReady ? rd_q : (rd_q ^ 16'hA5C3)) : 16'bz;

    // handshake controller: evaluated 2.5ns after every posedge (the CPU's outputs of the new cycle are stable)
    always @(posedge clk) begin
        #2.5;
        if (reset_n !== 1'b1) act = 1'b0;
        else act = (readM === 1'b1) || (readM === 1'b0 && data !== 16'bz);
        if (!act) begin
            cnt = 0; rdy = 1'b0;
        end else begin
            if (ir_prev) cnt = 0;               // previous cycle delivered: this is a new transaction
            rdy = (cnt >= tb.lat_tab[tidx & 255]);
            cnt = cnt + 1;
            if (rdy) tidx = tidx + 1;
        end
        ir_prev = rdy;
        if ((^address) === 1'bx) rd_q = 16'hxxxx;
        else rd_q = wr[address] ? mem[address] : defval(address);
        inputReady = rdy;
    end

    // store commit: 0.5ns before the next posedge, from the values the CPU holds at that edge
    always @(posedge clk) begin
        #9.5;
        if (reset_n === 1'b1 && inputReady === 1'b1 && readM === 1'b0 && data !== 16'bz && (^address !== 1'bx)) begin
            if (!prot[address]) begin
                mem[address] = data;
                if (!wr[address]) begin
                    wr[address] = 1'b1;
                    if (nlog < 8192) begin alog[nlog] = address; nlog = nlog + 1; end else ovf = 1'b1;
                end
            end
        end
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;          // posedges at 5,15,25,...

    reg         reset_n;
    reg [15:0]  seed = 16'h1234;   // default-content hash seed of all memories
    integer     lat_tab [0:255];   // wait cycles of the n-th transaction (shared by all buses)

    // ------------------------------------------------------------------------------------------------ DUT and references
    tri  [15:0] dr0, dr1, dd;
    wire        rm0, rm1, rmd, ir0, ir1, ird;
    wire [15:0] ad0, ad1, add_, nu0, nu1, nud, op0, op1, opd;

    RefModule #(.LWB(0)) ref0_i (.readM(rm0), .address(ad0), .data(dr0), .inputReady(ir0), .reset_n(reset_n), .clk(clk),
                                 .num_inst(nu0), .output_port(op0));
    RefModule #(.LWB(1)) ref1_i (.readM(rm1), .address(ad1), .data(dr1), .inputReady(ir1), .reset_n(reset_n), .clk(clk),
                                 .num_inst(nu1), .output_port(op1));
    TopModule dut_i             (.readM(rmd), .address(add_), .data(dd), .inputReady(ird), .reset_n(reset_n), .clk(clk),
                                 .num_inst(nud), .output_port(opd));

    tb_bus bus0 (.clk(clk), .reset_n(reset_n), .readM(rm0), .address(ad0),  .data(dr0), .inputReady(ir0));
    tb_bus bus1 (.clk(clk), .reset_n(reset_n), .readM(rm1), .address(ad1),  .data(dr1), .inputReady(ir1));
    tb_bus busd (.clk(clk), .reset_n(reset_n), .readM(rmd), .address(add_), .data(dd),  .inputReady(ird));

    // ------------------------------------------------------------------------------------------------ comparison
    integer e0 = 0, e1 = 0, samples = 0, shown0 = 0, shown1 = 0, errors = 0;
    reg bad0, bad1;
    task check(input integer tag);
        begin
            samples = samples + 1;
            bad0 = (rm0 !== rmd) || (dr0 !== dd) || (op0 !== opd) ||
                   (!ref0_i.halted && ((ad0 !== add_) || (nu0 !== nud)));
            bad1 = (rm1 !== rmd) || (dr1 !== dd) || (op1 !== opd) ||
                   (!ref1_i.halted && ((ad1 !== add_) || (nu1 !== nud)));
            if (bad0) begin
                e0 = e0 + 1;
                if (shown0 < 3) begin
                    shown0 = shown0 + 1;
                    $display("MISMATCH(v0) t=%0t tag=%0d readM %b/%b addr %h/%h data %h/%h num %0d/%0d out %h/%h (ref/dut)",
                             $time, tag, rm0, rmd, ad0, add_, dr0, dd, nu0, nud, op0, opd);
                end
            end
            if (bad1) begin
                e1 = e1 + 1;
                if (shown1 < 3) begin
                    shown1 = shown1 + 1;
                    $display("MISMATCH(v1) t=%0t tag=%0d readM %b/%b addr %h/%h data %h/%h num %0d/%0d out %h/%h (ref/dut)",
                             $time, tag, rm1, rmd, ad1, add_, dr1, dd, nu1, nud, op1, opd);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end
    always @(reset_n) begin
        if ($time > 5) begin #1 check(3); end
    end

    // ------------------------------------------------------------------------------------------------ helpers
    task cyc(input integer n);
        begin repeat (n) @(posedge clk); end
    endtask

    localparam [3:0] K_BNE = 4'd0, K_BEQ = 4'd1, K_BGZ = 4'd2, K_BLZ = 4'd3, K_ADI = 4'd4, K_ORI = 4'd5, K_LHI = 4'd6,
                     K_LWD = 4'd7, K_SWD = 4'd8, K_JMP = 4'd9, K_JAL = 4'd10;
    localparam [5:0] F_ADD = 6'd0, F_SUB = 6'd1, F_AND = 6'd2, F_ORR = 6'd3, F_NOT = 6'd4, F_TCP = 6'd5, F_SHL = 6'd6,
                     F_SHR = 6'd7, F_JPR = 6'd25, F_JRL = 6'd26, F_WWD = 6'd28, F_HLT = 6'd29, F_ENI = 6'd30, F_DSI = 6'd31;

    function [15:0] eR(input [1:0] rs, input [1:0] rt, input [1:0] rd, input [5:0] f);
        eR = {4'd15, rs, rt, rd, f};
    endfunction
    function [15:0] eI(input [3:0] op, input [1:0] rs, input [1:0] rt, input [7:0] imm);
        eI = {op, rs, rt, imm};
    endfunction
    function [15:0] eJ(input [3:0] op, input [11:0] t);
        eJ = {op, t};
    endfunction
    // two-word constant load: word 1 / word 2
    function [15:0] ldc1(input [1:0] r, input [15:0] v);
        ldc1 = v[7] ? eI(K_LHI, 2'd0, r, v[15:8] + 8'd1) : eI(K_LHI, 2'd0, r, v[15:8]);
    endfunction
    function [15:0] ldc2(input [1:0] r, input [15:0] v);
        ldc2 = v[7] ? eI(K_ADI, r, r, v[7:0]) : eI(K_ORI, r, r, v[7:0]);
    endfunction

    // ---- program image
    reg [15:0] pm [0:1023];
    integer    plen;
    reg [15:0] xa [0:63];
    reg [15:0] xv [0:63];
    integer    nx;
    task pclr;  begin plen = 0; nx = 0; end endtask
    task emit(input [15:0] w); begin pm[plen] = w; plen = plen + 1; end endtask
    task xplace(input [15:0] a, input [15:0] w); begin xa[nx] = a; xv[nx] = w; nx = nx + 1; end endtask
    task ldc(input [1:0] r, input [15:0] v); begin emit(ldc1(r, v)); emit(ldc2(r, v)); end endtask
    task wwd(input [1:0] r);  begin emit(eR(r, $urandom, $urandom, F_WWD)); end endtask
    task nopx;                begin emit(eR($urandom, $urandom, $urandom, (($urandom % 2) ? F_ENI : F_DSI))); end endtask
    task br(input [3:0] op, input [1:0] rs, input [1:0] rt, input integer off);
        begin emit(eI(op, rs, rt, off[7:0])); end
    endtask
    task jr(input [1:0] rs);  begin emit(eR(rs, $urandom, $urandom, F_JPR)); end endtask
    task hlt;                 begin emit(eR($urandom, $urandom, $urandom, F_HLT)); end endtask

    // data words that are explicitly initialised (writable)
    reg [15:0] da [0:63];
    reg [15:0] dv [0:63];
    integer    nd;
    task dclr; begin nd = 0; end endtask
    task dset(input [15:0] a, input [15:0] v); begin da[nd] = a; dv[nd] = v; nd = nd + 1; end endtask

    task load_prog;
        integer k;
        begin
            bus0.wipe; bus1.wipe; busd.wipe;
            for (k = 0; k < plen; k = k + 1) begin
                bus0.poke(k, pm[k], 1'b1); bus1.poke(k, pm[k], 1'b1); busd.poke(k, pm[k], 1'b1);
            end
            for (k = 0; k < nx; k = k + 1) begin
                bus0.poke(xa[k], xv[k], 1'b1); bus1.poke(xa[k], xv[k], 1'b1); busd.poke(xa[k], xv[k], 1'b1);
            end
            for (k = 0; k < nd; k = k + 1) begin
                bus0.poke(da[k], dv[k], 1'b0); bus1.poke(da[k], dv[k], 1'b0); busd.poke(da[k], dv[k], 1'b0);
            end
        end
    endtask

    // ---- memory handshake latency tables
    task set_lat(input integer m);
        integer k;
        begin
            for (k = 0; k < 256; k = k + 1) begin
                case (m)
                    0: lat_tab[k] = 0;
                    1: lat_tab[k] = 1;
                    2: lat_tab[k] = 2;
                    3: lat_tab[k] = $urandom % 4;
                    4: lat_tab[k] = $urandom % 7;
                    5: lat_tab[k] = (k % 2) ? 3 : 0;
                    6: lat_tab[k] = (($urandom % 10) < 7) ? 0 : (1 + $urandom % 5);
                    default: lat_tab[k] = 4;
                endcase
            end
        end
    endtask

    // ---- reset control: assert async at posedge+a (a in {1,2,3,5,6,7,8}), optionally load the next program at that
    //      instant, hold for ~hold ns, release at an offset that is not 0/4/9 mod 10
    task restart(input integer a, input integer hold, input integer doload);
        integer hh, m;
        begin
            hh = hold;
            if (hh < 2) hh = 2;
            m = (a + hh) % 10;
            while (m == 0 || m == 4 || m == 9) begin hh = hh + 1; m = (a + hh) % 10; end
            @(posedge clk); #(a) reset_n = 1'b0;
            if (doload) load_prog;
            #(hh) reset_n = 1'b1;
        end
    endtask
    function integer roff(input integer dummy);
        integer r;
        begin
            r = $urandom % 7;
            case (r) 0: roff = 1; 1: roff = 2; 2: roff = 3; 3: roff = 5; 4: roff = 6; 5: roff = 7; default: roff = 8; endcase
        end
    endfunction
    function integer rhold(input integer dummy);
        integer r;
        begin
            r = $urandom % 10;
            case (r) 0: rhold = 2; 1: rhold = 3; 2: rhold = 6; 3: rhold = 11; 4: rhold = 14; 5: rhold = 17;
                     6: rhold = 23; 7: rhold = 28; 8: rhold = 35; default: rhold = 48; endcase
        end
    endfunction

    // run until the reference reaches `tpc` (end loop of a directed program) or the cycle cap, then a few more cycles
    task run_to(input integer tpc, input integer cap, input integer extra);
        integer n;
        begin
            n = 0;
            while (!(ref0_i.PC === tpc[15:0] && ref0_i.state === 3'd1) && n < cap) begin @(posedge clk); n = n + 1; end
            cyc(extra);
        end
    endtask

    // directed program runner: program is in pm[], reset is low-or-just-restarted
    task run_directed(input integer lmodes_mask, input integer extra_after);
        integer m, tail;
        begin
            tail = plen - 1;                      // last word is the closing `JMP self`
            for (m = 0; m < 8; m = m + 1) begin
                if (lmodes_mask[m]) begin
                    set_lat(m);
                    restart(roff(0), rhold(0), 1);
                    run_to(tail, 60 * plen + 200, extra_after);
                end
            end
        end
    endtask
    task close_loop; begin emit(eJ(K_JMP, plen)); end endtask

    // ================================================================================================ directed programs
    reg [15:0] va [0:31];
    reg [15:0] vb [0:31];
    integer p, f, q, v, base, i2;
    reg [7:0] imms [0:15];
    reg [15:0] bases [0:7];

    task prog_alu;
        begin
            pclr; dclr;
            va[0] = 16'h0000; vb[0] = 16'h0000;   va[1] = 16'h0001; vb[1] = 16'h0001;
            va[2] = 16'h0001; vb[2] = 16'h0000;   va[3] = 16'h0000; vb[3] = 16'h0001;
            va[4] = 16'hFFFF; vb[4] = 16'h0001;   va[5] = 16'hFFFF; vb[5] = 16'hFFFF;
            va[6] = 16'h7FFF; vb[6] = 16'h0001;   va[7] = 16'h8000; vb[7] = 16'h0001;
            va[8] = 16'h8000; vb[8] = 16'hFFFF;   va[9] = 16'h8000; vb[9] = 16'h8000;
            va[10] = 16'h1234; vb[10] = 16'hABCD; va[11] = 16'h00FF; vb[11] = 16'hFF00;
            va[12] = 16'h5555; vb[12] = 16'hAAAA; va[13] = 16'h0001; vb[13] = 16'h8000;
            va[14] = 16'hFFFE; vb[14] = 16'h0002; va[15] = 16'h4000; vb[15] = 16'h4000;
            va[16] = 16'hC001; vb[16] = 16'h7FFE; va[17] = 16'hF0F0; vb[17] = 16'h0F0F;
            for (p = 0; p < 18; p = p + 1) begin
                ldc(0, va[p]); ldc(1, vb[p]);
                for (f = 0; f < 8; f = f + 1) begin
                    case ((f + p) % 6)
                        0: begin emit(eR(0, 1, 2, f)); wwd(2); end
                        1: begin emit(eR(1, 0, 3, f)); wwd(3); end
                        2: begin emit(eR(0, 0, 2, f)); wwd(2); end
                        3: begin emit(eR(1, 1, 3, f)); wwd(3); end
                        4: begin emit(eR(0, 1, 0, f)); wwd(0); end     // rd == rs
                        default: begin emit(eR(0, 1, 1, f)); wwd(1); end // rd == rt
                    endcase
                end
                wwd(0); wwd(1); wwd(2); wwd(3);
            end
            close_loop;
        end
    endtask

    task prog_imm;
        begin
            pclr; dclr;
            imms[0] = 8'h00; imms[1] = 8'h01; imms[2] = 8'h1C; imms[3] = 8'h5C; imms[4] = 8'h7F; imms[5] = 8'h80;
            imms[6] = 8'h9C; imms[7] = 8'hDC; imms[8] = 8'hFF; imms[9] = 8'hAA; imms[10] = 8'h55; imms[11] = 8'hFE;
            bases[0] = 16'h0000; bases[1] = 16'h00F0; bases[2] = 16'h8001; bases[3] = 16'hFFFF; bases[4] = 16'h1234;
            bases[5] = 16'h7FFF;
            for (p = 0; p < 6; p = p + 1) begin
                ldc(0, bases[p]);
                for (q = 0; q < 12; q = q + 1) begin
                    emit(eI(K_ADI, 2'd0, 2'd1, imms[q])); wwd(1);
                    emit(eI(K_ORI, 2'd0, 2'd2, imms[q])); wwd(2);
                    emit(eI(K_LHI, 2'd0, 2'd3, imms[q])); wwd(3);
                    if (q % 3 == 0) begin emit(eI(K_ADI, 2'd1, 2'd1, imms[q])); wwd(1); end   // rt == rs
                    if (q % 4 == 1) begin emit(eI(K_ORI, 2'd2, 2'd2, imms[q])); wwd(2); end
                    if (q % 5 == 2) begin emit(eI(K_LHI, 2'd1, 2'd0, imms[q])); wwd(0); ldc(0, bases[p]); end
                end
            end
            close_loop;
        end
    endtask

    task prog_mem;
        begin
            pclr; dclr;
            dset(16'h2000 + 16'd40, 16'hCAFE); dset(16'h2000 + 16'd41, 16'h8000); dset(16'h0300, 16'hFFFF); dset(16'h7FFF, 16'h0001);
            ldc(0, 16'h2000);
            ldc(1, 16'h1111); emit(eI(K_SWD, 2'd0, 2'd1, 8'd0));
            ldc(2, 16'h2222); emit(eI(K_SWD, 2'd0, 2'd2, 8'd1));
            ldc(3, 16'hFFFF); emit(eI(K_SWD, 2'd0, 2'd3, 8'd127)); emit(eI(K_SWD, 2'd0, 2'd3, 8'h80)); emit(eI(K_SWD, 2'd0, 2'd1, 8'hFF));
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0));   wwd(1);
            emit(eI(K_LWD, 2'd0, 2'd2, 8'd1));   wwd(2);
            emit(eI(K_LWD, 2'd0, 2'd3, 8'd127)); wwd(3);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'h80));  wwd(1);
            emit(eI(K_LWD, 2'd0, 2'd2, 8'hFF));  wwd(2);
            emit(eI(K_LWD, 2'd0, 2'd3, 8'd40));  wwd(3);          // preset data
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd41));  wwd(1);
            emit(eI(K_LWD, 2'd0, 2'd2, 8'd5));   wwd(2);          // never written: hash content
            emit(eI(K_LWD, 2'd0, 2'd3, 8'hFB));  wwd(3);
            // rt == rs
            emit(eI(K_LWD, 2'd0, 2'd0, 8'd0));   wwd(0);
            // load-use dependencies
            ldc(0, 16'h2000);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); emit(eR(1, 1, 2, F_ADD)); wwd(2);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd1)); emit(eR(1, 2, 3, F_SUB)); wwd(3);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); emit(eI(K_SWD, 2'd0, 2'd1, 8'd9)); emit(eI(K_LWD, 2'd0, 2'd2, 8'd9)); wwd(2);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); emit(eI(K_LWD, 2'd0, 2'd2, 8'd1)); emit(eI(K_LWD, 2'd0, 2'd3, 8'd127)); wwd(1); wwd(2); wwd(3);
            // back-to-back stores then loads
            for (p = 0; p < 8; p = p + 1) begin
                emit(eI(K_ADI, 2'd1, 2'd1, 8'd3)); emit(eI(K_SWD, 2'd0, 2'd1, 8'd16 + p));
            end
            for (p = 0; p < 8; p = p + 1) begin
                emit(eI(K_LWD, 2'd0, 2'd2, 8'd16 + p)); wwd(2);
            end
            // address arithmetic wrap and special regions
            ldc(0, 16'hFFFF);
            emit(eI(K_SWD, 2'd0, 2'd1, 8'd3));                    // address 0x0002 : program ROM, store ignored by memory
            emit(eI(K_LWD, 2'd0, 2'd2, 8'd3)); wwd(2);            // reads program word
            emit(eI(K_LWD, 2'd0, 2'd3, 8'd0)); wwd(3);            // address 0xFFFF
            emit(eI(K_SWD, 2'd0, 2'd2, 8'd0));                    // store to 0xFFFF
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); wwd(1);
            ldc(0, 16'h8000);
            emit(eI(K_SWD, 2'd0, 2'd2, 8'h80)); emit(eI(K_LWD, 2'd0, 2'd3, 8'h80)); wwd(3);   // 0x7F80
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); wwd(1);
            ldc(0, 16'h7FFF);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); wwd(1);            // preset 0x7FFF
            emit(eI(K_LWD, 2'd0, 2'd2, 8'd1)); wwd(2);            // 0x8000
            emit(eI(K_SWD, 2'd0, 2'd1, 8'd1)); emit(eI(K_LWD, 2'd0, 2'd3, 8'd1)); wwd(3);
            ldc(0, 16'h0300);
            emit(eI(K_LWD, 2'd0, 2'd1, 8'd0)); wwd(1);
            // SWD with rt == rs (store the address itself)
            emit(eI(K_SWD, 2'd0, 2'd0, 8'd2)); emit(eI(K_LWD, 2'd0, 2'd2, 8'd2)); wwd(2);
            // store the value of a register just loaded, use loaded value as next base address
            ldc(0, 16'h2100); ldc(1, 16'h2105);
            emit(eI(K_SWD, 2'd0, 2'd1, 8'd0)); emit(eI(K_LWD, 2'd0, 2'd2, 8'd0)); emit(eI(K_SWD, 2'd2, 2'd0, 8'd0));
            emit(eI(K_LWD, 2'd1, 2'd3, 8'd0)); wwd(3);
            close_loop;
        end
    endtask

    task prog_br;
        begin
            pclr; dclr;
            ldc(0, 16'd5); ldc(1, 16'd5); ldc(2, 16'd7);
            // BEQ taken / not taken, BNE taken / not taken (forward skips)
            br(K_BEQ, 0, 1, 3); wwd(0); wwd(0); wwd(1);
            br(K_BEQ, 0, 2, 3); wwd(0); wwd(2); wwd(1);
            br(K_BNE, 0, 2, 3); wwd(0); wwd(0); wwd(2);
            br(K_BNE, 0, 1, 3); wwd(0); wwd(2); wwd(1);
            br(K_BEQ, 2, 2, 2); wwd(2); wwd(1);                 // rs == rt same reg
            br(K_BNE, 2, 2, 2); wwd(2); wwd(1);
            br(K_BEQ, 0, 1, 1); wwd(0);                          // taken offset +1 == fall through
            br(K_BNE, 0, 2, 1); wwd(2);
            // negative operands for BEQ/BNE (compared with SUB)
            ldc(3, 16'h8000); ldc(1, 16'h8000);
            br(K_BEQ, 3, 1, 3); wwd(0); wwd(0); wwd(3);
            ldc(1, 16'h7FFF);
            br(K_BNE, 3, 1, 3); wwd(0); wwd(0); wwd(3);
            ldc(1, 16'h0000); ldc(2, 16'h0000);
            // BGZ / BLZ on non-negative values: zero, small positive, large positive (0x7FFF)
            br(K_BGZ, 1, 0, 3); wwd(1); wwd(1); wwd(0);        // r1 = 0: not taken
            br(K_BLZ, 1, 0, 3); wwd(1); wwd(1); wwd(0);        // not taken
            ldc(1, 16'd1);
            br(K_BGZ, 1, 3, 3); wwd(1); wwd(1); wwd(0);        // taken
            br(K_BLZ, 1, 2, 3); wwd(1); wwd(1); wwd(0);        // not taken
            ldc(2, 16'h7FFF);
            br(K_BGZ, 2, 1, 3); wwd(1); wwd(1); wwd(0);        // taken
            br(K_BLZ, 2, 0, 3); wwd(1); wwd(1); wwd(0);        // not taken
            ldc(2, 16'h0100);
            br(K_BGZ, 2, 1, 3); wwd(1); wwd(1); wwd(0);        // taken
            // backward branches: counting loops
            ldc(3, 16'd4); ldc(0, 16'd0);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF)); wwd(3); br(K_BNE, 3, 0, -2);           // loop until r3 == 0
            ldc(3, 16'd3);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF)); wwd(3); br(K_BGZ, 3, 1, -2);           // loop while r3 > 0
            ldc(3, 16'd3); ldc(1, 16'd0);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF)); emit(eI(K_ADI, 2'd1, 2'd1, 8'd2)); wwd(1); br(K_BNE, 3, 0, -3);
            ldc(3, 16'd2); ldc(1, 16'd1);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF)); br(K_BEQ, 3, 1, 2); br(K_BEQ, 0, 0, -2); wwd(3);  // forward + backward mix
            // long forward branch +127 and long backward branch -128 / -127
            ldc(0, 16'd0);
            br(K_BEQ, 0, 0, 127);
            for (p = 0; p < 126; p = p + 1) nopx;
            wwd(0);
            ldc(3, 16'd3);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF));                     // loop head at address T
            for (p = 0; p < 126; p = p + 1) nopx;
            wwd(3);
            br(K_BNE, 3, 0, -128);                                  // from T+128 back to T
            ldc(3, 16'd2);
            emit(eI(K_ADI, 2'd3, 2'd3, 8'hFF));
            for (p = 0; p < 125; p = p + 1) nopx;
            wwd(3);
            br(K_BNE, 3, 0, -127);                                  // from T+127 back to T
            wwd(3);
            close_loop;
        end
    endtask

    task prog_jmp;
        integer pj, ret1;
        begin
            pclr; dclr;
            // JMP forward over two words, then a JMP backward loop
            emit(eJ(K_JMP, plen + 3)); wwd(0); wwd(0); wwd(1);
            ldc(0, 16'd0); ldc(1, 16'd3);
            emit(eI(K_ADI, 2'd0, 2'd0, 8'd1)); wwd(0);                // head
            emit(eI(K_ADI, 2'd1, 2'd1, 8'hFF));
            br(K_BEQ, 1, 2, 2);                                       // r2 == 0 ?  (r1 == r2 -> exit loop)
            emit(eJ(K_JMP, plen - 4));                                // back to head
            wwd(1);
            // JAL / return via JPR r3
            pj = plen;
            emit(eJ(K_JAL, pj + 2)); emit(eJ(K_JMP, pj + 5)); wwd(3); emit(eI(K_ADI, 2'd2, 2'd2, 8'd1)); jr(3);
            wwd(2); wwd(3);
            // second JAL from another place (R3 changes)
            pj = plen;
            emit(eJ(K_JAL, pj + 2)); emit(eJ(K_JMP, pj + 5)); wwd(3); emit(eI(K_ADI, 2'd2, 2'd2, 8'd1)); jr(3);
            wwd(2); wwd(3);
            // JRL rs=1 rd=2: call through a register
            pj = plen;
            ldc(1, pj + 4); emit(eR(1, $urandom, 2, F_JRL)); emit(eJ(K_JMP, pj + 7)); wwd(2); emit(eI(K_ADI, 2'd0, 2'd0, 8'd1)); jr(2);
            wwd(0);
            // JRL with rd == rs, rd = r0 and r3
            pj = plen;
            ldc(1, pj + 4); emit(eR(1, $urandom, 1, F_JRL)); emit(eJ(K_JMP, pj + 7)); wwd(1); emit(eI(K_ADI, 2'd0, 2'd0, 8'd1)); jr(1);
            wwd(1);
            pj = plen;
            ldc(2, pj + 4); emit(eR(2, $urandom, 0, F_JRL)); emit(eJ(K_JMP, pj + 7)); wwd(0); emit(eI(K_ADI, 2'd1, 2'd1, 8'd1)); jr(0);
            wwd(0);
            pj = plen;
            ldc(0, pj + 4); emit(eR(0, $urandom, 3, F_JRL)); emit(eJ(K_JMP, pj + 7)); wwd(3); emit(eI(K_ADI, 2'd1, 2'd1, 8'd1)); jr(3);
            wwd(3);
            // plain JPR through each register, skipping words
            for (p = 0; p < 4; p = p + 1) begin
                pj = plen;
                ldc(p, pj + 5); jr(p); wwd(0); wwd(1); wwd(p);
            end
            // JAL to the next word and back-to-back jumps
            emit(eJ(K_JAL, plen + 1)); wwd(3);
            emit(eJ(K_JMP, plen + 1)); emit(eJ(K_JMP, plen + 1)); wwd(0);
            // call into page 1 (0x1000...): JMP/JAL keep PC[15:12]
            ret1 = plen + 3;
            ldc(0, 16'h1000); jr(0);
            xplace(16'h1000, eI(K_ADI, 2'd1, 2'd1, 8'd7));
            xplace(16'h1001, eR(1, 0, 0, F_WWD));
            xplace(16'h1002, eJ(K_JAL, 12'h006));                       // -> 0x1006, R3 = 0x1003
            xplace(16'h1003, eJ(K_JMP, 12'h008));                       // -> 0x1008
            xplace(16'h1004, eR(0, 0, 0, F_WWD));
            xplace(16'h1005, eR(0, 0, 0, F_WWD));
            xplace(16'h1006, eR(3, 1, 2, F_WWD));
            xplace(16'h1007, eR(3, 0, 0, F_JPR));                       // return to 0x1003
            xplace(16'h1008, ldc1(0, ret1));
            xplace(16'h1009, ldc2(0, ret1));
            xplace(16'h100A, eR(0, 0, 0, F_JPR));                       // back to page 0
            wwd(1); wwd(3);
            close_loop;
        end
    endtask

    task prog_halt(input integer variant);
        begin
            pclr; dclr;
            case (variant)
                0: begin
                    ldc(0, 16'd5); wwd(0); nopx; nopx; emit(eI(K_ADI, 2'd0, 2'd1, 8'd3)); wwd(1);
                    hlt; wwd(0); wwd(1); emit(eI(K_ADI, 2'd0, 2'd0, 8'd1)); wwd(0); emit(eJ(K_JMP, 0));
                end
                1: begin
                    hlt; wwd(0); emit(eJ(K_JMP, 0));                       // HLT as first instruction
                end
                2: begin
                    ldc(0, 16'h2000); ldc(1, 16'h4321); emit(eI(K_SWD, 2'd0, 2'd1, 8'd0)); emit(eI(K_LWD, 2'd0, 2'd2, 8'd0)); wwd(2);
                    br(K_BEQ, 1, 1, 2); wwd(1); hlt; wwd(2); emit(eJ(K_JMP, 0));
                end
                default: begin
                    ldc(0, 16'd1); emit(eR(0, 0, 1, F_ADD)); wwd(1);
                    emit(eI(K_LWD, 2'd0, 2'd2, 8'd0)); hlt; emit(eI(K_ADI, 2'd0, 2'd0, 8'd9)); wwd(0); emit(eJ(K_JMP, 0));
                end
            endcase
        end
    endtask

    task prog_wrap(input integer variant);
        begin
            pclr; dclr;
            if (variant == 0) begin
                // jump to 0xFFFE; PC wraps 0xFFFF -> 0x0000 and the program starts again
                ldc(0, 16'hFFFE); jr(0); wwd(1); wwd(2);
                xplace(16'hFFFE, eI(K_ADI, 2'd1, 2'd1, 8'd1));
                xplace(16'hFFFF, eR(1, 0, 0, F_WWD));
            end else if (variant == 1) begin
                // backward branch from address 1 by -2 lands on 0xFFFF; PC+1 wraps to 0
                wwd(2); br(K_BEQ, 0, 0, -2); wwd(3); wwd(3);
                xplace(16'hFFFF, eI(K_ADI, 2'd2, 2'd2, 8'd1));
            end else begin
                // JAL / JRL executed at 0xFFFF: return address wraps to 0
                ldc(0, 16'hFFFF); ldc(1, 16'd6); jr(0); nopx; wwd(2); wwd(3); emit(eJ(K_JMP, 0));
                xplace(16'hFFFF, eR(1, 0, 2, F_JRL));       // jumps to 6, R2 = PC+1 = 0 (wrapped)
            end
        end
    endtask

    // ================================================================================================ random programs
    integer ukind [0:255];
    integer ustart[0:255];
    integer ulen  [0:255];
    integer uaux  [0:255];
    integer nu, tot, tlen, ui, kk, jj, off, cut, allow_hlt, br_addr, t_unit;
    reg [7:0] rimm8;

    function [7:0] rimm(input integer dummy);
        integer r;
        begin
            r = $urandom % 20;
            if (r < 9) rimm = $urandom;
            else if (r < 11) rimm = 8'h1C | ({6'b0, 2'($urandom)} << 6);
            else if (r == 11) rimm = 8'h00;
            else if (r == 12) rimm = 8'h01;
            else if (r == 13) rimm = 8'hFF;
            else if (r == 14) rimm = 8'h80;
            else if (r == 15) rimm = 8'h7F;
            else rimm = $urandom % 8;
        end
    endfunction

    function integer pick_target(input integer i, input integer avoid_self);
        integer j, r;
        begin
            r = $urandom % 100;
            if (r < 65 && i < nu) j = i + 1 + ($urandom % (nu - i));        // forward (may be the end sentinel)
            else j = $urandom % (nu + 1);
            if (avoid_self && j == i) j = (i < nu) ? i + 1 : 0;
            pick_target = j;
        end
    endfunction

    task gen_random(input integer allow_h);
        integer k, r, n, o, rb, r1, r2, r3;
        begin
            pclr; dclr;
            nu = 0; tot = 0;
            tlen = 30 + ($urandom % 85);
            while (tot < tlen) begin
                r = $urandom % 100;
                if      (r < 24) begin kk = 0; n = 1; end            // R-type ALU
                else if (r < 40) begin kk = 1; n = 1; end            // ADI/ORI/LHI
                else if (r < 52) begin kk = 2; n = 1; end            // WWD
                else if (r < 55) begin kk = 3; n = 1; end            // ENI/DSI
                else if (r < 60) begin kk = 4; n = 1; end            // wild LWD/SWD
                else if (r < 69) begin kk = 5; n = 2 + ($urandom % 3); end   // base load + 1..3 memory ops
                else if (r < 78) begin kk = 6; n = 1; end            // BNE/BEQ
                else if (r < 83) begin kk = 7; n = 2; end            // LHI + BGZ/BLZ
                else if (r < 88) begin kk = 8; n = 1; end            // JMP/JAL
                else if (r < 92) begin kk = 9; n = 3; end            // LHI/ADI/JPR|JRL
                else if (r < 93 && allow_h && ($urandom % 3 == 0)) begin kk = 10; n = 1; end
                else begin kk = 0; n = 1; end
                ukind[nu] = kk; ulen[nu] = n; ustart[nu] = tot; uaux[nu] = $urandom;
                tot = tot + n; nu = nu + 1;
            end
            ustart[nu] = tot;                                          // sentinel (JMP 0)
            for (ui = 0; ui < nu; ui = ui + 1) begin
                r1 = $urandom % 4; r2 = $urandom % 4; r3 = $urandom % 4;
                case (ukind[ui])
                    0: emit(eR(r1, r2, r3, $urandom % 8));
                    1: begin
                           r = $urandom % 3;
                           emit(eI((r == 0) ? K_ADI : (r == 1) ? K_ORI : K_LHI, r1, r2, rimm(0)));
                       end
                    2: wwd(r1);
                    3: nopx;
                    4: emit(eI(($urandom % 2) ? K_LWD : K_SWD, r1, r2, rimm(0)));
                    5: begin
                           rb = r1;
                           case ($urandom % 6)
                               0: v = 16'h20; 1: v = 16'h21; 2: v = 16'h7F; 3: v = 16'h80; 4: v = 16'hFF; default: v = 16'h40;
                           endcase
                           emit(eI(K_LHI, 2'd0, rb, v[7:0]));
                           for (k = 1; k < ulen[ui]; k = k + 1)
                               emit(eI(($urandom % 2) ? K_LWD : K_SWD, rb, $urandom % 4,
                                       (($urandom % 4) != 0) ? ($urandom % 8) - 4 : rimm(0)));
                       end
                    6: begin
                           jj = pick_target(ui, 0);
                           off = ustart[jj] - ustart[ui];
                           if (off == 0) off = ustart[ui + 1] - ustart[ui];
                           emit(eI(($urandom % 2) ? K_BNE : K_BEQ, r1, ($urandom % 4 == 0) ? r1 : r2, off[7:0]));
                       end
                    7: begin
                           jj = pick_target(ui, 0);
                           off = ustart[jj] - (ustart[ui] + 1);
                           if (off == 0) off = 1;
                           emit(eI(K_LHI, 2'd0, r1, (($urandom % 3) == 0) ? 8'h00 : ($urandom % 128)));
                           emit(eI(($urandom % 2) ? K_BGZ : K_BLZ, r1, r2, off[7:0]));
                       end
                    8: begin
                           jj = pick_target(ui, 1);
                           emit(eJ(($urandom % 2) ? K_JMP : K_JAL, ustart[jj]));
                       end
                    9: begin
                           jj = pick_target(ui, 1);
                           emit(eI(K_LHI, 2'd0, r1, 8'h00));
                           emit(eI(K_ADI, r1, r1, ustart[jj]));
                           emit(eR(r1, r2, r3, ($urandom % 2) ? F_JPR : F_JRL));
                       end
                    default: hlt;
                endcase
            end
            emit(eJ(K_JMP, 12'd0));
        end
    endtask

    // ================================================================================================ main stimulus
    integer iter, mode, rl, hold_hlt;
    initial begin
        reset_n = 1'b0;
        #1;
        seed = 16'h1234;
        set_lat(0);
        prog_alu;
        load_prog;
        cyc(3); #1 reset_n = 1'b1;
        run_to(plen - 1, 60 * plen + 200, 30);

        // ---- directed programs under several memory-latency settings (each starts with an async restart + program load)
        set_lat(2); seed = 16'h0A0A; prog_alu;      run_directed(8'b01001000, 10);
        seed = 16'h5151; prog_imm;                  run_directed(8'b00001101, 10);
        seed = 16'h77AB; prog_mem;                  run_directed(8'b11111111, 10);
        seed = 16'h0101; prog_br;                   run_directed(8'b01101001, 10);
        seed = 16'h0202; prog_jmp;                  run_directed(8'b11111001, 10);
        // HLT programs: stay halted for a while with different latencies, then restart
        for (q = 0; q < 4; q = q + 1) begin
            seed = 16'h0300 + q;
            prog_halt(q);
            for (i2 = 0; i2 < 3; i2 = i2 + 1) begin
                set_lat((i2 == 0) ? 0 : (i2 == 1) ? 3 : 7);
                restart(roff(0), rhold(0), 1);
                cyc(40 + 5 * i2);
            end
        end
        // PC wrap-around programs
        for (q = 0; q < 3; q = q + 1) begin
            seed = 16'h0400 + q;
            prog_wrap(q);
            for (i2 = 0; i2 < 2; i2 = i2 + 1) begin
                set_lat(i2 ? 4 : 0);
                restart(roff(0), rhold(0), 1);
                cyc(250);
            end
        end
        // directed reset scenarios on one program: reset at every offset within the cycle, in every pipeline state
        seed = 16'h0777; prog_mem; set_lat(3);
        restart(roff(0), rhold(0), 1);
        for (q = 0; q < 70; q = q + 1) begin
            cyc(1 + (q % 17) + ((q / 17) * 5));
            restart(1 + (q % 3) * 2 + ((q % 5 == 0) ? 1 : 0), 2 + (q % 13), (q % 4 == 0));
        end
        cyc(100);
        seed = 16'h0888; prog_jmp; set_lat(6);
        restart(roff(0), rhold(0), 1);
        for (q = 0; q < 50; q = q + 1) begin
            cyc(3 + (q * 7) % 29);
            restart(roff(0), rhold(0), (q % 3 == 0));
        end
        cyc(50);

        // reset sweeps: async reset after every possible number of cycles of a program (memory ops with slow memory, WWD-dense code)
        seed = 16'h0999; prog_mem; set_lat(7);
        restart(roff(0), rhold(0), 1);
        for (q = 0; q < 130; q = q + 1) begin
            cyc(q);
            restart(roff(0), rhold(0), 0);
        end
        seed = 16'h0998; prog_alu; set_lat(0);
        restart(roff(0), rhold(0), 1);
        for (q = 0; q < 90; q = q + 1) begin
            cyc(q);
            restart(roff(0), rhold(0), 0);
        end
        cyc(40);

        // ---- random programs, random latencies, asynchronous resets at random times
        for (iter = 0; iter < 80; iter = iter + 1) begin
            seed = $urandom;
            allow_hlt = ($urandom % 4 == 0);
            gen_random(allow_hlt);
            set_lat(iter % 8);
            restart(roff(0), rhold(0), 1);
            rl = 450 + ($urandom % 900);
            cyc(rl);
            // sometimes restart the same program (memory keeps its stores) a few times at random points
            if ($urandom % 3 == 0) begin
                restart(roff(0), rhold(0), 0);
                set_lat(($urandom % 8));
                cyc(100 + ($urandom % 300));
            end
        end
        // final: let the last program run to the end of the test with fast memory
        set_lat(0);
        restart(2, 12, 0);
        cyc(300);
        #3;
        $finish;
    end

    final begin
        errors = (e0 < e1) ? e0 : e1;
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin #400000000; $display("TIMEOUT"); $finish; end
endmodule
