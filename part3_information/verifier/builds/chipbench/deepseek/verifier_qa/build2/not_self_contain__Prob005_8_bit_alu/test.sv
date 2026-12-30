`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] in_A, in_B;
    logic [1:0] in_operation;
    logic [7:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(refv));
    TopModule d(.in_A(in_A), .in_B(in_B), .in_operation(in_operation), .out_c(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        in_A = 0; in_B = 0; in_operation = 0;
        for (i = 0; i < 1024; i = i + 1) begin
            @(posedge clk);
            in_A <= $urandom;
            in_B <= $urandom;
            in_operation <= i[1:0];
        end
        repeat (300) begin
            @(posedge clk);
            in_A <= $urandom;
            in_B <= $urandom;
            in_operation <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
