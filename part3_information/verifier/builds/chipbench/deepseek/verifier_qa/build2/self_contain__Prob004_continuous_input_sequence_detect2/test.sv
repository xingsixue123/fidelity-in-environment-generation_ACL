`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, data, data_valid;
    logic refv, dutv;
    integer errors = 0, samples = 0;

    RefModule r(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(refv));
    TopModule d(.clk(clk), .rst_n(rst_n), .data(data), .data_valid(data_valid), .match(dutv));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    task automatic sendb(input logic b, input logic v);
        begin
            @(posedge clk);
            data <= b; data_valid <= v;
        end
    endtask

    integer i;
    initial begin
        rst_n = 0; data = 0; data_valid = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        sendb(0,1); sendb(1,1); sendb(1,1); sendb(0,1); // match
        sendb(0,1); // first bit of next detection
        sendb(1,1); sendb(1,1); sendb(0,1); // match
        sendb(1,0); // invalid
        sendb(0,1); sendb(1,1); sendb(0,0); sendb(1,1); sendb(1,1); sendb(0,1); // invalid gap breaks
        sendb(0,1); sendb(1,1); sendb(1,1); sendb(0,1); // match
        repeat (500) begin
            @(posedge clk);
            data <= $urandom;
            data_valid <= (($urandom & 3) != 0);
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            data <= $urandom;
            data_valid <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
