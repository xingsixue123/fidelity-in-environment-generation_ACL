`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic [5:0] sec_r, min_r, sec_d, min_d;
    integer errors = 0, samples = 0;

    wire [11:0] refv = {sec_r, min_r};
    wire [11:0] dutv = {sec_d, min_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .second(sec_r), .minute(min_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .second(sec_d), .minute(min_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    initial begin
        rst_n = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (3700) @(posedge clk);
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) @(posedge clk);
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
