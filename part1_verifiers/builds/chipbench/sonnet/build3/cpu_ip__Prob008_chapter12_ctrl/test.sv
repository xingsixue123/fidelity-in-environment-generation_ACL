`timescale 1ns/1ps
// Testbench: chapter-12 pipeline controller (combinational).
// Exhaustive over {rst, 4 stall requests} x all listed exception types (+ zero + unlisted non-zero),
// plus random cp0_epc_i. new_pc is NOT compared where the prompt leaves it open:
//   - while a stall request is active without exception/reset
//   - for non-zero exception types that are not listed (flush/stall are still compared)
module tb;
    reg         rst, s_if, s_id, s_ex, s_mem;
    reg  [31:0] exc, epc;
    wire [31:0] r_pc, d_pc;
    wire        r_flush, d_flush;
    wire [5:0]  r_stall, d_stall;

    RefModule ref_i (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(s_if), .stallreq_from_id(s_id),
                     .stallreq_from_ex(s_ex), .stallreq_from_mem(s_mem), .new_pc(r_pc), .flush(r_flush), .stall(r_stall));
    TopModule dut_i (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(s_if), .stallreq_from_id(s_id),
                     .stallreq_from_ex(s_ex), .stallreq_from_mem(s_mem), .new_pc(d_pc), .flush(d_flush), .stall(d_stall));

    wire listed = (exc == 32'h1) || (exc == 32'h8) || (exc == 32'ha) || (exc == 32'hd) || (exc == 32'hc) || (exc == 32'he);
    wire any_stall = s_if | s_id | s_ex | s_mem;
    wire pc_defined = rst || (exc != 0 ? listed : !any_stall);

    integer errors = 0, samples = 0;
    reg chk = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ({r_flush, r_stall} !== {d_flush, d_stall} || (pc_defined && r_pc !== d_pc)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b exp(pc,flush,stall)=%h,%b,%b got=%h,%b,%b",
                                 $time, rst, exc, epc, s_if, s_id, s_ex, s_mem, r_pc, r_flush, r_stall, d_pc, d_flush, d_stall);
                end
            end
        end
    end

    reg [31:0] etab [0:15];
    integer i, j;
    initial begin
        etab[0] = 0;  etab[1] = 1;  etab[2] = 8;  etab[3] = 32'ha; etab[4] = 32'hd; etab[5] = 32'hc; etab[6] = 32'he;
        etab[7] = 2;  etab[8] = 3;  etab[9] = 32'h9; etab[10] = 32'hb; etab[11] = 32'hf; etab[12] = 32'h8000_0000;
        etab[13] = 32'h0000_0100; etab[14] = 32'hFFFF_FFFF; etab[15] = 32'h0001_0001;
        rst = 1; s_if = 0; s_id = 0; s_ex = 0; s_mem = 0; exc = 0; epc = 0;
        #2; chk = 1;
        for (i = 0; i < 16; i = i + 1)
            for (j = 0; j < 64; j = j + 1) begin
                rst = j[5]; s_if = j[3]; s_id = j[2]; s_ex = j[1]; s_mem = j[0]; exc = etab[i];
                epc = (j[4]) ? $urandom : 32'h0000_0000; #2;
            end
        // epc corner values with ERET
        exc = 32'he; rst = 0; {s_if, s_id, s_ex, s_mem} = 0;
        epc = 32'hFFFF_FFFF; #2; epc = 32'h0000_0000; #2; epc = 32'h8000_0000; #2; epc = 32'h0000_0020; #2; epc = 32'h0000_0040; #2;
        // random
        repeat (4000) begin
            rst = ($urandom_range(0, 7) == 0);
            {s_if, s_id, s_ex, s_mem} = $urandom;
            exc = etab[$urandom_range(0, 15)];
            if ($urandom_range(0, 4) == 0) exc = $urandom;
            if ($urandom_range(0, 3) == 0) exc = 0;
            epc = $urandom;
            #2;
        end
        #2;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
