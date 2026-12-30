`timescale 1ns/1ps
// Testbench for the (clockless) pipeline controller.  Every input vector is applied and held for 10 ns;
// the outputs are compared 1 ns, 4 ns and 9 ns after the inputs changed.
// new_pc is only compared where the prompt defines it:
//   rst=1 (0), listed exception types (vector / cp0_epc_i), no exception and no stall request (0).
// It is not compared for unlisted non-zero excepttype_i values and while a stall is requested.
module tb;
    reg         rst;
    reg  [31:0] excepttype_i;
    reg  [31:0] cp0_epc_i;
    reg         stallreq_from_if;
    reg         stallreq_from_id;
    reg         stallreq_from_ex;
    reg         stallreq_from_mem;

    wire [31:0] new_pc_ref, new_pc_dut;
    wire        flush_ref, flush_dut;
    wire [5:0]  stall_ref, stall_dut;

    RefModule good1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_ref), .flush(flush_ref), .stall(stall_ref));

    TopModule top_module1 (
        .rst(rst), .excepttype_i(excepttype_i), .cp0_epc_i(cp0_epc_i),
        .stallreq_from_if(stallreq_from_if), .stallreq_from_id(stallreq_from_id),
        .stallreq_from_ex(stallreq_from_ex), .stallreq_from_mem(stallreq_from_mem),
        .new_pc(new_pc_dut), .flush(flush_dut), .stall(stall_dut));

    integer errors  = 0;
    integer samples = 0;
    integer seed = 32'h00C70C70;

    function pc_defined;
        input dummy;
        begin
            if (rst) pc_defined = 1'b1;
            else if (excepttype_i != 32'd0) begin
                case (excepttype_i)
                    32'h1, 32'h8, 32'ha, 32'hc, 32'hd, 32'he: pc_defined = 1'b1;
                    default: pc_defined = 1'b0;
                endcase
            end else if (stallreq_from_if | stallreq_from_id | stallreq_from_ex | stallreq_from_mem) pc_defined = 1'b0;
            else pc_defined = 1'b1;
        end
    endfunction

    task cmp;
        reg bad;
        begin
            samples = samples + 1;
            bad = 1'b0;
            if (flush_dut !== flush_ref) bad = 1'b1;
            if (stall_dut !== stall_ref) bad = 1'b1;
            if (pc_defined(0) && (new_pc_dut !== new_pc_ref)) bad = 1'b1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b flush(d/r)=%b/%b stall(d/r)=%b/%b new_pc(d/r)=%h/%h",
                             $time, rst, excepttype_i, cp0_epc_i, stallreq_from_if, stallreq_from_id, stallreq_from_ex, stallreq_from_mem,
                             flush_dut, flush_ref, stall_dut, stall_ref, new_pc_dut, new_pc_ref);
            end
        end
    endtask

    task apply;
        input        r;
        input [31:0] exc;
        input [31:0] epc;
        input [3:0]  req;   // {mem, ex, id, if}
        begin
            rst = r; excepttype_i = exc; cp0_epc_i = epc;
            {stallreq_from_mem, stallreq_from_ex, stallreq_from_id, stallreq_from_if} = req;
            #1 cmp;
            #3 cmp;
            #5 cmp;
        end
    endtask

    reg [31:0] excv [0:47];
    reg [31:0] epcv [0:5];
    integer i, j, k, l, m;
    reg [31:0] e, p;

    initial begin
        excv[0]  = 32'h00000000; excv[1]  = 32'h00000001; excv[2]  = 32'h00000002; excv[3]  = 32'h00000003;
        excv[4]  = 32'h00000004; excv[5]  = 32'h00000005; excv[6]  = 32'h00000006; excv[7]  = 32'h00000007;
        excv[8]  = 32'h00000008; excv[9]  = 32'h00000009; excv[10] = 32'h0000000a; excv[11] = 32'h0000000b;
        excv[12] = 32'h0000000c; excv[13] = 32'h0000000d; excv[14] = 32'h0000000e; excv[15] = 32'h0000000f;
        excv[16] = 32'h00000010; excv[17] = 32'h00000011; excv[18] = 32'h00000020; excv[19] = 32'h00000040;
        excv[20] = 32'h00000080; excv[21] = 32'h00000100; excv[22] = 32'h00000101; excv[23] = 32'h00000108;
        excv[24] = 32'h0000010e; excv[25] = 32'h00010001; excv[26] = 32'h00010008; excv[27] = 32'h0001000e;
        excv[28] = 32'h10000001; excv[29] = 32'h20000008; excv[30] = 32'h4000000a; excv[31] = 32'h8000000d;
        excv[32] = 32'h80000000; excv[33] = 32'h80000001; excv[34] = 32'h8000000e; excv[35] = 32'hFFFFFFFF;
        excv[36] = 32'hFFFFFFFE; excv[37] = 32'hFFFFFFF1; excv[38] = 32'hFFFFFFF8; excv[39] = 32'hFFFFFF0E;
        excv[40] = 32'h0000FFFF; excv[41] = 32'h00FF0001; excv[42] = 32'hF000000C; excv[43] = 32'h0000001e;
        excv[44] = 32'h0000002e; excv[45] = 32'h0000000e; excv[46] = 32'h00000001; excv[47] = 32'h00000008;
        epcv[0] = 32'h00000000; epcv[1] = 32'hFFFFFFFF; epcv[2] = 32'h12345678; epcv[3] = 32'hA5A5A5A4;
        epcv[4] = 32'h00000020; epcv[5] = 32'h00000040;

        #1;     // let every combinational block start waiting before the first input event
        // ---- exhaustive: rst x exception values x stall requests x epc values
        for (i = 0; i < 2; i = i + 1)
            for (j = 0; j < 48; j = j + 1)
                for (k = 0; k < 16; k = k + 1)
                    for (l = 0; l < 6; l = l + 1)
                        apply(i[0], excv[j], epcv[l], k[3:0]);

        // ---- sequences: leaving an exception state must restore new_pc=0 when idle, and so on
        for (m = 0; m < 3; m = m + 1)
            for (j = 0; j < 48; j = j + 1) begin
                apply(1'b0, excv[j], 32'hCAFE0000 + j, 4'b0000);
                apply(1'b0, 32'd0, 32'hCAFE0000 + j, 4'b0000);
                apply(1'b0, excv[j], 32'hCAFE0000 + j, 4'b1111);
                apply(1'b0, 32'd0, 32'hCAFE0000 + j, 4'b1111);
                apply(1'b0, 32'd0, 32'hCAFE0000 + j, 4'b0000);
                apply(1'b1, excv[j], 32'hCAFE0000 + j, 4'b0000);
                apply(1'b0, 32'd0, 32'hCAFE0000 + j, 4'b0000);
            end

        // ---- random vectors (rst rare, exceptions frequent, random 32-bit values)
        for (m = 0; m < 12000; m = m + 1) begin
            k = $random(seed) & 255;
            if (k < 80) e = 32'd0;
            else if (k < 150) e = excv[($random(seed) & 32'h7FFFFFFF) % 48];
            else if (k < 190) e = 32'd1 << (($random(seed) & 32'h7FFFFFFF) % 32);
            else if (k < 220) e = ($random(seed) & 32'h0F) | (1 << (($random(seed) & 32'h7FFFFFFF) % 32));
            else e = $random(seed);
            p = (($random(seed) & 3) == 0) ? 32'd0 : $random(seed);
            apply((($random(seed) & 15) == 0), e, p, $random(seed));
        end
        apply(1'b0, 32'd0, 32'd0, 4'b0000);
        #1 $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
