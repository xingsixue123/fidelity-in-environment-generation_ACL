`timescale 1 ps/1 ps

// Clock: posedge at 5,15,...; inputs change right after negedges; ready_o/result_o compared 1 ps before
// every clock edge (cycle exact against RefModule).
// Protocol used (only situations the prompt defines):
//  - start_i rises while idle (annul_i=0 at that edge); start_i then stays 1 until the result edge;
//    operands are held from the start edge on (except the sign-change runs below).
//  - after ready_o rises start_i is held for 0..6 more edges (operands changing: result must hold),
//    then dropped for >= 2 edges; or start_i is dropped exactly at the result edge (result discarded).
//  - annul_i is pulsed only during a non-zero-divisor calculation (start edge +1 .. +33), then start_i
//    is dropped for >= 2 edges.
//  - sign-change runs: signed_div_i / operand signs changed right before the 33rd edge after start and held
//    (the prompt: result signs follow the inputs at the edge before ready_o rises).
//  - reset (synchronous or asynchronous accepted): compared from the first posedge inside reset.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic        rst, signed_div_i, start_i, annul_i;
    logic [31:0] opdata1_i, opdata2_i;
    wire  [63:0] result_ref, result_dut;
    wire         ready_ref, ready_dut;

    RefModule good1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
        .start_i(start_i), .annul_i(annul_i), .result_o(result_ref), .ready_o(ready_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i), .opdata2_i(opdata2_i),
        .start_i(start_i), .annul_i(annul_i), .result_o(result_dut), .ready_o(ready_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_res = 0, errt_res = 0, err_rdy = 0, errt_rdy = 0;
    bit chk_en = 0;

    task automatic check();
        bit bad;
        if (chk_en) begin
            bad = 0;
            samples++;
            if (result_ref !== result_dut) begin bad = 1; if (err_res == 0) errt_res = $time; err_res++; end
            if (ready_ref !== ready_dut) begin bad = 1; if (err_rdy == 0) errt_rdy = $time; err_rdy++; end
            if (bad) begin if (errors == 0) errortime = $time; errors++; end
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    task automatic idle(input int n);
        repeat (n) begin
            @(negedge clk);
            start_i = 0;
            annul_i = $urandom_range(0, 3) == 0;     // annul while idle: no effect
            signed_div_i = $urandom; opdata1_i = $urandom; opdata2_i = $urandom;
        end
        @(negedge clk);
        annul_i = 0;
    endtask

    // mode 0: normal (hold = extra edges with start_i=1 after ready); mode 1: drop start_i at the result edge;
    // mode 2: annul at edge k after start; mode 3: sign inputs changed before edge 33 (b != 0)
    task automatic divide(input bit sgn, input [31:0] a, input [31:0] b, input int mode, input int k);
        int nres, j;
        bit done;
        done = 0;
        nres = (b == 32'd0) ? 2 : 34;
        // inputs for the start edge E0 (called right after a negedge from idle())
        signed_div_i = sgn; opdata1_i = a; opdata2_i = b; start_i = 1; annul_i = 0;
        for (j = 0; j < 1000 && !done; j++) begin
            @(negedge clk);                 // after edge E_j; set inputs for E_(j+1)
            if (mode == 2) begin
                if (j + 1 == k) annul_i = 1;
                else if (j == k) begin annul_i = 0; start_i = 0; idle(1 + $urandom_range(0, 2)); done = 1; end
            end
            if (!done && mode == 3 && j + 1 == 33) begin
                signed_div_i = $urandom;
                opdata1_i = opdata1_i ^ ({$urandom} & 32'h8000_0000);
                opdata2_i = opdata2_i ^ ({$urandom} & 32'h8000_0000);
            end
            if (!done && mode == 1 && j + 1 == nres) start_i = 0;
            if (!done && j == nres && mode == 1) begin idle(1 + $urandom_range(0, 2)); done = 1; end
            if (!done && j == nres) begin
                // result visible now; hold start_i for k more edges while operands change
                repeat (k) begin
                    @(negedge clk);
                    signed_div_i = $urandom; opdata1_i = $urandom; opdata2_i = $urandom;
                end
                start_i = 0;
                idle(1 + $urandom_range(0, 3));
                done = 1;
            end
        end
    endtask

    task automatic do_reset();
        @(negedge clk);
        chk_en = 0; rst = 1; start_i = 0; annul_i = 0;
        @(posedge clk); #1 chk_en = 1;
        @(negedge clk); @(negedge clk);
        rst = 0;
    endtask

    function automatic [31:0] rnd_op();
        case ($urandom_range(0, 4))
            0: rnd_op = $urandom;
            1: rnd_op = $urandom >> $urandom_range(0, 31);
            2: rnd_op = -($urandom >> $urandom_range(8, 31));
            3: rnd_op = $urandom_range(0, 20);
            default: rnd_op = $urandom >> 16;
        endcase
    endfunction

    int i, m;
    logic [31:0] a, b;
    initial begin
        rst = 1; start_i = 0; annul_i = 0; signed_div_i = 0; opdata1_i = 0; opdata2_i = 0;
        @(posedge clk); #1 chk_en = 1;
        repeat (2) @(negedge clk);
        rst = 0;
        idle(2);
        // unsigned corner cases
        divide(0, 32'd100, 32'd7, 0, 2);
        divide(0, 32'd7, 32'd100, 0, 0);
        divide(0, 32'd0, 32'd5, 0, 1);
        divide(0, 32'hFFFF_FFFF, 32'd1, 0, 3);
        divide(0, 32'hFFFF_FFFF, 32'hFFFF_FFFF, 0, 0);
        divide(0, 32'h8000_0000, 32'd3, 0, 2);
        divide(0, 32'd12345678, 32'd0, 0, 3);
        divide(0, 32'hFFFF_FFFF, 32'h8000_0000, 0, 1);
        divide(0, 32'hDEAD_BEEF, 32'h0000_1234, 0, 4);
        divide(0, 32'h8000_0001, 32'hFFFF_FFFE, 0, 0);
        // signed corner cases
        divide(1, -32'sd7, 32'sd2, 0, 1);
        divide(1, 32'sd7, -32'sd2, 0, 2);
        divide(1, -32'sd7, -32'sd2, 0, 0);
        divide(1, 32'sd7, 32'sd2, 0, 3);
        divide(1, 32'h8000_0000, 32'hFFFF_FFFF, 0, 1);
        divide(1, 32'h8000_0000, 32'd1, 0, 0);
        divide(1, 32'h8000_0000, 32'h8000_0000, 0, 2);
        divide(1, 32'hFFFF_FFFF, 32'h8000_0000, 0, 0);
        divide(1, 32'd0, -32'sd3, 0, 1);
        divide(1, -32'sd8, 32'd0, 0, 2);
        divide(1, 32'sd5, -32'sd5, 0, 0);
        divide(1, -32'sd100, 32'sd7, 0, 5);
        divide(1, -32'sd6, 32'sd3, 0, 1);
        divide(1, 32'h7FFF_FFFF, 32'h8000_0000, 0, 0);
        // result discarded when start_i is 0 at the result edge (non-zero and zero divisor)
        divide(0, 32'd1000, 32'd9, 1, 0);
        divide(1, -32'sd1000, 32'sd9, 1, 0);
        divide(0, 32'd55, 32'd0, 1, 0);
        divide(1, 32'd77, 32'd3, 0, 2);
        // annul at the first, a middle and the last calculation edge
        divide(0, 32'd5000, 32'd3, 2, 1);
        divide(1, -32'sd5000, 32'sd3, 2, 17);
        divide(0, 32'hFFFF_0000, 32'd13, 2, 33);
        divide(1, 32'sd99, -32'sd4, 2, 32);
        divide(0, 32'd81, 32'd9, 0, 1);
        // sign inputs changed before the edge preceding ready
        divide(1, -32'sd77, 32'sd5, 3, 2);
        divide(1, 32'sd77, -32'sd5, 3, 0);
        divide(0, 32'h8000_0077, 32'h8000_0005, 3, 1);
        divide(1, 32'h1234_5678, 32'h0000_0F0F, 3, 2);
        // reset in the middle of a calculation and while ready
        signed_div_i = 0; opdata1_i = 32'd999; opdata2_i = 32'd10; start_i = 1;
        repeat (12) @(negedge clk);
        do_reset();
        idle(2);
        divide(0, 32'd640, 32'd8, 0, 0);
        signed_div_i = 1; opdata1_i = -32'sd640; opdata2_i = 32'd7; start_i = 1;
        repeat (37) @(negedge clk);
        do_reset();
        idle(1);
        // random runs
        for (i = 0; i < 70; i++) begin
            a = rnd_op();
            b = ($urandom_range(0, 15) == 0) ? 32'd0 : rnd_op();
            m = $urandom_range(0, 9);
            if (m <= 5)      divide($urandom, a, b, 0, $urandom_range(0, 6));
            else if (m == 6) divide($urandom, a, b, 1, 0);
            else if (m == 7 && b != 0) divide($urandom, a, b, 2, $urandom_range(1, 33));
            else if (m == 8 && b != 0) divide($urandom, a, b, 3, $urandom_range(0, 3));
            else divide($urandom, a, b, 0, 1);
        end
        idle(3);
        #1 $finish;
    end

    final begin
        if (err_res) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", err_res, errt_res);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (err_rdy) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", err_rdy, errt_rdy);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
