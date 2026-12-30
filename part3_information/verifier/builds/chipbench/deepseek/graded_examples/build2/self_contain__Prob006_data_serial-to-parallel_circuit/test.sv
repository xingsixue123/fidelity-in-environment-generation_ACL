`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, valid_a, data_a
);
    integer i;
    initial begin
        rst_n = 0; valid_a = 0; data_a = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        // Directed: exactly six valid bits.
        for (i = 0; i < 6; i = i + 1) begin
            @(posedge clk); valid_a <= 1'b1; data_a <= i[0] ^ i[1];
        end
        @(posedge clk); valid_a <= 1'b0;
        repeat (1800) @(posedge clk) begin
            valid_a <= $urandom;
            data_a  <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, valid_a, data_a;
    logic ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    logic [5:0] data_b_r, data_b_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a));
    RefModule r(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                .ready_a(ready_a_r), .valid_b(valid_b_r), .data_b(data_b_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                .ready_a(ready_a_d), .valid_b(valid_b_d), .data_b(data_b_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({ready_a_r, valid_b_r, data_b_r} !== {ready_a_d, valid_b_d, data_b_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({ready_a_d, valid_b_d, data_b_d} !== 8'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
