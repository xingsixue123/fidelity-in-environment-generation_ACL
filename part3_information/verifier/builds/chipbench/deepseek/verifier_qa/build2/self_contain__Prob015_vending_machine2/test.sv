`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, d1, d2, sel;
    logic o1r, o2r, o3r, o1d, o2d, o3d;
    integer errors = 0, samples = 0;

    wire [2:0] refv = {o1r, o2r, o3r};
    wire [2:0] dutv = {o1d, o2d, o3d};

    RefModule r(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                .out1(o1r), .out2(o2r), .out3(o3r));
    TopModule d(.clk(clk), .rst(rst), .d1(d1), .d2(d2), .sel(sel),
                .out1(o1d), .out2(o2d), .out3(o3d));

    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst = 0; d1 = 0; d2 = 0; sel = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst = 1;
        // directed: accumulate for beverage 1 and dispense
        for (i = 0; i < 3; i = i + 1) begin @(posedge clk); d1 <= 1; d2 <= 0; sel <= 0; end
        repeat (3) begin @(posedge clk); d1 <= 0; d2 <= 0; sel <= 0; end
        // beverage 2 with change: 3 yuan
        repeat (3) begin @(posedge clk); d1 <= 0; d2 <= 1; sel <= 1; end
        repeat (4) begin @(posedge clk); d1 <= 0; d2 <= 0; sel <= 1; end
        // both coins at once (only d1 counts)
        repeat (6) begin @(posedge clk); d1 <= 1; d2 <= 1; sel <= 0; end
        repeat (3) begin @(posedge clk); d1 <= 0; d2 <= 0; sel <= 0; end
        repeat (500) begin
            @(posedge clk);
            d1 <= $urandom;
            d2 <= $urandom;
            sel <= $urandom;
        end
        @(negedge clk); rst = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst = 1;
        repeat (100) begin
            @(posedge clk);
            d1 <= $urandom; d2 <= $urandom; sel <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
