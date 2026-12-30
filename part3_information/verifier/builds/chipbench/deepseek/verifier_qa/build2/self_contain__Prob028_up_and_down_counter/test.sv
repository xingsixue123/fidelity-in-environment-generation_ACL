`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, mode;
    logic zero_r, zero_d;
    logic [3:0] num_r, num_d;
    integer errors = 0, samples = 0;

    wire [4:0] refv = {zero_r, num_r};
    wire [4:0] dutv = {zero_d, num_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_r), .zero(zero_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .mode(mode), .number(num_d), .zero(zero_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; mode = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (30) begin @(posedge clk); mode <= 1'b1; end
        repeat (30) begin @(posedge clk); mode <= 1'b0; end
        repeat (400) begin
            @(posedge clk);
            mode <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            mode <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
