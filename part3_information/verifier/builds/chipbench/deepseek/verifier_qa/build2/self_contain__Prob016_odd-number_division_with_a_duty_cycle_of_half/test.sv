`timescale 1 ps/1 ps

module tb();
    reg clk_in = 0;
    initial forever #5 clk_in = ~clk_in;

    logic rst;
    logic refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk_in(clk_in), .rst(rst), .clk_out7(refv));
    TopModule d(.clk_in(clk_in), .rst(rst), .clk_out7(dutv));

    always @(posedge clk_in, negedge clk_in) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    initial begin
        rst = 0;
        repeat (3) @(posedge clk_in);
        @(negedge clk_in); rst = 1;
        repeat (200) @(posedge clk_in);
        @(negedge clk_in); rst = 0;
        repeat (4) @(posedge clk_in);
        @(negedge clk_in); rst = 1;
        repeat (100) @(posedge clk_in);
        @(posedge clk_in); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
