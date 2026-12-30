`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [3:0] mul_a, mul_b;
    logic [7:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(refv));
    TopModule d(.clk(clk), .rst_n(rst_n), .mul_a(mul_a), .mul_b(mul_b), .mul_out(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; mul_a = 0; mul_b = 0;
        repeat (4) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (4) @(posedge clk); // keep inputs zero so unreset pipeline stages are harmless
        for (i = 0; i < 300; i = i + 1) begin
            @(posedge clk);
            mul_a <= $urandom;
            mul_b <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            mul_a <= $urandom;
            mul_b <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
