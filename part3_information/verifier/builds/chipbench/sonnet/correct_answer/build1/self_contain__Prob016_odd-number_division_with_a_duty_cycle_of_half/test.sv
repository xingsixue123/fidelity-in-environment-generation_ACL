`timescale 1ns/1ps
// Testbench: 7:1 divider, 50% duty. clk_in period 20 (posedge at 10,30,..; negedge at 20,40,..).
// The output may change on both edges, so it is sampled 5 times per half period (edge+1,3,5,7,9).
// The reset style (sync/async) is not specified: reset (changed only at even offsets, away from edges)
// is always held low for >= 20 time units (one full period) and no comparison is made during the first
// 20 units of a reset (sync and async implementations may differ there). From then on (and after
// release) the output must match the reference exactly.
module tb;
    reg clk_in = 1'b0;
    always #10 clk_in = ~clk_in;

    reg  rst;
    wire r_out, d_out;

    RefModule ref_i (.clk_in(clk_in), .rst(rst), .clk_out7(r_out));
    TopModule dut   (.clk_in(clk_in), .rst(rst), .clk_out7(d_out));

    integer seed   = 32'h6d2b79f5;
    integer errors = 0;
    integer nsamp  = 0;
    integer fall_time = 0;
    reg     settled = 1'b0;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    always @(negedge rst) fall_time = $time;

    task sample;
        begin
            if (rst === 1'b0 && ($time - fall_time) >= 20) settled = 1'b1;
            if (settled && !(rst === 1'b0 && ($time - fall_time) < 20)) begin
                nsamp = nsamp + 1;
                if (r_out !== d_out) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d rst=%b ref out=%b | dut out=%b", $time, rst, r_out, d_out);
                end
            end
        end
    endtask

    always @(clk_in) begin
        #1 sample;
        #2 sample;
        #2 sample;
        #2 sample;
        #2 sample;
    end

    task edges(input integer n);       // wait for n clock edges (either polarity)
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) @(clk_in);
        end
    endtask

    // assert reset 'off' (even, 2..8) after the next clock edge, hold for at least 'hold' units
    task do_reset(input integer off, input integer hold);
        integer h;
        begin
            h = hold;
            if (h < 20) h = 20;
            if (((off + h) % 10) == 0) h = h + 2;
            @(clk_in);
            #(off) rst = 1'b0;
            #(h)   rst = 1'b1;
        end
    endtask

    integer i, p, o, k;

    initial begin
        rst = 1'b1;
        #2 rst = 1'b0;
        #42 rst = 1'b1;                          // released at t=44 (even offset, away from edges)
        edges(60);
        // reset at every half-cycle phase of the 7-cycle period and four offsets inside the half cycle
        for (o = 2; o <= 8; o = o + 2)
            for (p = 0; p < 28; p = p + 1) begin
                edges(p);
                do_reset(o, 20 + 2 * (p % 5));
                edges(30 + (p % 7));
            end
        // longer resets
        for (k = 0; k < 20; k = k + 1) begin
            edges(1 + rn(30));
            do_reset(2 + 2 * rn(4), 20 + 2 * rn(80));
            edges(rn(40));
        end
        // random
        for (i = 0; i < 400; i = i + 1) begin
            edges(rn(60));
            do_reset(2 + 2 * rn(4), 20 + 2 * rn(30));
            edges(10 + rn(60));
        end
        edges(600);
        $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
