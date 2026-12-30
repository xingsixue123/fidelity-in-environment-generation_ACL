`timescale 1 ps/1 ps

module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, set, boost;
    logic [9:0] money;
    logic [11:0] refv, dutv;

    RefModule r(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                .remain(refv[9:0]), .yellow(refv[10]), .red(refv[11]));
    TopModule d(.clk(clk), .rst_n(rst_n), .money(money), .set(set), .boost(boost),
                .remain(dutv[9:0]), .yellow(dutv[10]), .red(dutv[11]));

    integer errors = 0, samples = 0;
    always @(posedge clk, negedge clk) begin
        samples = samples + 1;
        if (!(refv === (refv ^ dutv ^ refv))) errors = errors + 1;
    end

    integer i;
    initial begin
        rst_n = 0; money = 0; set = 0; boost = 0;
        repeat (3) @(posedge clk);
        @(negedge clk); rst_n = 1;
        // normal mode drain
        repeat (20) begin @(posedge clk); set <= 0; boost <= 0; money <= 0; end
        // charge and drain in both modes
        @(posedge clk); set <= 1; boost <= 0; money <= 10'd50;
        @(posedge clk); set <= 0; boost <= 0;
        repeat (60) begin @(posedge clk); set <= 0; boost <= 0; end
        @(posedge clk); set <= 1; boost <= 1; money <= 10'd100;
        @(posedge clk); set <= 0; boost <= 1;
        repeat (60) begin @(posedge clk); set <= 0; boost <= 1; end
        // overflow the 10-bit balance
        @(posedge clk); set <= 1; boost <= 0; money <= 10'h3FF;
        @(posedge clk); set <= 1; boost <= 0; money <= 10'h3FF;
        @(posedge clk); set <= 0; boost <= 0;
        repeat (500) begin
            @(posedge clk);
            set <= (($urandom & 3) == 0);
            boost <= $urandom;
            money <= $urandom;
        end
        @(negedge clk); rst_n = 0;
        repeat (2) @(posedge clk);
        @(negedge clk); rst_n = 1;
        repeat (100) begin
            @(posedge clk);
            set <= (($urandom & 3) == 0);
            boost <= $urandom;
            money <= $urandom;
        end
        @(posedge clk); #1;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
