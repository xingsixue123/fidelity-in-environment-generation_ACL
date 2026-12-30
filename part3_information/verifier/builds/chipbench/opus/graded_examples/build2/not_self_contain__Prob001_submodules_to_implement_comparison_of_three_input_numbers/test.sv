`timescale 1 ps/1 ps

// Minimum of three numbers, 2-cycle latency, asynchronous active-low reset.
// Clock period 10 (posedges at 5,15,...). Inputs change right after posedges,
// d is compared at every negedge and 1 unit before every posedge, and additionally 2 time units after every
// asynchronous reset assertion (d must be 0 at once while rst_n is low).
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic [7:0] a, b, c;
    wire  [7:0] d_ref, d_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(d_dut));

    task automatic check();
        samples++;
        if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    endtask

    // sampled at every negedge and 1 time unit before every posedge
    always @(negedge clk) begin check(); #4 check(); end

    function automatic [7:0] rv();
        int r;
        r = $urandom_range(0, 9);
        case (r)
            0: rv = 8'd0;
            1: rv = 8'd255;
            2: rv = 8'd127;
            3: rv = 8'd128;
            default: rv = $urandom;
        endcase
    endfunction

    task automatic drive(input [7:0] va, input [7:0] vb, input [7:0] vc);
        @(posedge clk) begin a <= va; b <= vb; c <= vc; end
    endtask

    task automatic rnd(input int n);
        repeat (n) begin
            int r;
            logic [7:0] x, y, z;
            x = rv(); y = rv(); z = rv();
            r = $urandom_range(0, 7);
            if (r == 0) y = x;            // ties
            else if (r == 1) z = x;
            else if (r == 2) begin y = x; z = x; end
            else if (r == 3) z = y;
            drive(x, y, z);
        end
    endtask

    // asynchronous reset asserted mid-cycle (after a negedge), held for n posedges
    task automatic async_reset(input int n);
        @(negedge clk); #2 rst_n = 0;
        #2 check();                        // must be 0 at once
        repeat (n) @(posedge clk);
        @(negedge clk); #2 rst_n = 1;
    endtask

    // short reset pulse between a posedge and the following negedge (no clock edge inside)
    task automatic pulse_reset();
        @(posedge clk); #1 rst_n = 0;
        #1 check();
        #1 rst_n = 1;
    endtask

    initial begin
        rst_n = 0; a = 8'd9; b = 8'd8; c = 8'd7;
        repeat (3) @(posedge clk);
        @(negedge clk); #2 rst_n = 1;
        // directed: each input being the unique minimum, ties, extremes
        drive(8'd1, 8'd2, 8'd3);
        drive(8'd2, 8'd1, 8'd3);
        drive(8'd3, 8'd2, 8'd1);
        drive(8'd5, 8'd5, 8'd9);
        drive(8'd9, 8'd5, 8'd5);
        drive(8'd5, 8'd9, 8'd5);
        drive(8'd7, 8'd7, 8'd7);
        drive(8'd255, 8'd255, 8'd255);
        drive(8'd0, 8'd255, 8'd255);
        drive(8'd255, 8'd0, 8'd255);
        drive(8'd255, 8'd255, 8'd0);
        drive(8'd128, 8'd127, 8'd200);
        drive(8'd127, 8'd128, 8'd129);
        drive(8'd200, 8'd129, 8'd128);
        // hold inputs constant for a few cycles
        repeat (3) drive(8'd40, 8'd30, 8'd20);
        rnd(300);
        // reset in the middle of traffic, then traffic right after release
        async_reset(2);
        rnd(20);
        async_reset(1);
        rnd(5);
        pulse_reset();
        rnd(40);
        for (int k = 0; k < 20; k++) begin
            int r;
            rnd($urandom_range(5, 60));
            r = $urandom_range(0, 1);
            if (r) async_reset($urandom_range(1, 3)); else pulse_reset();
        end
        rnd(3000);
        repeat (3) @(posedge clk);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
