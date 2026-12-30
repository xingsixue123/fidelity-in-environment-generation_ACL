`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg clk = 1'b0;

    logic rst_n;
    logic data;
    logic data_valid;
    wire match_ref;
    wire match_dut;

    task automatic seq(input int n, input int pinv);
        repeat (n) begin
            case ($urandom_range(0, 5))
                0, 1: for (int i = 3; i >= 0; i--) begin   // 0110 with random invalid bits inserted
                          while ($urandom_range(0, 99) < pinv) @(posedge clk) begin data <= $urandom; data_valid <= 0; end
                          @(posedge clk) begin data <= 4'b0110 >> i; data_valid <= 1; end
                      end
                2:    for (int i = 6; i >= 0; i--) @(posedge clk) begin data <= 7'b0110110 >> i; data_valid <= 1; end
                default: @(posedge clk) begin data <= $urandom; data_valid <= ($urandom_range(0, 99) >= pinv); end
            endcase
        end
    endtask

    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .data(data),
        .data_valid(data_valid),
        .match(match_dut) );

    int clocks = 0;
    int errors = 0;
    int errors_match = 0;
    int errortime_match = 0;

    task automatic do_sample();
        bit mm;
        mm = 0;
        if (match_ref !== (match_ref ^ match_dut ^ match_ref)) begin
            if (errors_match == 0) errortime_match = $time;
            errors_match++;
            mm = 1;
        end
        clocks++;
        if (mm) errors++;
    endtask

    // Clock generation; all outputs are sampled 1 ps before every edge (both edges)
    // of the sampling clock(s), so the sample sees the settled pre-edge values.
    initial begin forever begin #4; do_sample(); #1 clk = ~clk; end end

    initial begin
        rst_n = 1; data = 0; data_valid = 0;
        #1 rst_n = 0;
        repeat (2) @(posedge clk) begin data <= $urandom; data_valid <= $urandom; end
        #2 rst_n = 1;
        seq(300, 0);
        seq(300, 30);
        // right after a detection: valid 0 / valid 1 / invalid
        for (int k = 0; k < 3; k++) begin
            for (int i = 3; i >= 0; i--) @(posedge clk) begin data <= 4'b0110 >> i; data_valid <= 1; end
            @(posedge clk) begin data <= (k == 1); data_valid <= (k != 2); end
            for (int i = 2; i >= 0; i--) @(posedge clk) begin data <= 3'b110 >> i; data_valid <= 1; end
            @(posedge clk) begin data <= 1; data_valid <= 1; end
        end
        @(posedge clk); #2 rst_n = 0;
        repeat (2) @(posedge clk) begin data <= $urandom; data_valid <= $urandom; end
        @(negedge clk); #2 rst_n = 1;
        seq(200, 20);
        // reset while in the accept state
        for (int i = 3; i >= 0; i--) @(posedge clk) begin data <= 4'b0110 >> i; data_valid <= 1; end
        @(posedge clk) begin data <= 0; data_valid <= 1; end
        #2 rst_n = 0;
        @(negedge clk); #2 rst_n = 1;
        seq(100, 20);
        @(posedge clk);
        #1 $finish;
    end

    final begin
        if (errors_match) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "match", errors_match, errortime_match);
        else $display("Hint: Output '%s' has no mismatches.", "match");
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
