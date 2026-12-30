`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic [7:0] data_in;
    logic valid_a;
    logic ready_b;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [9:0] data_out_ref;
    wire [9:0] data_out_dut;

    task automatic traffic(input int n, input int pv, input int pr);
        repeat (n) @(posedge clk) begin
            valid_a <= ($urandom_range(0, 99) < pv);
            ready_b <= ($urandom_range(0, 99) < pr);
            data_in <= ($urandom_range(0, 3) == 0) ? 8'hFF : 8'($urandom);
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data_in(data_in),
        .valid_a(valid_a),
        .ready_b(ready_b),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_out(data_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_ready_a = 0;
    int errortime_ready_a = 0;
    int errors_valid_b = 0;
    int errortime_valid_b = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (ready_a_ref !== (ready_a_ref ^ ready_a_dut ^ ready_a_ref)) begin
            if (errors_ready_a == 0) errortime_ready_a = $time;
            errors_ready_a++;
            mm = 1;
        end
        if (valid_b_ref !== (valid_b_ref ^ valid_b_dut ^ valid_b_ref)) begin
            if (errors_valid_b == 0) errortime_valid_b = $time;
            errors_valid_b++;
            mm = 1;
        end
        if (data_out_ref !== (data_out_ref ^ data_out_dut ^ data_out_ref)) begin
            if (errors_data_out == 0) errortime_data_out = $time;
            errors_data_out++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; data_in = 0; valid_a = 0; ready_b = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin valid_a <= 1; ready_b <= 1; data_in <= $urandom; end
        #2 rst_n = 1;
        traffic(100, 100, 100);              // full speed, no bubbles
        traffic(300, 70, 70);
        traffic(200, 100, 30);               // heavy backpressure
        traffic(200, 40, 100);
        // downstream stalls for a long time while the output is valid
        traffic(12, 100, 0);
        traffic(10, 100, 100);
        // asynchronous reset between edges, in the middle of a group
        traffic(2, 100, 100);
        @(posedge clk); #2 rst_n = 0;
        traffic(3, 100, 100);
        @(negedge clk); #2 rst_n = 1;
        traffic(200, 80, 60);
        // reset while valid_b is held high by backpressure
        traffic(8, 100, 0);
        @(posedge clk); #3 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        traffic(200, 90, 90);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_out", errors_data_out, errortime_data_out);
        else $display("Hint: Output '%s' has no mismatches.", "data_out");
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
