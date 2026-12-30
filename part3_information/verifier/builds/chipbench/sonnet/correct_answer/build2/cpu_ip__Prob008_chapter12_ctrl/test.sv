`timescale 1ns/1ps
// Testbench for the pipeline controller (purely combinational: the interface has no clock).
// new_pc is masked only for non-listed non-zero exception types while rst=0 (prompt gives no value there);
// flush and stall are still compared in that case.
// Per cycle (relative to posedge): +2 sample A, +3 stimulus update, +7 sample B.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg rst;
    reg [31:0] excepttype_i;
    reg [31:0] cp0_epc_i;
    reg sif, sid, sex, smem;
    wire [31:0] npc_r, npc_d;  wire fl_r, fl_d;  wire [5:0] st_r, st_d;

    RefModule ref_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(sif),
                     .stallreq_from_id(sid), .stallreq_from_ex(sex), .stallreq_from_mem(smem),
                     .new_pc(npc_r), .flush(fl_r), .stall(st_r));
    TopModule dut_i (.rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i), .stallreq_from_if(sif),
                     .stallreq_from_id(sid), .stallreq_from_ex(sex), .stallreq_from_mem(smem),
                     .new_pc(npc_d), .flush(fl_d), .stall(st_d));

    function automatic listed(input [31:0] e);
        listed = (e == 32'h1) || (e == 32'h8) || (e == 32'ha) || (e == 32'hc) || (e == 32'hd) || (e == 32'he);
    endfunction

    integer errors  = 0;
    integer samples = 0;
    reg mask_pc;

    task automatic check;
        begin
            samples = samples + 1;
            mask_pc = !rst && (excepttype_i != 32'd0) && !listed(excepttype_i);
            if ({fl_r, st_r} !== {fl_d, st_d} || (!mask_pc && npc_r !== npc_d)) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b | ref pc=%h fl=%b st=%b | dut pc=%h fl=%b st=%b",
                             $time, rst, excepttype_i, cp0_epc_i, sif, sid, sex, smem, npc_r, fl_r, st_r, npc_d, fl_d, st_d);
            end
        end
    endtask
    always @(posedge clk) begin #2; check; end
    always @(negedge clk) begin #2; check; end

    task automatic apply(input r, input [31:0] exc, input [31:0] epc, input [3:0] req);
        begin
            @(posedge clk); #3;
            rst = r; excepttype_i = exc; cp0_epc_i = epc; {sif, sid, sex, smem} = req;
        end
    endtask

    reg [31:0] excs [0:27];
    reg [31:0] epcs [0:3];
    integer r, e, q, p, i;
    reg [31:0] rs = 32'h3C6EF372;
    function automatic [31:0] rnd();
        begin
            rs = rs ^ (rs << 13); rs = rs ^ (rs >> 17); rs = rs ^ (rs << 5);
            rnd = rs;
        end
    endfunction
    reg [31:0] x1, x2;
    initial begin
        // inputs start as X and get their first value at t=1, so that any `always @(*)` block is triggered at least once
        #1; rst = 1'b1; excepttype_i = 32'd0; cp0_epc_i = 32'd0; sif = 1'b0; sid = 1'b0; sex = 1'b0; smem = 1'b0;
        excs[0]=32'h0;  excs[1]=32'h1;  excs[2]=32'h8;  excs[3]=32'ha;  excs[4]=32'hd;  excs[5]=32'hc;  excs[6]=32'he;
        excs[7]=32'h2;  excs[8]=32'h3;  excs[9]=32'h4;  excs[10]=32'h5; excs[11]=32'h6; excs[12]=32'h7; excs[13]=32'h9;
        excs[14]=32'hb; excs[15]=32'hf; excs[16]=32'h10; excs[17]=32'h20; excs[18]=32'h80000000; excs[19]=32'hFFFFFFFF;
        excs[20]=32'h00000101; excs[21]=32'h80000008; excs[22]=32'h0001000e; excs[23]=32'h00000021; excs[24]=32'h00000041;
        excs[25]=32'h0000000e; excs[26]=32'h00000001; excs[27]=32'h00000000;
        epcs[0]=32'h0; epcs[1]=32'h00000020; epcs[2]=32'h00000040; epcs[3]=32'hCAFEBABE;

        // exhaustive over rst x exception type x epc x all 16 stall request combinations
        for (r = 0; r < 2; r = r + 1)
            for (e = 0; e < 28; e = e + 1)
                for (p = 0; p < 4; p = p + 1)
                    for (q = 0; q < 16; q = q + 1)
                        apply(r[0], excs[e], epcs[p], q[3:0]);
        // random
        for (i = 0; i < 4000; i = i + 1) begin
            x1 = rnd(); x2 = rnd();
            apply(x1[0] & x1[5], (x1[3:1] == 3'd0) ? 32'd0 : (x1[7:6] == 2'd0 ? x2 : excs[x1[12:8] % 28]), rnd(), x2[3:0]);
        end
        @(posedge clk); #3;
        @(posedge clk); #3;
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
