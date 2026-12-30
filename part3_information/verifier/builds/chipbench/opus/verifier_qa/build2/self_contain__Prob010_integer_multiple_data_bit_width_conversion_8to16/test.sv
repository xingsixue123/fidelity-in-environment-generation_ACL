`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic valid_in;
    logic [7:0] data_in;
    wire valid_out_ref;
    wire valid_out_dut;
    wire [15:0] data_out_ref;
    wire [15:0] data_out_dut;

    task automatic traffic(input int n, input int pv);
        repeat (n) @(posedge clk) begin valid_in <= ($urandom_range(0, 99) < pv); data_in <= $urandom; end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_ref),
        .data_out(data_out_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .valid_in(valid_in),
        .data_in(data_in),
        .valid_out(valid_out_dut),
        .data_out(data_out_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_valid_out = 0;
    int errortime_valid_out = 0;
    int errors_data_out = 0;
    int errortime_data_out = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (valid_out_ref !== (valid_out_ref ^ valid_out_dut ^ valid_out_ref)) begin
            if (errors_valid_out == 0) errortime_valid_out = $time;
            errors_valid_out++;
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
        rst_n = 1; valid_in = 0; data_in = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin valid_in <= 1; data_in <= $urandom; end
        #2 rst_n = 1;
        traffic(40, 100);
        traffic(300, 60);
        traffic(200, 25);
        // asynchronous reset with a pending first byte (discarded)
        @(posedge clk) valid_in <= 0;
        traffic(3, 100);
        @(posedge clk) valid_in <= 0;
        #2 rst_n = 0;
        traffic(2, 100);
        @(negedge clk); #2 rst_n = 1;
        traffic(200, 70);
        // reset while valid_out is high
        @(posedge clk) valid_in <= 0;
        traffic(2, 100);
        @(posedge clk) valid_in <= 0;
        #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        traffic(100, 50);
        #1 $finish;
    end

    final begin
        if (errors_valid_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "valid_out", errors_valid_out, errortime_valid_out);
        else $display("Hint: Output '%s' has no mismatches.", "valid_out");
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
