`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n,
    output logic pass_request
);
    initial begin
        rst_n = 0; pass_request = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (500) @(posedge clk) pass_request <= ($urandom % 8) == 0;
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, pass_request;
    logic [7:0] clk_r, clk_d;
    logic r_r, y_r, g_r, r_d, y_d, g_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .pass_request(pass_request));
    RefModule r(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                .clock(clk_r), .red(r_r), .yellow(y_r), .green(g_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                .clock(clk_d), .red(r_d), .yellow(y_d), .green(g_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({clk_r, r_r, y_r, g_r} !== {clk_d, r_d, y_d, g_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({r_d, y_d, g_d} !== 3'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
