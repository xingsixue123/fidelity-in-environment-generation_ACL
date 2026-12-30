`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, data;
    wire match_ref, match_dut, not_match_ref, not_match_dut;
    integer errors = 0, samples = 0, i;
    reg [5:0] pat = 6'b011100;

    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .match(match_ref), .not_match(not_match_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .match(match_dut), .not_match(not_match_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (match_ref !== match_dut) errors = errors + 1;
            if (not_match_ref !== not_match_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; data = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        for (i = 5; i >= 0; i = i - 1) begin
            @(negedge clk) data = pat[i];
        end
        for (i = 5; i >= 0; i = i - 1) begin
            @(negedge clk) data = (i == 2) ? 1'b0 : pat[i];
        end
        for (i = 0; i < 900; i = i + 1) begin
            @(negedge clk) data = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) @(negedge clk) data = $urandom;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
