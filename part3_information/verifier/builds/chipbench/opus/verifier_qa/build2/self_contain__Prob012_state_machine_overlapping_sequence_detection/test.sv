`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst;
    logic data;
    wire flag_ref;
    wire flag_dut;

    task automatic bits(input int n);
        repeat (n) begin
            case ($urandom_range(0, 7))
                0: for (int i = 3; i >= 0; i--) @(posedge clk) data <= 4'b1011 >> i;
                1: for (int i = 7; i >= 0; i--) @(posedge clk) data <= 8'b10110111 >> i;
                2: for (int i = 6; i >= 0; i--) @(posedge clk) data <= 7'b1011011 >> i;
                3: for (int i = 5; i >= 0; i--) @(posedge clk) data <= 6'b101011 >> i;
                default: @(posedge clk) data <= $urandom;
            endcase
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst(rst),
        .data(data),
        .flag(flag_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_flag = 0;
    int errortime_flag = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
            if (errors_flag == 0) errortime_flag = $time;
            errors_flag++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst = 1; data = 0;
        #1 rst = 0;
        repeat (2) @(posedge clk) data <= $urandom;
        #2 rst = 1;
        bits(400);
        // asynchronous reset in the accept state (before flag is raised)
        for (int i = 3; i >= 0; i--) @(posedge clk) data <= 4'b1011 >> i;
        @(posedge clk) data <= 1;
        #2 rst = 0;
        repeat (2) @(posedge clk) data <= $urandom;
        @(negedge clk); #2 rst = 1;
        bits(150);
        @(posedge clk); #2 rst = 0;
        @(negedge clk); #2 rst = 1;
        bits(100);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors_flag, errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
