`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, valid_in;
    logic [23:0] data_in;
    logic valid_r, valid_d;
    logic [127:0] data_r, data_d;
    integer errors = 0, samples = 0;

    wire [128:0] refv = {valid_r, data_r};
    wire [128:0] dutv = {valid_d, data_d};

    RefModule r(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                .valid_out(valid_r), .data_out(data_r));
    TopModule d(.clk(clk), .rst_n(rst_n), .valid_in(valid_in), .data_in(data_in),
                .valid_out(valid_d), .data_out(data_d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; valid_in = 0; data_in = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // 16 valid inputs with no gaps: exercises all three output boundaries
        for (i = 0; i < 16; i = i + 1) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in <= i * 24'h010203 + 24'hA5A5A5;
        end
        @(posedge clk); valid_in <= 1'b0;
        // 32 more values with gaps
        for (i = 0; i < 32; i = i + 1) begin
            @(posedge clk);
            valid_in <= 1'b1;
            data_in <= $urandom;
        end
        repeat (600) begin
            @(posedge clk);
            valid_in <= (($urandom & 3) != 0);
            data_in <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (300) begin
            @(posedge clk);
            valid_in <= (($urandom & 3) != 0);
            data_in <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
