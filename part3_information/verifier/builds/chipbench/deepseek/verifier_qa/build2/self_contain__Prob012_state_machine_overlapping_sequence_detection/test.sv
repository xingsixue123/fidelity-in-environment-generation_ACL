`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    logic refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst(rst), .data(data), .flag(refv));
    TopModule d(.clk(clk), .rst(rst), .data(data), .flag(dutv));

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
        rst = 0; data = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst = 1;
        sendb(1); sendb(0); sendb(1); sendb(1); sendb(0); sendb(1); sendb(1); sendb(1);
        for (i = 0; i < 10; i = i + 1) sendb(1'b0);
        sendb(1); sendb(0); sendb(1); sendb(1);
        repeat (600) begin
            @(posedge clk);
            data <= $urandom;
        end
        @(negedge clk); rst = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst = 1;
        repeat (100) begin
            @(posedge clk);
            data <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
