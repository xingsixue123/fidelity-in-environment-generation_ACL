`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [7:0] a;
    logic [7:0] b;
    logic [7:0] c;
    wire [7:0] d_ref;
    wire [7:0] d_dut;

    task automatic rnd_inputs();
        case ($urandom_range(0, 5))
            0: begin a <= $urandom; b <= a; c <= $urandom; end
            1: begin a <= 8'd0; b <= $urandom; c <= $urandom; end
            2: begin a <= 8'hFF; b <= 8'hFF; c <= 8'hFF; end
            3: begin a <= $urandom; b <= $urandom; c <= 8'd0; end
            default: begin a <= $urandom; b <= $urandom; c <= $urandom; end
        endcase
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .a(a),
        .b(b),
        .c(c),
        .d(d_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_d = 0;
    int errortime_d = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (d_ref !== (d_ref ^ d_dut ^ d_ref)) begin
            if (errors_d == 0) errortime_d = $time;
            errors_d++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; a = 8'd9; b = 8'd8; c = 8'd7;
        #1 rst_n = 0;
        repeat (3) @(posedge clk) begin a <= $urandom; b <= $urandom; c <= $urandom; end
        #2 rst_n = 1;
        repeat (300) @(posedge clk) rnd_inputs();
        // asynchronous reset in mid-run (between edges), inputs keep changing
        @(posedge clk); #2 rst_n = 0;
        repeat (3) @(posedge clk) rnd_inputs();
        @(negedge clk); #2 rst_n = 1;
        repeat (200) @(posedge clk) rnd_inputs();
        @(posedge clk); #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        repeat (100) @(posedge clk) rnd_inputs();
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_d) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "d", errors_d, errortime_d);
        else $display("Hint: Output '%s' has no mismatches.", "d");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, clocks);
    end

    // timeout guard (only reached if the stimulus never finishes)
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
