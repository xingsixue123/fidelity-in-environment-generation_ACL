`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data;
    logic ref_m, ref_n, dut_m, dut_n;
    integer errors = 0, samples = 0;

    wire [1:0] refv = {ref_m, ref_n};
    wire [1:0] dutv = {dut_m, dut_n};

    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .match(ref_m), .not_match(ref_n));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .match(dut_m), .not_match(dut_n));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    task automatic sendb(input logic b);
        begin
            @(posedge clk);
            data <= b;
        end
    endtask

    integer i;
    initial begin
        rst_n = 0; data = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // matching group 011100
        sendb(0); sendb(1); sendb(1); sendb(1); sendb(0); sendb(0);
        // non-matching group 010101
        sendb(0); sendb(1); sendb(0); sendb(1); sendb(0); sendb(1);
        // first bit wrong then still six bits
        sendb(1); sendb(1); sendb(1); sendb(1); sendb(0); sendb(0);
        // another match
        sendb(0); sendb(1); sendb(1); sendb(1); sendb(0); sendb(0);
        repeat (400) begin
            @(posedge clk);
            data <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            data <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
