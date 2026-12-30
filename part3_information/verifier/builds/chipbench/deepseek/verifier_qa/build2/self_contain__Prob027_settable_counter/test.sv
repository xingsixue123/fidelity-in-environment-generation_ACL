`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, set;
    logic [3:0] set_num;
    logic zero_r, zero_d;
    logic [3:0] num_r, num_d;
    integer errors = 0, samples = 0;

    wire [4:0] refv = {zero_r, num_r};
    wire [4:0] dutv = {zero_d, num_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_r), .number(num_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .set(set), .set_num(set_num), .zero(zero_d), .number(num_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; set = 0; set_num = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (40) begin @(posedge clk); set <= 1'b0; end
        @(posedge clk); set <= 1'b1; set_num <= 4'hA;
        @(posedge clk); set <= 1'b0;
        repeat (40) @(posedge clk);
        @(posedge clk); set <= 1'b1; set_num <= 4'h0;
        @(posedge clk); set <= 1'b0;
        repeat (300) begin
            @(posedge clk);
            set <= $urandom;
            set_num <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            set <= $urandom;
            set_num <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
