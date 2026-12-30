`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic [7:0] A;
    logic [15:0] refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.A(A), .B(refv));
    TopModule d(.A(A), .B(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        A = 0;
        for (i = 0; i < 256; i = i + 1) begin
            @(posedge clk);
            A <= i[7:0];
        end
        repeat (300) begin
            @(posedge clk);
            A <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
