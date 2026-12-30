`timescale 1ps/1ps
module stimulus_gen (
    input clk,
    output logic rst_n, set, boost,
    output logic [9:0] money
);
    initial begin
        rst_n = 0; set = 0; boost = 0; money = 0;
        repeat (3) @(posedge clk);
        rst_n <= 1;
        repeat (2000) @(posedge clk) begin
            set <= ($urandom % 6) == 0;
            boost <= $urandom;
            money <= $urandom_range(0, 20);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    always #5 clk = ~clk;
    logic rst_n, set, boost;
    logic [9:0] money;
    logic [9:0] rem_r, rem_d;
    logic y_r, r_r, y_d, r_d;
    integer errors = 0, samples = 0;
    stimulus_gen stim(.clk(clk), .rst_n(rst_n), .set(set), .boost(boost), .money(money));
    RefModule r(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                .remain(rem_r), .yellow(y_r), .red(r_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                .remain(rem_d), .yellow(y_d), .red(r_d));
    always @(posedge clk or negedge clk) begin
        #1;
        samples = samples + 1;
        if ({rem_r, y_r, r_r} !== {rem_d, y_d, r_d}) errors = errors + 1;
        if (rst_n === 1'b0 && ({rem_d, y_d, r_d} !== 12'b0)) errors = errors + 1;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000; $display("TIMEOUT"); $finish; end
endmodule
