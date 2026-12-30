`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic data;
    wire match_ref;
    wire match_dut;
    wire not_match_ref;
    wire not_match_dut;

    // one 6-bit group, first bit first; the data for the next edge is set right after the previous edge
    task automatic group(input logic [5:0] g);
        for (int i = 5; i >= 0; i--) begin data <= g[i]; @(posedge clk); end
    endtask
    task automatic groups(input int n);
        repeat (n) begin
            case ($urandom_range(0, 9))
                0, 1, 2, 3: group(6'b011100);
                4, 5, 6:    group(6'b011100 ^ (6'd1 << $urandom_range(0, 5)));
                default:    group($urandom);
            endcase
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_ref),
        .not_match(not_match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .match(match_dut),
        .not_match(not_match_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_match = 0;
    int errortime_match = 0;
    int errors_not_match = 0;
    int errortime_not_match = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (errors_match == 0) errortime_match = $time;
            errors_match++;
            mm = 1;
        end
        if (not_match_ref !== (not_match_ref ^ not_match_dut ^ not_match_ref)) begin
            if (errors_not_match == 0) errortime_not_match = $time;
            errors_not_match++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; data = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) data <= $urandom;
        @(posedge clk); #2 rst_n = 1;          // the next edge samples bit 1 of the first group
        groups(150);
        // asynchronous reset in the middle of a group; detection restarts at the next edge after release
        group(6'b011100);
        data <= 0; @(posedge clk); data <= 1; @(posedge clk); data <= 1;
        #2 rst_n = 0;
        repeat (2) @(posedge clk) data <= $urandom;
        @(posedge clk); #2 rst_n = 1;
        groups(80);
        // reset right after a matching group completes
        group(6'b011100);
        #2 rst_n = 0;
        @(posedge clk); #2 rst_n = 1;
        groups(60);
        #1 $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
        if (errors_not_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "not_match", errors_not_match, errortime_not_match);
        else $display("Hint: Output '%s' has no mismatches.", "not_match");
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
