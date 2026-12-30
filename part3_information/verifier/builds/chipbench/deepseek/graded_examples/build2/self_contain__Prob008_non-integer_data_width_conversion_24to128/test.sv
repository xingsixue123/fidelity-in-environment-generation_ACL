`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, valid_in,
    output logic [23:0] data_in
);
    integer i;
    initial begin
        rst_n = 0; valid_in = 0; data_in = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Directed: 20 consecutive inputs to cross all boundaries.
        repeat (20) begin
            @(posedge clk); valid_in <= 1'b1; data_in <= data_in + 24'h010101;
        end
        @(posedge clk); valid_in <= 1'b0;
        repeat (1000) @(posedge clk) begin
            valid_in <= $urandom;
            data_in  <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, valid_in;
    logic [23:0] data_in;
    logic vo_r, vo_d;
    logic [127:0] do_r, do_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in));
    RefModule r(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                .valid_out(vo_r), .data_out(do_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                .valid_out(vo_d), .data_out(do_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({vo_r, do_r} !== {vo_d, do_d}) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
