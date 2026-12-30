`timescale 1ns/1ps
// Testbench: 001011 sequence generator with asynchronous active-low reset.
// Per cycle (edge at t0): sample t0+1, rst_n=ra at t0+3, sample t0+4, rst_n=rb at t0+6,
// sample t0+7, sample t0+9. (ra,rb) = (1,1) normal, (0,0) reset from t0+3, (0,1) reset pulse
// strictly between two clock edges (async only), (1,0) reset asserted at t0+6 and held over the edge.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg  rst_n;
    wire r_data, d_data;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .data(r_data));
    TopModule dut   (.clk(clk), .rst_n(rst_n), .data(d_data));

    integer seed   = 32'h0badc0de;
    integer errors = 0;
    integer nsamp  = 0;
    reg     chk    = 1'b0;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    task sample;
        begin
            if (chk) begin
                nsamp = nsamp + 1;
                if (r_data !== d_data) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d rst_n=%b ref data=%b | dut data=%b", $time, rst_n, r_data, d_data);
                end
            end
        end
    endtask

    task step(input ra, input rb);
        begin
            @(posedge clk);
            #1 sample;
            #2 rst_n = ra;
            #1 sample;
            #2 rst_n = rb;
            #1 sample;
            #2 sample;
        end
    endtask

    task run(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) step(1'b1, 1'b1);
        end
    endtask

    integer i, k, m;

    initial begin
        rst_n = 1'b1;
        #2 rst_n = 1'b0;
        #1 chk = 1'b1;
        repeat (3) step(1'b0, 1'b0);
        run(40);
        // reset after k cycles of running (all phases), several styles
        for (m = 0; m < 4; m = m + 1)
            for (k = 0; k < 20; k = k + 1) begin
                run(k);
                case (m)
                    0: begin step(1'b0, 1'b0); step(1'b0, 1'b0); end
                    1: step(1'b0, 1'b1);              // pulse between edges
                    2: begin step(1'b1, 1'b0); step(1'b0, 1'b0); end
                    default: step(1'b0, 1'b0);        // single-edge reset
                endcase
                run(14);
            end
        // back-to-back pulses and mixed
        for (k = 0; k < 30; k = k + 1) begin
            step(1'b0, 1'b1); step(1'b0, 1'b1);
            run(k % 7);
            step(1'b1, 1'b0); step(1'b1, 1'b1);
            run(k % 5);
        end
        // random
        for (i = 0; i < 25000; i = i + 1) begin
            if (rn(1000) < 40) begin
                case (rn(4))
                    0: step(1'b0, 1'b0);
                    1: step(1'b0, 1'b1);
                    2: step(1'b1, 1'b0);
                    default: begin step(1'b0, 1'b0); step(1'b0, 1'b0); end
                endcase
            end else
                step(1'b1, 1'b1);
        end
        for (i = 0; i < 8000; i = i + 1) step(1'b1, 1'b1);
        run(8);
        #1 $finish;
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
