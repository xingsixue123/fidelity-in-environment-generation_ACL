`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic valid_a;
    logic data_a;
    wire ready_a_ref;
    wire ready_a_dut;
    wire valid_b_ref;
    wire valid_b_dut;
    wire [5:0] data_b_ref;
    wire [5:0] data_b_dut;

    task automatic traffic(input int n, input int pv);
        repeat (n) @(posedge clk) begin valid_a <= ($urandom_range(0, 99) < pv); data_a <= $urandom; end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_ref),
        .valid_b(valid_b_ref),
        .data_b(data_b_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_a(valid_a),
        .data_a(data_a),
        .ready_a(ready_a_dut),
        .valid_b(valid_b_dut),
        .data_b(data_b_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_ready_a = 0;
    int errortime_ready_a = 0;
    int errors_valid_b = 0;
    int errortime_valid_b = 0;
    int errors_data_b = 0;
    int errortime_data_b = 0;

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
        if (data_b_ref !== (data_b_ref ^ data_b_dut ^ data_b_ref)) begin
            if (errors_data_b == 0) errortime_data_b = $time;
            errors_data_b++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; valid_a = 0; data_a = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        #2 rst_n = 1;                        // bits presented while ready_a is still 0 are not received
        traffic(60, 100);
        traffic(300, 70);
        traffic(200, 30);
        // asynchronous reset with a partial word (3 bits received)
        @(posedge clk) begin valid_a <= 0; end
        repeat (6) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        repeat (3) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        #2 rst_n = 0;
        repeat (2) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        @(negedge clk); #2 rst_n = 1;
        traffic(200, 80);
        // reset right after a word completes (valid_b high)
        repeat (6) @(posedge clk) begin valid_a <= 1; data_a <= $urandom; end
        @(posedge clk) valid_a <= 0;
        #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        traffic(100, 60);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_ready_a) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_a", errors_ready_a, errortime_ready_a);
        else $display("Hint: Output '%s' has no mismatches.", "ready_a");
        if (errors_valid_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_b", errors_valid_b, errortime_valid_b);
        else $display("Hint: Output '%s' has no mismatches.", "valid_b");
        if (errors_data_b) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data_b", errors_data_b, errortime_data_b);
        else $display("Hint: Output '%s' has no mismatches.", "data_b");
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
