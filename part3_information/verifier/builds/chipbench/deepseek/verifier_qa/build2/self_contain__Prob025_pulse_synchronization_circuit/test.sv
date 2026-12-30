`timescale 1 ps/1 ps

module tb();
    reg clk_fast = 0;
    reg clk_slow = 0;
    initial forever #5 clk_fast = ~clk_fast;
    initial forever #50 clk_slow = ~clk_slow;

    logic rst_n, data_in;
    logic refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(refv));
    TopModule d(.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(dutv));

    always @(posedge clk_slow, negedge clk_slow) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; data_in = 0;
        repeat (3) @(posedge clk_slow);
        @(negedge clk_slow); rst_n = 1;
        repeat (40) begin
            @(posedge clk_fast); data_in <= 1'b1;
            @(posedge clk_fast); data_in <= 1'b0;
            repeat (30 + ($urandom % 41)) @(posedge clk_fast);
        end
        @(negedge clk_slow); rst_n = 0;
        repeat (2) @(posedge clk_slow);
        @(negedge clk_slow); rst_n = 1;
        repeat (20) begin
            @(posedge clk_fast); data_in <= 1'b1;
            @(posedge clk_fast); data_in <= 1'b0;
            repeat (30 + ($urandom % 41)) @(posedge clk_fast);
        end
        @(posedge clk_slow); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
