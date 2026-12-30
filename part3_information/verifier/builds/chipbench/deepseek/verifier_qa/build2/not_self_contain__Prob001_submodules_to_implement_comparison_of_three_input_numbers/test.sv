`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [7:0] a, b, c;
    logic [7:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(refv));
    TopModule d(.clk(clk), .rst_n(rst_n), .a(a), .b(b), .c(c), .d(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; a = 0; b = 0; c = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        for (i = 0; i < 400; i = i + 1) begin
            @(posedge clk);
            a <= $urandom;
            b <= $urandom;
            c <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            a <= $urandom;
            b <= $urandom;
            c <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
