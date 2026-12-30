`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_a, data_a;
    logic ready_r, valid_r, ready_d, valid_d;
    logic [5:0] data_r, data_d;
    integer errors = 0, samples = 0;

    wire [7:0] refv = {ready_r, valid_r, data_r};
    wire [7:0] dutv = {ready_d, valid_d, data_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                .ready_a(ready_r), .valid_b(valid_r), .data_b(data_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_a(valid_a), .data_a(data_a),
                .ready_a(ready_d), .valid_b(valid_d), .data_b(data_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; valid_a = 0; data_a = 0;
        repeat (3) @(posedge clk);
        // bits presented while ready_a is still 0 are not received
        @(negedge clk); valid_a = 1; data_a = 1;
        @(posedge clk);
        @(negedge clk); valid_a = 0; data_a = 0;
        @(negedge clk); rst_n = 1;
        for (i = 0; i < 18; i = i + 1) begin
            @(posedge clk);
            valid_a <= 1'b1;
            data_a <= $urandom;
        end
        @(posedge clk); valid_a <= 1'b0;
        repeat (800) begin
            @(posedge clk);
            valid_a <= (($urandom & 3) != 0);
            data_a <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            valid_a <= $urandom;
            data_a <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
