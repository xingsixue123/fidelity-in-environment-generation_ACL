`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, a;
    wire match_ref, match_dut;
    integer errors = 0, samples = 0, i;
    reg [8:0] pat = 9'b011_000_110;

    RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .match(match_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .match(match_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (match_ref !== match_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; a = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        for (i = 8; i >= 0; i = i - 1) begin
            @(negedge clk) a = pat[i];
        end
        repeat (5) @(negedge clk) a = 0;
        for (i = 8; i >= 0; i = i - 1) begin
            @(negedge clk) a = pat[i];
        end
        for (i = 0; i < 800; i = i + 1) begin
            @(negedge clk) a = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) @(negedge clk) a = $urandom;
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
