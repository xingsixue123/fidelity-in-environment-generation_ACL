`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, a;
    wire match_ref, match_dut;
    integer errors = 0, samples = 0, i;
    reg [7:0] pat = 8'b0111_0001;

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
        for (i = 7; i >= 0; i = i - 1) begin
            @(negedge clk) a = pat[i];
        end
        repeat (6) begin
            @(negedge clk) a = $urandom;
        end
        for (i = 0; i < 500; i = i + 1) begin
            @(negedge clk) a = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        repeat (20) begin
            @(negedge clk) a = $urandom;
        end
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
