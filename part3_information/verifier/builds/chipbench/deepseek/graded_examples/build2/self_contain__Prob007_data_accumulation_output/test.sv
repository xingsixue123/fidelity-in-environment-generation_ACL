`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, valid_a, ready_b,
    output logic [7:0] data_in
);
    integer i;
    initial begin
        rst_n = 0; valid_a = 0; ready_b = 0; data_in = 0;
        repeat (2) @(posedge clk);
        rst_n <= 1;
        for (i = 0; i < 4; i = i + 1) begin
            @(posedge clk); valid_a <= 1'b1; ready_b <= 1'b1; data_in <= 8'd10 + i;
        end
        repeat (2000) @(posedge clk) begin
            valid_a <= $urandom;
            ready_b <= (($urandom % 5) != 0);
            data_in <= $urandom;
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    logic ra_r, vb_r, ra_d, vb_d;
    logic [9:0] do_r, do_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .ready_b(ready_b), .data_in(data_in));
    RefModule r(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                .ready_a(ra_r), .valid_b(vb_r), .data_out(do_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a), .ready_b(ready_b),
                .ready_a(ra_d), .valid_b(vb_d), .data_out(do_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({ra_r, vb_r, do_r} !== {ra_d, vb_d, do_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({vb_d, do_d} !== 11'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
