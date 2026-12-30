`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    reg [3:0] mul_a, mul_b;
    wire [7:0] mul_out_ref, mul_out_dut;
    integer errors = 0, samples = 0, i;

    RefModule r(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_ref));
    TopModule d(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(mul_out_dut));

    task automatic check;
        begin
            samples = samples + 1;
            if (mul_out_ref !== mul_out_dut) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; mul_a = 4'd0; mul_b = 4'd0;
        #1 check;
        @(negedge clk) rst_n = 1'b1;
        @(posedge clk); #1 check;
        for (i = 0; i < 1000; i = i + 1) begin
            @(negedge clk);
            mul_a = $urandom;
            mul_b = $urandom;
        end
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        @(negedge clk) begin rst_n = 1'b1; mul_a = 4'd0; mul_b = 4'd0; end
        repeat (20) @(negedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
