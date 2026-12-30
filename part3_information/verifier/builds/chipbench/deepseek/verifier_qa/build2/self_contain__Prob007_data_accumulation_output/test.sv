`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_a, ready_b;
    logic [7:0] data_in;
    logic ready_r, valid_r, ready_d, valid_d;
    logic [9:0] data_r, data_d;
    integer errors = 0, samples = 0;

    wire [12:0] refv = {ready_r, valid_r, data_r};
    wire [12:0] dutv = {ready_d, valid_d, data_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a),
                .ready_b(ready_b), .ready_a(ready_r), .valid_b(valid_r), .data_out(data_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .data_in(data_in), .valid_a(valid_a),
                .ready_b(ready_b), .ready_a(ready_d), .valid_b(valid_d), .data_out(data_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; valid_a = 0; ready_b = 0; data_in = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // full-speed input, downstream always ready
        for (i = 0; i < 40; i = i + 1) begin
            @(posedge clk);
            valid_a <= 1'b1;
            ready_b <= 1'b1;
            data_in <= $urandom;
        end
        // input bursts with downstream backpressure
        repeat (600) begin
            @(posedge clk);
            valid_a <= (($urandom & 3) != 0);
            ready_b <= (($urandom & 3) != 0);
            data_in <= $urandom;
        end
        @(posedge clk); valid_a <= 1'b0; ready_b <= 1'b0;
        repeat (10) @(posedge clk);
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (200) begin
            @(posedge clk);
            valid_a <= (($urandom & 3) != 0);
            ready_b <= (($urandom & 3) != 0);
            data_in <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
